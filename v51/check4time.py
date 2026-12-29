"""Structural setup and hold checks for the Silica V5 CPU, in Java game ticks.

python -B check4time.py --phase 180 --width 22 --guard 20 --paths

The four clock references are the two local MA and SL riser bases of each
stack. MA starts at zero, SL at --phase. Local D must settle by MA opening.
Paths are structural, including mutually exclusive logic. Stable keyboard,
clear, disk protect and instruction contents are assumed during execution.
This check does not model pulse narrowing, signal strength or server lag.
"""
import argparse
from collections import Counter, defaultdict
from math import ceil

import datapath4
import floor4
import imem4
from control import spiral
from fab import Fab, dust, rep
from timing3 import Timing, delay, trace_wire


class Plane:
    """A gate grid in local coordinates and its actual placed blocks."""

    def __init__(self, blocks, grid, dx=0):
        self.b, self.g, self.dx = blocks, grid, dx

    def row(self, n, end):
        g, y, z = self.g, self.g.y, self.g.rows[n]
        # FF launch is at x=0 after the slave. The x=3 driver is on only
        # the eastbound path. Count it here rather than at launch.
        start = 0 if n in getattr(g, 'ffmap', {}) else g.src[n]
        a, b = sorted((self.dx + start, self.dx + end))
        return sum(delay(self.b[x, y, z]) for x in range(a + 1, b))

    def nand(self, out, arg):
        g = self.g
        x, y, z = g.stations[out], g.y, g.rows[arg]
        a, b = sorted((z + 2, g.rows[out] + 3))
        xx = self.dx + x
        return (self.row(arg, x) + delay(self.b[xx, y, z + 1])
                + delay(self.b[xx, y + 1, z + 2])
                + sum(delay(self.b[xx, y + 3, k]) for k in range(a + 1, b)))

    def receiver(self, n):
        g = self.g
        x = g.src[n]
        tap = x - 1 if x < 0 else x + 1
        return delay(self.b[self.dx + tap, g.y, g.rows[n]])


class Static(Timing):
    def __init__(self, bits=32):
        import routes4
        self.routes = routes4
        self.bits = bits
        self.pred = defaultdict(list)
        self.static = set()
        self.ma, self.sl = {}, {}
        self.sink, self.launch = {}, {}
        self.counts = Counter()
        self.names = {}
        self.port_out = {}
        self.port_in = {}
        self.estimates = Counter()
        self.control()
        self.rom()
        self.data()
        self.solve()
        if len(self.setup) != len(self.sink):
            raise ValueError(('unreachable D', set(self.sink.values()) - self.setup.keys()))

    def gates(self, tag, plane):
        for (n,), args, _, bank in plane.g.gates:
            assert not bank
            for k in args:
                self.pred[tag, n].append(((tag, k), plane.nand(n, k)))
            self.counts['NAND'] += 1

    def clocks(self, blocks, planes, dx, roots, dname):
        for phase, (x0, y0, z0) in enumerate(roots):
            net = trace_wire(blocks, (dx + x0, y0, z0), lambda x: dx - 26 <= x <= dx + 3)
            for tag, plane in planes.items():
                g = plane.g
                for n, pair in g.ffmap.items():
                    x, y, z = pair[phase]
                    x += dx
                    q = tag, n
                    point = x - 2, y - 2, z - 2
                    t = (net[point] + delay(blocks[x - 1, y - 2, z - 2])
                         + delay(blocks[x, y - 1, z - 2]) + delay(blocks[x, y, z - 1]))
                    if phase:
                        self.sl[q] = t
                        self.launch[q] = t + delay(blocks[x, y, z])
                    else:
                        self.ma[q] = t
                        d = dname(n)
                        self.sink[q] = v = tag, '@' + n
                        self.pred[v].append(((tag, d), plane.row(d, 6)))

    def control(self):
        f = Fab()
        r = self.routes
        h = r.control(f)
        c = self.c = h['c']
        for alias in c.alias:
            if c.key(alias) in c.gates:
                self.names.setdefault(c.key(alias), alias)
        planes = {f'C{i:02d}': Plane(f.b, g, r.CX) for i, g in h['g'].items()}
        for tag, pl in planes.items():
            self.gates(tag, pl)
        roots = [(-18, -36, floor4.CM), (-24, -38, floor4.CS)]
        height = max(g.y for g in h['g'].values() if g.ffmap) + 36
        for x, y, z in roots:
            f.rise(r.CX+x, y, z, height, -1, 'orange_stained_glass')
            f.wire(r.CX+x+1, y, z)
            for t in range(y+16, y+height+1, 16):
                f.b[r.CX+x+2, t-1, z] = 'orange_stained_glass'
        self.clocks(f.b, planes, r.CX, roots, c.ff.get)
        assert len(self.ma) == len(c.ff)
        # A net has one local driver, possibly several remote receivers and
        # possibly an external pin. Trace the actual rise or descending spiral.
        ports = {c.key(n): n for n in c.ports}
        for n, side in h['side'].items():
            tag = f'C{c.floor[n]:02d}'
            src = planes[tag]
            left = side == 'L'
            edge = -6 if left else r.W
            x, z = r.CX + edge, h['row'][n]
            ext = r.CX - 84 if left else r.CX + r.W + 48
            if n in c.inputs:
                node, t = ('IN', n), 0
                self.port_in[n] = node, t
                point = ext, src.g.y, z
                if n in ('clear', 'protect'):
                    self.static.add(node)
            else:
                node, t = (tag, n), src.row(n, edge)
                point = x, src.g.y, z
            route = trace_wire(f.b, point,
                               (lambda xx: xx <= x) if left else (lambda xx: xx >= x))
            for layer in c.span[n]:
                if layer == c.floor[n] and n not in c.inputs:
                    continue
                if not any(c.floor[k] == layer for k in c.users[n]):
                    continue
                dst = f'C{layer:02d}'
                sink = planes[dst]
                target = x, sink.g.y, z
                if target not in route:
                    raise ValueError(('undriven control receiver', n, point, dst, target))
                d = t + route[target] + sink.receiver(n)
                self.pred[dst, n].append((node, d))
                self.counts['control taps'] += 1
            if n in ports and n not in c.inputs:
                name = ports[n]
                i, _, _ = c.ports[name]
                self.port_out[name] = node, t + route[ext, floor4.Y(i), z]
        f.b.clear()

    def bridge(self, name, length):
        # Inter-module links that are not drawn by routes4.control(). A
        # repeater every twelve blocks and isolated entry and exit taps.
        if not length:
            return 0
        self.estimates[name, length] += 1
        return 2 * (ceil(max(0, length - 2) / 12) + 1)

    def rom(self):
        f = Fab()
        for port, letter in enumerate('AB'):
            g, select, fetch = imem4._plane(f, letter)
            pl = Plane(f.b, g)
            tag = 'R' + str(port)
            self.gates(tag, pl)
            gap = self.routes.CX - 84 - imem4.EDGE
            for j, point in enumerate(select):
                n = 'pc' + str(j)
                node, d = self.port_out[f'sel{port}.{j}']
                trace = trace_wire(f.b, point, lambda x: x >= g.right)
                d += trace[g.right, g.y, g.rows[n]] + pl.receiver(n)
                self.pred[tag, n].append((node, d + self.bridge('ROM', gap)))
            for j, point in enumerate(fetch):
                n = 'b' + str(j)
                name = f'f{port}.{j}'
                if name in self.port_in:
                    sink, d = self.port_in[name]
                    trace = trace_wire(f.b, (g.right, g.y, g.rows[n]), lambda x: x >= g.right)
                    d += pl.row(n, g.right) + trace[point]
                    self.pred[sink].append(((tag, n), d + self.bridge('ROM', gap)))

    def data(self):
        f = Fab()
        a = datapath4.slices(f, self.bits)
        top = a[-1].y
        right, z = datapath4.RIGHT, datapath4.PROP
        planes = {f'A{i:02d}': Plane(f.b, g) for i, g in enumerate(a)}
        for tag, pl in planes.items():
            self.gates(tag, pl)
        for x, y, zz in [(-18, 36, 360), (-24, 34, 368)]:
            f.rise(x, y, zz, top - 36, -1, 'orange_stained_glass')
            for t in range(y+16, y+top-35, 16):
                f.b[x+2, t-1, zz] = 'orange_stained_glass'
        self.clocks(f.b, planes, 0, [(-18, 36, 360), (-24, 34, 368)], lambda n: 'd:' + n)
        for name, zz in datapath4.BUS.items():
            f.rise(-6, 36, zz, max(g.y for g in a if name in g.bus) - 36)
            route = trace_wire(f.b, (-6, 36, zz), lambda x: x <= -6)
            node, d = self.port_out[name]
            d += self.bridge('controller to data', self.routes.DX - 6 - self.routes.CX - self.routes.W - 48)
            for tag, pl in planes.items():
                if name in pl.g.bus:
                    t = d + route[-6, pl.g.y, zz] + pl.receiver(name)
                    self.pred[tag, name].append((node, t))
                    self.counts['data taps'] += 1
        # The two CLA networks share the right edge and have disjoint Z rows.
        for i, (tag, pl) in enumerate(planes.items()):
            g = pl.g
            for n in ('gpu_data', 'gpu_valid'):
                if n in g.rows:
                    self.pred[tag, 'pin:'+n].append(((tag, n), pl.row(n, right)))
            if i < 8:
                self.static.add((tag, 'key'))
            if i < 4:
                for n in ('cla_block', '1cla_block'):
                    self.static.add((tag, n))
            for n in g.rows:
                if g.src.get(n) != right - 2 or n == 'key' or (tag, n) in self.static:
                    continue
                source = (i // 4) * 4
                if n.endswith('cla_block'):
                    source -= 1
                    driver = n.replace('block', 'cout')
                else:
                    source += int(n[-1])
                    driver = n
                stag = f'A{source:02d}'
                prev = planes[stag]
                tap = right, prev.g.y, prev.g.rows[driver]
                trace = trace_wire(f.b, tap, lambda x: x >= right)
                d = prev.row(driver, right) + trace[right, g.y, g.rows[n]] + pl.receiver(n)
                self.pred[tag, n].append(((stag, driver), d))
                self.counts['CLA taps'] += 1

        node, d = self.port_in['different']
        bottom = floor4.Y(self.c.ports['different'][0])
        spiral(f, right + 4, top, z, bottom)
        for g in a:
            for j in (1, 2, 3):
                f.wire(right + j, g.y, z, rep('e') if j == 2 else dust)
        gap = self.routes.DX + right + 4 - self.routes.CX - self.routes.W - 48
        back = self.bridge('compare return', gap)
        for tag, pl in planes.items():
            route = trace_wire(f.b, (right, pl.g.y, z), lambda x: x >= right)
            t = pl.row('prop', right) + route[right + 4, bottom, z] + d
            self.pred[node].append(((tag, 'prop'), t + back))
        f.b.clear()

    def label(self, node):
        tag, n = node
        return tag + '.' + (self.names.get(n, n) if tag.startswith('C') else n)

    def report(self, phase=180, width=22, guard=20, period=None, paths=False):
        pins=[n for n in self.late if n[1].startswith('pin:gpu')]
        assert len(pins)==min(self.bits,24)+1
        lo=min(self.early[n][0] for n in pins)
        hi=max(self.late[n][0] for n in pins)
        print(f'GPU pins, from SL root, earliest {lo} latest {hi} gt')
        if period is not None:
            print(f'GPU stable around MA reference in [{phase+hi-period}, {phase+lo}) gt at R=1138')
        upper = max(self.setup.values())
        shortest = max(self.hold.values())
        skew_f = max(self.ma[q] - self.sl[q] for q in self.ma)
        skew_b = max(self.sl[q] - self.ma[q] for q in self.ma)
        global_f = max(self.ma.values()) - min(self.sl.values()) + width
        global_b = max(self.sl.values()) - min(self.ma.values()) + width
        local_f = max(shortest, skew_f) + width
        local_b = max(upper, skew_b + width)
        print('FF', len(self.ma), 'dynamic nets', len(self.late), dict(self.counts))
        print('Estimated connectors (name, length) -> count', dict(self.estimates))
        for prefix in ('C', 'A'):
            keys = [v for v in self.ma if v[0].startswith(prefix)]
            ranges = [(min(t[q] for q in keys), max(t[q] for q in keys)) for t in (self.ma, self.sl)]
            print(prefix, 'FF', len(keys), 'MA / SL offsets', ranges)
        print(f'MA -> SL local minimum {local_f}, global {global_f}, hold {shortest+width}')
        print(f'SL -> MA setup {upper}, global non-overlap {global_b}')
        print(f'Phase {phase}, width {width}, guard {guard} gt')
        print(f'Local phase >= {local_f+guard}, global phase >= {global_f+guard}')
        print(f'Period >= {phase+local_b+guard} at phase {phase} for SL -> MA setup')
        if phase < local_f + guard:
            print('WARNING: local MA -> SL timing below requested guard')
        elif phase < global_f + guard:
            print('Global clock windows overlap or miss the guard. Local hold passes.')
        print(f'Shortest guarded period local {local_f+local_b+2*guard}, global {global_f+max(local_b,global_b)+2*guard}')
        if period is not None:
            print('Margins before guard', phase-local_f, phase-global_f, period-phase-local_b)
        focus = [
            ('worst', lambda k,n: n.startswith('@')),
            ('control D', lambda k,n: k.startswith('C') and n.startswith('@')),
            ('PC', lambda k,n: n.startswith('@pc')),
            ('predictor', lambda k,n: n.startswith(('@hi', '@lo'))),
            ('fetch', lambda k,n: k.startswith('R')),
            ('compare', lambda k,n: k == 'IN' and n == 'different'),
            ('flush', lambda k,n: n == self.c.key('flush')),
            ('issue', lambda k,n: n in grants),
            ('ROB data', lambda k,n: n.startswith('@q')),
            ('ALU 0', lambda k,n: k.startswith('A') and n == 'sum'),
            ('ALU 1', lambda k,n: k.startswith('A') and n == '1sum'),
            ('registers', lambda k,n: n.startswith('@x')),
            ('memory', lambda k,n: n.startswith('@m')),
        ]
        grants = {self.c.key(f'u{i}.issue{p}') for i in range(8) for p in (0,1)}
        for name, fn in focus:
            result = self.critical(fn)
            if result is None:
                continue
            t, v = result
            path = self.route(v)
            print(f'{name:14} {t:5} gt   {self.label(path[0])} -> {self.label(path[-1])}')
            if paths or name == 'worst':
                print('  ' + ' > '.join(f'{self.label(n)}({self.late[n][0]})' for n in path))
        early = self.route(max(self.hold, key=self.hold.get), early=True)
        print('Hold path', ' > '.join(map(self.label, early)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bits', type=int, default=32)
    parser.add_argument('--phase', type=int, default=180)
    parser.add_argument('--width', type=int, default=22)
    parser.add_argument('--guard', type=int, default=20)
    parser.add_argument('--period', type=int)
    parser.add_argument('--paths', action='store_true')
    args = vars(parser.parse_args())
    Static(args.pop('bits')).report(**args)


if __name__ == '__main__':
    main()
