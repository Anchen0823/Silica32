"""Two-wide, eight-entry ROB experiment for the Silica32 ISA, software ONLY.

One call to step = retire, collect last cycle's results, select ready entries,
then insert another fetch bundle into the ROB. Not a physical timing model.
The ROB is also the issue queue and data store. Tags name slots, not registers.
"""
from dataclasses import dataclass
if __package__:
    from .reference import NOP, Op, _alu, _decode, cases, trace
    from .program import ri, load, rr, branch, store
else:
    from reference import NOP, Op, _alu, _decode, cases, trace
    from program import ri, load, rr, branch, store


@dataclass
class Entry:
    tag: int
    pc: int
    op: Op
    # An operand is (tag, value). Only one field is live.
    a: tuple
    b: tuple
    finish: int = 0
    value: int = 0
    ready: bool = False
    redirect: int | None = None


class Machine:
    def __init__(self, words, key=5, *, ordered=False):
        if len(words) > 16:
            raise ValueError('maximum 16 instructions')
        self.code = [_decode(w) for w in list(words) + [NOP]*(16-len(words))]
        self.regs = [0]*4
        self.mem = [0]*9
        self.rat = [None]*4
        self.rob = []
        self.tail = self.pc = self.cycle = 0
        self.key = key
        self.ordered = ordered
        self.issued = self.fetched = self.squashed = ()
        self.overtook = False

    def _source(self, reg):
        tag = self.rat[reg]
        if tag is None:
            return None, self.regs[reg]
        p = next(e for e in self.rob if e.tag == tag)
        return (None, p.value) if p.ready else (tag, 0)

    def _fetch(self):
        fetched = []
        # Consecutive even/odd banks. A branch ends the bundle.
        while len(self.rob) < 8 and len(fetched) < 2:
            op = self.code[self.pc]
            e = Entry(self.tail, self.pc, op, self._source(op.a), self._source(op.b))
            self.tail = (self.tail + 1) % 8
            self.rob.append(e)
            fetched.append(e.pc)
            if op.rd:
                self.rat[op.rd] = e.tag   # Visible to the second instruction.
            predict = op.kind == 'B' and op.imm < 0
            self.pc = (e.pc + (op.imm if predict else 1)) % 16
            if op.kind == 'B':
                break
        return tuple(fetched)

    def _retire(self):
        committed = []
        port_busy = False
        while self.rob and self.rob[0].ready and len(committed) < 2:
            e = self.rob[0]
            if e.op.kind == 'S':
                if port_busy:
                    break
                port_busy = True
                if e.op.imm == 36:
                    self.mem[8] = e.value & 255
                else:
                    self.mem[e.op.imm // 4] = e.value
            if e.op.rd:
                self.regs[e.op.rd] = e.value
                if self.rat[e.op.rd] == e.tag:
                    self.rat[e.op.rd] = None
            self.rob.pop(0)
            committed.append(e.pc)
        return committed, port_busy

    def _complete(self):
        # No speculative change to registers, display or memory.
        broadcast = {}
        self.squashed = ()
        redirect = False
        for i, e in enumerate(self.rob):
            if e.finish != self.cycle:
                continue
            e.ready = True
            if e.op.rd:
                broadcast[e.tag] = e.value
            if e.redirect is not None:
                redirect = True
                self.pc = e.redirect
                self.squashed = tuple(j.pc for j in self.rob[i+1:])
                del self.rob[i+1:]
                self.tail = (e.tag + 1) % 8
                self.rat = [None]*4
                for survivor in self.rob:
                    if survivor.op.rd:
                        self.rat[survivor.op.rd] = survivor.tag
                break
        assert len(broadcast) <= 2
        for e in self.rob:
            if e.a[0] in broadcast:
                e.a = None, broadcast[e.a[0]]
            if e.b[0] in broadcast:
                e.b = None, broadcast[e.b[0]]
        return redirect

    def _load(self, i, addr, port_busy):
        # All addresses are immediate, so the youngest older matching SW is known.
        if addr == 32:
            return self.key & 255 if i == 0 and not port_busy else None
        for older in reversed(self.rob[:i]):
            if older.op.kind == 'S' and older.op.imm == addr:
                return older.value if older.ready else None
        return None if port_busy else self.mem[addr // 4]

    def _issue(self, port_busy):
        # A accepts ALU or branch, B accepts ALU or LSU. LW occupies B for 2 cycles.
        busy_b = any(e.finish > self.cycle for e in self.rob)
        picked = []
        skipped = self.overtook = False
        for i,e in enumerate(self.rob):
            if e.finish:
                continue
            k = e.op.kind
            needs_b = k in ('S', 'L')
            compatible = not (needs_b and busy_b)
            if picked:
                older = picked[0].op.kind
                compatible &= not (older == k == 'B' or (older in ('S','L') and needs_b))
            ok = compatible and e.a[0] is None and e.b[0] is None
            if ok and k == 'L':
                value = self._load(i, e.op.imm, port_busy)
                ok = value is not None
            if not ok:
                if self.ordered:
                    break
                skipped = True
                continue
            self.overtook |= skipped
            a,b = e.a[1], e.b[1]
            if k == 'L':
                e.value = value
            elif k == 'B':
                taken = (a != b) == bool(e.op.fn)
                if taken != (e.op.imm < 0):
                    e.redirect = (e.pc + (e.op.imm if taken else 1)) % 16
            else:
                e.value = _alu(e.op, a, b)
            e.finish = self.cycle + (2 if k == 'L' else 1)
            picked.append(e)
            if len(picked) == (1 if busy_b else 2):
                break
        return tuple(e.pc for e in picked)

    def step(self):
        self.cycle += 1
        retired, busy = self._retire()
        redirect = self._complete()
        self.issued = self._issue(busy)
        self.fetched = () if redirect else self._fetch()
        assert len({e.tag for e in self.rob}) == len(self.rob) <= 8
        assert self.regs[0] == 0 and self.rat[0] is None
        return retired


experiments = dict(
    rename=[load(1,32), ri(2,1,1), ri(1,0,7), ri(3,1,2), rr(1,2,3), store(1,36), branch(0,0,-6)],
    independent=[ri(1+i%2,1+i%2,1) for i in range(16)],
    chain=[ri(1,1,1)]*16,
    **{name: p for name,(p,n) in cases.items()}
)


def measure(words, ordered, warmup=256, count=4096):
    m = Machine(words, ordered=ordered)
    for _ in range(warmup):
        m.step()
    totals = [0,0,0]
    for _ in range(count):
        totals[0] += len(m.step())
        totals[1] += len(m.issued) == 2
        totals[2] += m.overtook
    return tuple(v/count for v in totals)


if __name__ == '__main__':
    m = Machine(experiments['rename'])
    print('cycle  fetch    issue    commit    registers      display')
    for _ in range(11):
        retired = m.step()
        print(f'{m.cycle:3}    {m.fetched!s:9}{m.issued!s:9}{retired!s:10}{m.regs!s:16}{m.mem[8]:02X}')
    print('test              V3_IPC  ordered_IPC    OoO_IPC   dual_issue%   bypass_older%  break_even_s')
    for name,words in experiments.items():
        v3 = sum(s['w'] is not None for s in trace(words,4352)[256:])/4096
        base = measure(words,True)[0]
        ipc,pair,passed = measure(words,False)
        print(f'{name:14} {v3:9.4f} {base:12.4f} {ipc:10.4f} {pair:12.2%} {passed:14.2%} {50*ipc/v3:13.1f}')

