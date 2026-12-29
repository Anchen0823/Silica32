"""Physical dual-issue data path. One horizontal NAND plane per RV32 bit.

The left edge receives a one-hot choice per read mux and per state update.
A, B, K and N update a ROB word from ALU0, ALU1, itself, or the slot two
positions ahead. H, T and K update retirement targets from q0, q1 or self.
Unselected inputs are zero. The controller gates immediates before broadcast.
"""
from pipeline import Pipe
from fab import Grid
import cla

RIGHT = 274
PROP = 432
Y0 = 60
STRIDE = 8
DELTA = (0, -632)


def _ports():
    ports = {}

    def cell(name, z):
        for i, mode in enumerate("HTK"):
            ports[name + mode] = z + 8 * i

    def sources(j, z):
        for k, port in enumerate(("0a", "0b", "1a", "1b")):
            ports[port + str(j)] = z + k * 8

    for j in range(9):
        z = -640 + j * 40 + 16 * (j >= 4)
        cell('m' + str(j), z)
        ports['rd' + str(j)] = z + 32
    for lane in range(2):
        base = 544 if lane == 0 else -88
        for j in range(12):
            ports[f'{lane}i{j}'] = base + 4 * j
        for j, op in enumerate(('add', 'and', 'or', 'xor')):
            ports[str(lane) + op] = base + 52 + j * 8
    ports['1pass'] = -248
    for j, z in enumerate(QBASE):
        sources(j, z)
        for k, mode in enumerate("ABKN" if j < 6 else "ABK"):
            ports[f'q{j}{mode}'] = z + 32 + k * 8
    for j in range(1, 4):
        z = 920 + 48 * (j - 1)
        cell('x' + str(j), z)
        for k, port in enumerate(("0a", "0b", "1a", "1b")):
            ports[port + str(7 + j)] = z + 32 + k * 4 if j < 3 else 380 + k * 4
    ports.update(gpuH=-768, gpuT=-760)
    assert len(ports) == len(set(ports.values())) == 154
    assert min(ports.values()) >= -768 and max(ports.values()) <= 1056
    return ports


QBASE = (64, 136, 208, 280, 648, 720, 792, 856)
BUS = _ports()


class _Plane(Pipe):
    # The data planes use fixed CLA columns and ordinary interval coloring.
    # No v3 control-plane placement table is read.
    plan = Grid.plan

    def finish(self):
        assert not self.pre
        self.buses()
        self.draw()
        return self


class _Adder:
    """Reuse the tested four-bit group equations in cla.py at both offsets."""
    right = cla.RIGHT

    def __init__(self, g, lane):
        self.g = g
        self.prefix = '1' if lane else ''
        self.dz = DELTA[lane]
        self.colors = {}

    def inp(self, n, z, right):
        name = self.prefix + n
        self.g.colors[name] = self.colors[n]
        return self.g.inp(name, z + self.dz, right)

    def nand(self, n, *args, z, x):
        name = self.prefix + n
        self.g.colors[name] = self.colors[n]
        args = [self.prefix + a if a in ('gen', 'prop') else a for a in args]
        return self.g.nand(name, *args, z=z + self.dz, x=x + RIGHT - cla.RIGHT)

    def out(self, n, right):
        return self.g.out(n, right)


class _Risers:
    def __init__(self, f, dz):
        self.f, self.dz = f, dz

    def rise(self, x, y, z, height, d, mat):
        self.f.rise(x + RIGHT - cla.RIGHT, y, z + self.dz, height, d, mat)


def _alu(g, lane, bit, loads):
    N = g.nand
    s = str(lane)
    p = '1' if lane else ''
    dz = DELTA[lane]
    base = 544 if not lane else -88
    imm = N(s + 'ni', s + 'i' + str(min(bit, 11)), z=base + 48)
    a = N(s + 'a', *(s + 'ra' + str(j) for j in range(11)),
          z=396 + dz, x=112 - lane * 8)
    b = N(s + 'b', *(s + 'rb' + str(j) for j in range(11)), imm,
          z=400 + dz, x=116 - lane * 8)
    gen = N(p + 'gen', a, b, z=408 + dz, x=124)
    t = N(s + 't', a, gen, z=412 + dz, x=128)
    u = N(s + 'u', b, gen, z=416 + dz, x=136)
    prop = N(p + 'prop', t, u, z=432 + dz, x=132)
    if not lane:
        g.out(prop, True)

    # cla.adder uses the two literals 'prop' and 'gen' internally. Prefix
    # only these literals for lane 1. Other arguments are returned net names.
    unit = _Adder(g, lane)
    total = cla.adder(unit, bit)
    both = N(s + 'both', gen, z=420 + dz)
    na = N(s + 'na', a, z=424 + dz)
    nb = N(s + 'nb', b, z=428 + dz)
    either = N(s + 'either', na, nb, z=436 + dz)
    terms = [N(s + 'use' + op, s + op, data, z=base + 56 + i * 8)
             for i, (op, data) in enumerate(zip(('add', 'and', 'or', 'xor'),
                                                 (total, both, either, prop)))]
    if lane:
        terms.append(N('1usepass', '1pass', b, z=-244))
        terms.extend(loads)
    return N('result' + s, *terms, z=-4 if lane else 628)


def _word(g, name, data, z, color, mux_z=None):
    terms = [g.nand(name + '_sel' + mode, name + mode, src,
                    z=z + i * 8 + 4 if mux_z is None else mux_z + i * 4)
             for i, (mode, src) in enumerate(data)]
    target = z + 8 * len(terms)
    g.ff(name, *terms, t=target, c=color)
    assert g.rows['d:' + name] == target


def _read(g, name, index, taps):
    for i, port in enumerate(('0a', '0b', '1a', '1b')):
        g.nand(port[0] + 'r' + port[1] + str(index),
               port + str(index), name, z=taps[i])


def _buffer(g, name, source, z):
    return g.nand(name, g.nand(name + '_n', source, z=z), z=z + 4)


def _slice(f, bit):
    g = _Plane(f, Y0 + STRIDE * bit, right=RIGHT)
    for name, z in BUS.items():
        if bit >= 24 and name.startswith('gpu'):
            continue
        if bit >= 8 and (name.startswith('m8') or name == 'rd8'):
            continue
        g.inp(name, z)
        g.bus[name] = z
    if bit < 8:
        g.inp('key', 32 + 4 * bit, True)
        g.nand('video', 'm8', z=4 * bit)
        g.out('video', True)

    # A pair of locally regenerated retirement buses feeds every writable word.
    h = _buffer(g, 'memh', 'q0', -480)
    t = _buffer(g, 'memt', 'q1', -472)
    if bit < 24:
        # Positive data and valid at the right edge. Sample on the master
        # edge; nonretiring and flushed instructions cannot drive this bus.
        a = g.nand('gpu_selH', 'gpuH', h, z=-648)
        b = g.nand('gpu_selT', 'gpuT', t, z=-644)
        g.nand('gpu_data', a, b, z=-752 + 4*bit)
        g.out('gpu_data', True)
        if bit == 0:
            g.nand('gpu_valid', g.nand('gpu_nH','gpuH',z=-680),
                    g.nand('gpu_nT','gpuT',z=-672), z=-656)
            g.out('gpu_valid', True)
    loads = []
    for j in range(9 if bit < 8 else 8):
        name = 'm' + str(j)
        z = BUS[name + 'H']
        color = 'green_concrete' if j < 4 else 'purple_concrete'
        _word(g, name, (('H', h), ('T', t), ('K', name)), z, color)
        loads.append(g.nand('load' + str(j), 'rd' + str(j),
                            name if j < 8 else 'key', z=z + 36))

    # Independent physical ALUs. Only the second can pass B or read memory.
    r0 = _alu(g, 0, bit, ())
    r1 = _alu(g, 1, bit, loads)
    high0 = _buffer(g, 'high0', r0, 632)
    high1 = _buffer(g, 'high1', r1, 640)
    for j, z in enumerate(QBASE):
        name = 'q' + str(j)
        _read(g, name, j, range(z + 4, z + 32, 8))
        data = [('A', r0 if j < 4 else high0),
                ('B', r1 if j < 4 else high1), ('K', name)]
        if j < 6:
            data.append(('N', 'q' + str(j + 2)))
        _word(g, name, data, z + 32, 'pink_concrete')

    h = _buffer(g, 'rfh', 'q0', 1112)
    t = _buffer(g, 'rft', 'q1', 1120)
    # Keep the four read ports near their inputs. On the fourth plane of a
    # group the group carry uses rows 468..476, so route x3 around that cell.
    read_taps = ((1064, 924, 932, 940), (1080, 972, 980, 988),
                 (404, 440, -240, -228) if bit % 4 == 3 else (404, 468, 472, 476))
    for j in range(1, 4):
        name = 'x' + str(j)
        _word(g, name, (('H', h), ('T', t), ('K', name)),
              BUS[name + 'H'], 'cyan_concrete', (1068, 1084, None)[j - 1])
        _read(g, name, j + 7, read_taps[j - 1])
    return g.finish()


def slices(f, count=32):
    """Draw and interconnect the data planes. The caller supplies control risers."""
    if not 1 <= count <= 32:
        raise ValueError('count must be 1..32')
    lanes = [_slice(f, i) for i in range(count)]
    for dz in DELTA:
        cla.link(_Risers(f, dz), lanes)
    return lanes
