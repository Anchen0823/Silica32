"""Differential retirement checks for the proposed dual-issue machine.

Run python -B ooo_check.py. Reproduce one random case with --case-seed N.
Use --ordered to test in-order selection or --telemetry for activity counters.
Each step is checked, including cycles with zero retired instructions. Dual
retirement counts describe the commit interface only, not execution order.
"""
import argparse
from collections import Counter, deque
from functools import partial
from operator import add, and_, or_, xor
from random import Random

if __package__:
    from . import program
    from .reference import cases
else:
    import program
    from reference import cases

MASK = (1 << 32) - 1
NOP = 0x00000013
ALU = {0: add, 4: xor, 6: or_, 7: and_}


class Sequential:
    """One architectural instruction per call. No pipeline or rename state."""
    def __init__(self, words, key):
        self.words = tuple(words)
        self.key = key & 255
        self.pc = 0
        self.regs = [0] * 4
        self.mem = [0] * 9
        self.gpu = []

    def execute(self):
        row = self.pc
        w = self.words[row]
        op = w & 0x7f
        fn = (w >> 12) & 7
        rd = (w >> 7) & 31
        rs = (w >> 15) & 31
        rt = (w >> 20) & 31
        next_row = row + 1
        result = None
        if op == 0x13 or (op == 0x33 and w >> 25 == 0):
            # Sign-extend the high twelve bits by treating the word as signed.
            b = ((w ^ 0x80000000) - 0x80000000) >> 20 if op == 0x13 else self.regs[rt]
            result = ALU[fn](self.regs[rs], b)
        elif op == 0x03 and fn == 2 and rs == 0 and (w >> 20) in range(0, 33, 4):
            index = w >> 22
            result = self.key if index == 8 else self.mem[index]
        elif op == 0x23 and fn == 2 and rs == 0:
            address = ((w >> 25) * 32) + rd
            data = self.regs[rt]
            if address == 36:
                self.mem[8] = data & 255
            elif address == 40:
                self.gpu.append(data & 0xffffff)
            elif address in range(0, 32, 4):
                self.mem[address // 4] = data
            else:
                raise ValueError(f"bad SW at {row}: {w:08x}")
        elif op == 0x63 and fn in (0, 1) and not (w & 0x100):
            # Decode B-type bits directly in word units. Bit 8 would select a
            # halfword, which is outside this machine's aligned program store.
            offset = ((w >> 9) & 7) + ((w >> 25) & 63) * 8
            offset += ((w >> 7) & 1) * 512 - (w >> 31) * 1024
            if (self.regs[rs] == self.regs[rt]) == (fn == 0):
                next_row = row + offset
        else:
            raise ValueError(f"unsupported row {row}: {w:08x}")
        if result is not None and rd:
            self.regs[rd] = result & MASK
        self.pc = next_row % 16


def directed():
    p = program
    for name, (words, _) in cases.items():
        yield "reference." + name, words
    yield "program.stress", p.stress
    # A long-latency older value must survive younger writers and consumers.
    yield "register-RAW-WAR-WAW", [
        p.ri(1, 0, 19), p.load(2, 32), p.rr(3, 2, 1), p.ri(1, 0, 91),
        p.store(3, 0), p.load(1, 0), p.ri(1, 0, -8), p.rr(2, 1, 1),
        p.ri(1, 1, 2), p.ri(1, 1, 3), p.store(1, 16), p.store(2, 4),
        p.load(2, 16), p.rr(2, 2, 2), p.store(2, 36), p.branch(0, 0, -15),
    ]
    yield "memory-RAW-WAR-WAW", [
        p.ri(1, 0, -1), p.load(2, 32), p.store(1, 12), p.load(3, 12),
        p.store(2, 12), p.store(3, 28), p.store(2, 28), p.load(1, 28),
        p.load(2, 12), p.ri(2, 2, 1), p.store(2, 12), p.store(1, 12),
        p.load(3, 12), p.store(2, 36), p.store(3, 36), p.branch(0, 0, -15),
    ]
    # Both branch directions skip nonzero stores to every class of destination.
    yield "squash-stores", [
        p.ri(1, 0, -7), p.load(2, 32), p.branch(2, 2, 5), p.store(1, 4),
        p.store(1, 20), p.store(1, 36), p.ri(3, 0, -1), p.branch(2, 2, -4, 1),
        p.ri(2, 2, 1), p.branch(1, 0, 5, 1), p.store(1, 0), p.store(1, 16),
        p.store(1, 36), p.ri(2, 0, -1), p.store(2, 8), p.branch(0, 0, -15),
    ]
    yield "squash-rename", [
        p.ri(1, 0, 5), p.ri(2, 0, 6), p.load(3, 32), p.branch(3, 3, 4),
        p.ri(1, 0, 42), p.ri(2, 0, -1), p.load(3, 0), p.rr(1, 1, 2),
        p.rr(2, 1, 3), p.store(2, 36), p.branch(0, 0, -10),
    ]
    yield "x0-overflow-padding", [
        p.ri(0, 0, -1), p.load(0, 32), p.ri(1, 0, -1), p.ri(2, 1, 1),
        p.rr(0, 1, 1), p.ri(3, 2, -2048), p.ri(2, 3, 2047, 4),
        p.store(2, 36), p.store(0, 16), p.store(1, 20),
    ]
    yield "wrap-branch", [p.branch(0, 0, -2), p.store(1, 36)] + [NOP] * 12 + [
        p.ri(1, 1, 1), p.branch(0, 0, 2)]
    yield "self-branch", [p.branch(0, 0, 0), p.ri(1, 0, -1), p.store(1, 36)]
    yield "independent-pairs", [
        p.ri(1, 1, 1), p.ri(2, 2, -1), p.ri(3, 3, -1, 4), p.ri(0, 0, 0)
    ] * 4


def random_case(seed):
    rng = Random(seed)
    pick = rng.choice
    key = pick((0, 1, 5, 127, 128, 255, rng.randrange(256)))
    words = []
    hot = 4 * rng.randrange(8)
    for row in range(16):
        # Small register and address pools intentionally create many aliases.
        d = pick((0, 1, 1, 2, 2, 3, 3))
        a, b = rng.randrange(4), rng.randrange(4)
        code = rng.randrange(100)
        if code < 30:
            imm = pick((-2048, -1, 1, 2047, rng.randrange(-2048, 2048)))
            word = program.ri(d, a, imm, pick(tuple(ALU)))
        elif code < 50:
            word = program.rr(d, a, b, pick(tuple(ALU)))
        elif code < 68:
            word = program.load(d, pick((hot, 32, 4 * rng.randrange(8))))
        elif code < 85:
            word = program.store(a, pick((hot, 36, 4 * rng.randrange(8))))
        else:
            offset = pick((2, 3, -1, rng.randrange(16) - row, rng.randrange(-15, 16)))
            word = program.branch(a, b, offset, rng.randrange(2))
        words.append(word)
    return words, key


def check(machine, name, words, key, retire=128, idle_limit=64, telemetry=False):
    if len(words) > 16:
        raise ValueError(name)
    image = list(words) + [NOP] * (16 - len(words))
    cpu = machine(image.copy(), key=key)
    ref = Sequential(image, key)
    history = deque(maxlen=10)
    stats = Counter()
    idle = 0
    tick = 0

    def fail(reason):
        raise AssertionError(
            f"{name} key={key} cycle={tick} retired={stats['retired']} {reason}\n"
            f"recent retirements={list(history)}\n"
            f"ROM={' '.join(f'{w:08x}' for w in image)}")

    def compare():
        for field in ("regs", "mem"):
            got = list(getattr(cpu, field))
            want = getattr(ref, field)
            if got != want:
                fail(f"{field} got={got} expected={want}")

    compare()
    while stats["retired"] < retire:
        tick += 1
        retired = cpu.step()
        if not isinstance(retired, list) or len(retired) > 2:
            fail(f"invalid retirement packet {retired!r}")
        history.append(tuple(retired))
        if telemetry:
            if len(cpu.issued) > 2:
                fail(f"more than two issued: {cpu.issued}")
            stats["dual_issue"] += len(cpu.issued) == 2
            stats["overtake"] += bool(cpu.overtook)
            stats["squash"] += bool(cpu.squashed)
            stats["discarded"] += len(cpu.squashed)
        idle = 0 if retired else idle + 1
        stats["max_idle"] = max(stats["max_idle"], idle)
        stats[f"width{len(retired)}"] += 1
        for row in retired:
            if type(row) is not int or row != ref.pc:
                fail(f"committed PC {row!r}, expected {ref.pc}")
            ref.execute()
            stats["retired"] += 1
        compare()
        if idle > idle_limit:
            fail(f"no progress for {idle} cycles, next expected PC {ref.pc}")
    stats["cycles"] = tick
    return stats


def main():
    if __package__:
        from .ooo import Machine
    else:
        from ooo import Machine
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--random", type=int, default=1000, help="number of random ROMs")
    ap.add_argument("--seed", type=int, default=320000)
    ap.add_argument("--case-seed", type=int, help="run one random ROM only")
    ap.add_argument("--retire", type=int, default=128, help="minimum commits per ROM")
    ap.add_argument("--idle-limit", type=int, default=64)
    ap.add_argument("--ordered", action="store_true")
    ap.add_argument("--telemetry", action="store_true")
    args = ap.parse_args()
    if args.retire < 1 or args.idle_limit < 1 or args.random < 0:
        ap.error("invalid test count or timeout")
    total = Counter()
    longest = 0
    model = partial(Machine, ordered=True) if args.ordered else Machine

    def run(name, words, key):
        nonlocal longest
        try:
            stats = check(model, name, words, key, args.retire, args.idle_limit, args.telemetry)
        except Exception:
            print(f"FAIL {name} key={key}", flush=True)
            raise
        longest = max(longest, stats["max_idle"])
        total.update(stats)
        total["runs"] += 1

    if args.case_seed is None:
        for name, words in directed():
            for key in (5, 0, 255):
                run(name, words, key)
        print(f"PASS directed runs={total['runs']} commits={total['retired']}", flush=True)
        seeds = range(args.seed, args.seed + args.random)
    else:
        seeds = (args.case_seed,)
    for seed in seeds:
        run(f"random --case-seed {seed}", *random_case(seed))
    print(f"PASS runs={total['runs']} cycles={total['cycles']} commits={total['retired']} "
          f"empty={total['width0']} single={total['width1']} double={total['width2']} "
          f"max_idle={longest}")
    if args.telemetry:
        print(f"Activity cycles: dual_issue={total['dual_issue']} overtake={total['overtake']} "
              f"squash={total['squash']} discarded_instructions={total['discarded']}")


if __name__ == "__main__":
    main()

