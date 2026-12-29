"""V5 MMIO regressions. Sample the 25 CPU output wires on each master edge.

python -B gpucheck5.py
No server or world writes. The scalar oracle reconstructs the address and
register operand from standard RV32 SW encoding. The test reads the simulated
physical data port, not a second interpretation of the dispatched instruction.
"""
from collections import Counter
from random import Random
from program import branch, store, ri, load, rr
from sim4 import Sim
from ooo_check import Sequential, NOP, random_case
from world4 import R
from datapath4 import STRIDE, Y0


PORT = [(R, Y0 + STRIDE * i, -752 + 4 * i) for i in range(24)]
VALID = (R, Y0, -656)


def read_pins(checked_blocks):
    """Return the current command or None from physical @read results."""
    from fab import blockval
    value = sum(blockval(checked_blocks[p]) << i for i, p in enumerate(PORT))
    if blockval(checked_blocks[VALID]):
        return value
    assert value == 0, ('undriven GPU data', value)
    return None


def directed():
    # Full 24-bit test, independent of key and the high eight bits.
    yield 'all bits and consecutive writes', [
        ri(1, 0, -1), ri(2, 0, 1),
        store(1, 40), store(2, 40), store(0, 40), store(1, 40),
        store(1, 36), store(2, 40), branch(0, 0, -8)]
    yield 'forwarded load to GPU', [
        load(1, 32), ri(2, 0, -1),
        store(1, 0), load(3, 0), store(3, 40), store(2, 16),
        store(3, 36), store(0, 40), branch(0, 0, -8)]
    yield 'six squashes including GPU', [
        ri(1, 0, -1), ri(2, 0, 1), store(1, 0), load(3, 0),
        rr(2, 3, 2), branch(2, 0, 3), store(1, 40), store(0, 4),
        store(2, 40), store(3, 40), branch(0, 0, -10)]
    yield 'predict taken but actually fall through', [
        ri(1, 0, 4), ri(1, 1, -1),
        branch(1, 0, -1, 1), store(1, 40), store(1, 40), branch(0, 0, -5)]
    yield 'wraparound', [store(1, 40)] + [ri(1, 1, 1)] * 14 + [store(1, 40)]
    yield 'one output each row', [store(0, 40)] * 16
    yield 'duplicate odd-lane writes', [ri(1, 0, 42), store(1, 40)] * 8
    yield 'GPU after clear', [ri(2, 0, 10), store(2, 40), branch(0, 0, -2)]


def run(name, words, key, limit=64):
    image = list(words) + [NOP] * (16 - len(words))
    machine = Sim(image, key)
    oracle = Sequential(image, key)
    result = Counter(cases=1)
    for j in range(limit):
        # Covers independent high bits that are hard to synthesize with ADDI.
        if j == 0 and name.startswith('mix'):
            regs = [0, 0xFF902345, 0x12345678, 0xABCDEF]
            machine.regs[:] = oracle.regs[:] = regs
        machine.clear = int(name == 'GPU after clear' and j in (4, 12))
        s = machine.signals()
        assert s['gpuH'] + s['gpuT'] == s['gpu_valid']
        actual = s['gpu_word'] if s['gpu_valid'] else None
        if actual is None:
            assert s['gpu_word'] == 0
        result['cycles'] += 1
        result['gpuH'] += s['gpuH']
        result['gpuT'] += s['gpuT']
        result['pair_split'] += int(s['i0.gpu'] and s['i1.gpu'] and s['move'] and not s['flush'])
        result['flush'] += s['flush']
        before = len(oracle.gpu)
        retired = machine.step()
        if machine.clear:
            assert not retired
            oracle.pc = 0
            result['clear'] += 1
        for row in retired:
            assert row == oracle.pc, (name, j, row, oracle.pc)
            oracle.execute()
            result['committed'] += 1
        assert oracle.gpu[before:] == ([] if actual is None else [actual]), (
            name, j, retired, actual, oracle.gpu[before:])
        assert machine.regs == oracle.regs and machine.mem == oracle.mem, (name, j)
        for row in machine.squashed:
            w = image[row]
            if w & 0x7f == 0x23 and (((w >> 25) << 5) | ((w >> 7) & 31)) == 40:
                result['squashed_gpu'] += 1
    return result


if __name__ == '__main__':
    stats = Counter()
    for name, words in directed():
        sample = run(name, words, 5)
        stats.update(sample)
        print(name, dict(sample), flush=True)
    assert stats['squashed_gpu'] and stats['pair_split'] and stats['gpuH'] and stats['gpuT']
    for seed in range(128):
        words, key = random_case(511000 + seed)
        rng = Random(8100 + seed)
        for row in rng.sample(range(16), 5):
            words[row] = store(rng.randrange(4), 40)
        stats.update(run(f'mix {seed}', words, key))
    print('PASS GPU MMIO', dict(stats))
