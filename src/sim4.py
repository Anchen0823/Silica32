"""One settled clock per step, using the V5 controller and both physical CLAs.

Run python -B sim4.py to compare the committed PC stream, x0..x3, RAM,
disk and display against ooo_check.Sequential. No world or server is opened.
A cycle samples both phases atomically. This checks logic, not redstone delays.
"""
import argparse
from collections import Counter
from functools import cache
from graphlib import TopologicalSorter

import datapath4
import net4
import ooo_check as oracle
import program


class _NoBlocks:
    """Retain NAND, pin and latch metadata without storing millions of blocks."""
    def wire(self, *args, **kwargs):
        pass

    put = rise = wire


def _bit(i, name):
    return f'bit{i}:{name}'


def _source(c, g, i, name):
    """Return the driver of a slice input, including physical CLA risers."""
    if name in g.bus:
        return c.key(name)
    if name in g.src and g.src[name] == g.right - 2 and name != 'key':
        group = i - i % 4
        if name.endswith('cla_block'):
            return _bit(group - 1, name.replace('block', 'cout')) if group else 'zero'
        assert name.startswith(('cla_p', 'cla_g', '1cla_p', '1cla_g')), name
        assert int(name[-1]) < i % 4
        return _bit(group + int(name[-1]), name)
    return _bit(i, name)


def _compile(gates, index):
    # Straight-line evaluation avoids a Python function call per NAND per
    # cycle. The only substitutions into the code are internal integer IDs.
    lines = ['def evaluate(v):']
    for n in TopologicalSorter(gates).static_order():
        if n not in gates:
            continue
        op = ' | ' if n == 'different' else ' & '
        expr = op.join(f'v[{index[k]}]' for k in gates[n])
        rhs = expr if n == 'different' else '1 ^ (' + expr + ')'
        lines.append(f'    v[{index[n]}] = {rhs}')
    scope = {}
    exec(compile('\n'.join(lines), '<V4 NANDs>', 'exec'), scope)
    return scope['evaluate']


@cache
def _circuit():
    c = net4.board()
    gates = dict(c.gates)
    slices = datapath4.slices(_NoBlocks())
    for i, g in enumerate(slices):
        for (n,), args, _, bank in g.gates:
            assert not bank
            gates[_bit(i, n)] = tuple(_source(c, g, i, a) for a in args)
    gates['different'] = tuple(_bit(i, 'prop') for i in range(32))
    names = dict.fromkeys((*c.floor, 'zero', *gates))
    for i, g in enumerate(slices):
        names.update({_bit(i, n): None for n in g.ffmap})
    names.update({_bit(i, 'key'): None for i in range(8)})
    ids = {n: i for i, n in enumerate(names)}
    evaluate = _compile(gates, ids)
    for n in c.alias:
        ids[n] = ids[c.key(n)]
    return c, ids, evaluate


def _pack(v, indices):
    return sum(v[k] << i for i, k in enumerate(indices))


class Sim:
    """Controller FF bits are in state. Data FFs are packed in regs, q and mem.

    signals() describes the settled combinational state *before* the next
    step. The list returned by step() gives commits on that edge. Controller
    FF names, input ports, aliases and raw NAND names are all directly usable.
    clear and protect can be driven between steps like the panel inputs.
    """
    def __init__(self, words, key=5):
        words = list(words)
        if len(words) > 16:
            raise ValueError('maximum 16 instructions')
        self.words = [w & 0xffffffff for w in words] + [oracle.NOP] * (16 - len(words))
        self.key = key & 255
        self.clear = self.protect = 0
        self.c, self._id, self._evaluate = _circuit()
        ids = self._id
        self._v = [0] * (max(ids.values()) + 1)
        self.state = dict.fromkeys(self.c.ff, 0)
        self.regs = [0] * 4
        self.mem = [0] * 9
        self.q = [0] * 8
        self._data = []
        for prefix, count, first in [('x', 4, 1), ('q', 8, 0), ('m', 9, 0)]:
            for j in range(first, count):
                name = prefix + str(j)
                bits = range(8 if name == 'm8' else 32)
                src = [ids[_bit(i, name)] for i in bits]
                dest = [ids[_bit(i, 'd:' + name)] for i in bits]
                self._data.append((prefix, j, src, dest))
        self._rom = [(ids[n], int(n[1]), int(n[3:]))
                     for n in self.c.inputs if n.startswith(('f0.', 'f1.'))]
        self._ctrl = [(n, ids[n], ids[d]) for n, d in self.c.ff.items()]
        self.cycle = 0
        self.issued = self.squashed = ()
        self.overtook = False

    @property
    def pc(self):
        return sum(self.state['pc' + str(i)] << i for i in range(4))

    def _settle(self):
        v, ids = self._v, self._id
        for n, src, _ in self._ctrl:
            v[src] = self.state[n]
        v[ids['clear']] = int(bool(self.clear))
        v[ids['protect']] = int(bool(self.protect))
        pc = self.pc
        bundle = (self.words[pc], self.words[(pc + 1) & 15])
        for k, port, bit in self._rom:
            v[k] = (bundle[port] >> bit) & 1
        data = {'x': self.regs, 'q': self.q, 'm': self.mem}
        for p, j, src, _ in self._data:
            word = data[p][j]
            for i, index in enumerate(src):
                v[index] = (word >> i) & 1
        for i in range(8):
            v[ids[_bit(i, 'key')]] = (self.key >> i) & 1
        self._evaluate(v)
        # Fetch uses a single 16-word store. Reject decoder faults even though
        # the addressed bits above can be looked up directly by row number.
        for p in range(2):
            for j in range(16):
                if v[ids[f'sel{p}.{j}']] != int(j != (pc + p) % 16):
                    raise AssertionError(('selector', p, j, pc))
        return v

    def signals(self):
        v = self._settle()
        out = {n: v[self._id[n]] for n in self.c.floor}
        out.update({n: v[self._id[n]] for n in self.c.alias})
        for n in ('0a', '0b', '1a', '1b', 'result0', 'result1', 'sum', '1sum', 'prop'):
            out[n] = _pack(v, [self._id[_bit(i, n)] for i in range(32)])
        out['gpu_word'] = _pack(v, [self._id[_bit(i, 'gpu_data')] for i in range(24)])
        out['gpu_valid'] = v[self._id[_bit(0, 'gpu_valid')]]
        return out

    def step(self):
        v, ids = self._settle(), self._id
        def get(n):
            return v[ids[n]]

        def row(j):
            return sum(get(f'u{j}.pc{k}') << k for k in range(4))

        retired = [row(j) for j in (0, 1) if get('ret' + str(j))]
        issued, squashed = [], []
        self.overtook = waiting = False
        for j in range(8):
            if not get(f'u{j}.v'):
                continue
            if get(f'u{j}.fired'):
                issued.append(row(j))
                self.overtook |= waiting
            elif not get(f'u{j}.done') and not get(f'u{j}.busy'):
                waiting = True
            if not get(f'u{j}.alive'):
                squashed.append(row(j))
        self.issued, self.squashed = tuple(issued), tuple(squashed)
        # All D inputs come from v, which still contains only old Q values.
        for n, _, d in self._ctrl:
            self.state[n] = v[d]
        data = {'x': self.regs, 'q': self.q, 'm': self.mem}
        for p, j, _, dest in self._data:
            data[p][j] = _pack(v, dest)
        self.cycle += 1
        return retired


def directed():
    p = program
    yield from oracle.directed()
    yield 'first-branch-fallthrough', [
        p.branch(0, 0, 4, 1), p.ri(1, 1, 1), p.store(1, 36), p.branch(0, 0, -3)]
    yield 'two-branches-one-bundle', [
        p.branch(0, 0, 4, 1), p.branch(0, 0, 2), p.store(1, 16), p.ri(2, 2, 1),
        p.branch(2, 0, -4, 1), p.store(2, 36)]
    yield 'dependent-younger-writer', [
        p.load(1, 32), p.ri(2, 1, 1), p.ri(1, 0, 7), p.ri(3, 1, 2),
        p.rr(1, 2, 3), p.store(1, 36), p.branch(0, 0, -6)]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--random', type=int, default=128)
    ap.add_argument('--seed', type=int, default=410000)
    ap.add_argument('--case-seed', type=int)
    ap.add_argument('--retire', type=int, default=128)
    args = ap.parse_args()
    if args.retire < 1 or args.random < 0:
        ap.error('invalid test counts')
    stats = Counter()
    max_idle = 0

    def run(name, words, key):
        nonlocal max_idle
        counts = oracle.check(Sim, name, words, key, retire=args.retire, telemetry=True)
        max_idle = max(max_idle, counts['max_idle'])
        stats.update(counts)
        stats['cases'] += 1

    if args.case_seed is None:
        for name, words in directed():
            for key in (0, 5, 255):
                run(name, words, key)
        print("PASS directed", stats['cases'], "cases", stats['retired'], "commits", flush=True)
        seeds = range(args.seed, args.seed + args.random)
    else:
        seeds = (args.case_seed,)
    for seed in seeds:
        run(f'random --case-seed {seed}', *oracle.random_case(seed))
    print("PASS", {**stats, 'max_idle': max_idle})


if __name__ == '__main__':
    main()
