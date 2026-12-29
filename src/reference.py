"""Cycle oracle for the five-stage, 16-word Silica 32 pipeline.

PCs are word indices. Each trace row reports the state *after* the edge and
the decisions for the next edge. Initial state has F=0 and four bubbles.
Use python -B reference.py for directed checks. No Minecraft dependencies.
"""
from typing import NamedTuple

if __package__:
    from .program import branch, demo, load, ri, rr, store
else:
    from program import branch, demo, load, ri, rr, store

MASK = 0xffffffff
NOP = ri(0, 0, 0)


class Op(NamedTuple):
    kind: str
    rd: int = 0
    a: int = 0
    b: int = 0
    imm: int = 0
    fn: int = 0


def _signed(value, bits):
    return value - (1 << bits) if value >> (bits - 1) else value


def _decode(word):
    word &= MASK
    opcode, f3 = word & 127, word >> 12 & 7
    rd, a, b = word >> 7 & 31, word >> 15 & 31, word >> 20 & 31
    imm = _signed(word >> 20, 12)
    if opcode == 0x13 and f3 in (0, 4, 6, 7):
        op = Op("I", rd, a, 0, imm, f3)
    elif opcode == 0x33 and f3 in (0, 4, 6, 7) and not word >> 25:
        op = Op("R", rd, a, b, 0, f3)
    elif opcode == 0x63 and f3 in (0, 1):
        off = (word >> 31 << 12 | (word >> 7 & 1) << 11 |
               (word >> 25 & 63) << 5 | (word >> 8 & 15) << 1)
        if off % 4:
            raise ValueError("unaligned branch")
        op = Op("B", 0, a, b, _signed(off, 13) // 4, f3)
    elif opcode == 0x03 and f3 == 2 and a == 0 and imm in range(0, 33, 4):
        op = Op("L", rd, 0, 0, imm)
    elif opcode == 0x23 and f3 == 2 and a == 0:
        addr = (word >> 25 << 5) | rd
        if addr not in (*range(0, 32, 4), 36):
            raise ValueError("bad store address")
        op = Op("S", 0, 0, b, addr)
    else:
        raise ValueError(f"unsupported word {word:08x}")
    if max(op.rd, op.a, op.b) > 3:
        raise ValueError(f"only x0..x3 are available ({word:08x})")
    return op


def _alu(op, va, vb):
    if op.kind == "I":
        vb = op.imm
    if op.kind in ("I", "R"):
        return {0: va + vb, 4: va ^ vb, 6: va | vb, 7: va & vb}[op.fn] & MASK
    return vb if op.kind == "S" else 0


def trace(words, n, key=5):
    """Return n snapshots. Select codes 0/1/2 mean captured ID / M / W."""
    words = list(words)
    if len(words) > 16 or n < 0:
        raise ValueError("max 16 instructions and nonnegative cycle count required")
    ins = dict(enumerate(map(_decode, words + [NOP] * (16 - len(words)))))
    ins[None] = Op("-")
    regs, mem = [0] * 4, [0] * 9
    f, d, e, m, w = 0, None, None, None, None
    ea = eb = mv = wv = 0
    snapshots = []

    def bypass(src, latched):
        if not src:
            return 0, 0
        if ins[m].rd == src:
            # A pending LW would be too early. A correct interlock excludes it.
            assert ins[m].kind != "L", "missed load-use hazard"
            return 1, mv
        if ins[w].rd == src:
            return 2, wv
        return 0, latched

    for cycle in range(n + 1):
        F, D, E, M, W = (ins[row] for row in (f, d, e, m, w))
        fa, va = bypass(E.a, ea)
        fb, vb = bypass(E.b, eb)
        predict = F.kind == "B" and F.imm < 0
        take = E.kind == "B" and ((va != vb) == bool(E.fn))
        flush = E.kind == "B" and take != (E.imm < 0)
        stall = E.kind == "L" and E.rd != 0 and E.rd in (D.a, D.b)
        if cycle:
            state = dict(f=f, d=d, e=e, m=m, w=w, stall=int(stall), flush=int(flush),
                         take=int(take), predict=int(predict), fa=fa, fb=fb)
            state.update((f"x{j}", regs[j]) for j in range(1, 4))
            state.update((f"m{j}", value) for j, value in enumerate(mem))
            snapshots.append(state)
        if cycle == n:
            break

        # WB is visible to ID on the same edge. Stores take effect in MEM.
        if W.rd:
            regs[W.rd] = wv
        if M.kind == "S":
            if M.imm == 36:
                mem[8] = mv & 255
            else:
                mem[M.imm // 4] = mv
        wv = (key & 255 if M.imm == 32 else mem[M.imm // 4]) if M.kind == "L" else mv
        mv = _alu(E, va, vb)
        w, m = m, e
        if flush:
            f, d, e = (e + (E.imm if take else 1)) & 15, None, None
        elif stall:
            e = None
        else:
            f, d, e = (f + (F.imm if predict else 1)) & 15, f, d
        ea, eb = regs[ins[e].a], regs[ins[e].b]
    return snapshots


# Tests use the same assembly helpers as the physical ROM/keyboard. The oracle
# above decodes the actual 32-bit encodings, independently of those helpers.
def _case(count, *words):
    assert len(words) <= 16
    return list(words) + [NOP] * (16 - len(words)), count


cases = {
    "demo": (demo, 16),
    "forward": _case(19,
        ri(1, 0, -1), ri(2, 0, 1), rr(3, 1, 2), store(3, 4),   # W/M, carry through 32 bits
        rr(2, 2, 1), ri(1, 0, -1), ri(1, 1, 2), rr(3, 1, 1),  # WB-ID, M wins over W
        ri(2, 3, -1, 4), ri(3, 2, 255, 7), ri(3, 3, 2, 6),
        rr(2, 3, 1, 4), rr(1, 3, 2, 7), rr(3, 2, 3, 6), store(2, 28), store(3, 36)),
    "loaduse": _case(23,
        load(1, 32), ri(2, 0, 1), rr(3, 2, 1), store(3, 12),  # I immediate is not rs2
        load(1, 12), rr(2, 0, 1), store(2, 24), load(2, 24),
        ri(2, 2, -1), store(2, 36), load(0, 32), rr(0, 0, 0),  # no hazard for x0
        load(1, 12), rr(3, 1, 1), store(3, 8), load(2, 8)),
    "recover": _case(22,
        ri(1, 0, 7), ri(2, 0, 7), branch(1, 2, 3), store(1, 0), store(2, 20),
        branch(2, 1, -2, 1),   # back to the same two stores, which must again be squashed
        ri(1, 0, 9), store(1, 36), load(3, 32), branch(3, 1, 3, 1),
        store(1, 24), ri(2, 0, -1), store(3, 16), branch(3, 1, 2),
        ri(2, 2, -1), store(2, 28)),
    "loop": _case(21,
        ri(1, 0, 3), ri(2, 0, 0), rr(2, 2, 1), ri(1, 1, -1),
        branch(1, 0, -2, 1), store(2, 0), load(3, 0), ri(3, 3, 255, 7),
        store(3, 36), branch(0, 0, -9)),
}


def _test():
    traces = {k: trace(*v) for k, v in cases.items()}
    for name, rows in traces.items():
        print(name, len(rows), "stall", [j+1 for j,r in enumerate(rows) if r["stall"]],
              "flush", [j+1 for j,r in enumerate(rows) if r["flush"]],
              "end", {k:v for k,v in rows[-1].items() if k[0] == 'x' or k.startswith('m')})
    def end(name, **expect):
        row = traces[name][-1]
        for k,v in expect.items():
            assert row[k] == v, (name, k, row[k], v)
    assert traces["demo"][3]["x1"] == 0 and traces["demo"][4]["x1"] == 5
    assert traces["demo"][5]["m8"] == 5
    assert traces["forward"][3]["fa"] == 2 and traces["forward"][3]["fb"] == 1
    assert traces["forward"][8]["fa"] == traces["forward"][8]["fb"] == 1
    assert not any(r["stall"] for r in traces["forward"])
    assert [r["e"] for r in traces["loaduse"] if r["stall"]] == [4, 7, 12]
    assert [r["e"] for r in traces["recover"] if r["flush"]] == [2, 5, 9]
    assert all(not r["m0"] and not r["m5"] and not r["m6"] for r in traces["recover"])
    end("demo", m0=6, m4=6, m8=6)
    end("forward", x1=254, x2=254, x3=255, m7=254, m8=255)
    end("loaduse", x3=12, m2=12, m3=6, m6=6, m8=5)
    end("recover", m4=5, m7=6, m8=9)
    end("loop", m0=6, m8=6)


if __name__ == "__main__":
    _test()

