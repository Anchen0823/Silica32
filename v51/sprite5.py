"""Combinational 4x4 sprite shifter for the V5 raster stack.

One independent horizontal plane per pattern row. X is unsigned, and bits
leaving the right edge are dropped. Bit zero is the leftmost column.
"""
from fab import Fab, Grid

BUS = {f'p{i}': -464+32*(i//4)+4*(i%4) for i in range(16)}
BUS.update(en=-336, sx0=-332, sx1=-328, sx2=-324, sx3=-304)
RIGHT = 162


def _plane(f, r):
    g = Grid(f, 28+8*r, right=RIGHT,
             material=('cyan_concrete', 'blue_concrete', 'purple_concrete', 'magenta_concrete')[r])
    ins = ['en', *(f'sx{i}' for i in range(4)), *(f'p{4*r+i}' for i in range(4))]
    for n in ins:
        g.inp(n, BUS[n])
    outs = {f's{r}_{k}': -576+32*k+4*r for k in range(16)}
    available = set(range(-576, -80, 4)) - set(g.rows.values()) - set(outs.values())

    def gate(n, *args, target):
        z = min(available, key=lambda v: (abs(v-target), v))
        available.remove(z)
        return g.nand(n, *args, z=z)

    x = [f'sx{i}' for i in range(4)]
    nx = [gate('!'+n, n, target=BUS[n]) for n in x]

    def select(start, offset):
        return [(x if offset >> i & 1 else nx)[start+i] for i in range(2)]

    # Shift by 0..3, producing at most seven bits, then by 0, 4, 8 or 12.
    low = [[] for _ in range(7)]
    for i in range(4):
        for j in range(4):
            low[i+j].append(gate(f'a{i}_{j}', f'p{4*r+i}', 'en', *select(0, j),
                                 target=-416 + 8*(i+j)))
    partial = [gate(f'b{i}', *terms, target=-368 + 12*i) for i,terms in enumerate(low)]
    for k in range(16):
        terms = []
        n = f's{r}_{k}'
        for j in range(4):
            i = k - 4*j
            if 0 <= i < 7:
                terms.append(gate(f'c{i}_{j}', partial[i], *select(2,j), target=outs[n]))
        g.nand(n, *terms, z=outs[n])
        g.out(n, True)
    return g.draw()


def _assemble(f):
    grids = [_plane(f,r) for r in range(4)]
    for name,z in BUS.items():
        highest = max(g.y for g in grids if name in g.rows)
        f.rise(-6,20,z,highest-20)
    return grids


def build(f):
    grids = _assemble(f)
    return dict(inputs={n: (-6,20,z) for n,z in BUS.items()},
                outputs={n: (RIGHT,g.y,g.rows[n]) for g in grids
                         for n in g.rows if n.startswith('s') and not n.startswith('sx')})


def _test():
    from timing3 import Timing, trace_wire
    f = Fab()
    grids = _assemble(f)
    f.info()
    model = Timing.__new__(Timing)
    model.f = f
    risers = {n:trace_wire(f.b,(-6,20,z), lambda x: x<=-6) for n,z in BUS.items()}
    for r,g in enumerate(grids):
        arrival = {}
        for n,z in BUS.items():
            if n not in g.rows:
                continue
            port = (-6,g.y,z)
            assert [k for k,reach in risers.items() if port in reach] == [n]
            arrival[n] = risers[n][port] + 2
        for (n,),args,_,_ in g.gates:
            arrival[n] = max(arrival[a]+model.nand(g,n,a) for a in args)
        times = [arrival[n]+model.row(g,n,RIGHT) for n in [f's{r}_{i}' for i in range(16)]]
        for word in range(512):
            p, sx, enable = word & 15, (word>>4) & 15, word>>8
            v = {'en': enable}
            for j in range(4):
                v[f'p{4*r+j}'] = (p>>j) & 1
                v[f'sx{j}'] = (sx>>j) & 1
            for (n,),args,_,_ in g.gates:
                v[n] = int(not all(v[a] for a in args))
            out = sum(v[f's{r}_{i}']<<i for i in range(16))
            assert out == ((p << sx) & 65535) * enable, (r,word,out)
        print('row',r,'gates',len(g.gates),'outer station',max(g.cols),
              'worst gt',max(times),'cases',512)


if __name__ == '__main__':
    _test()
