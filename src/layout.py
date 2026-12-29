"""Offline placement and cached physical layout for the three control planes.

Run python -B layout.py to regenerate layout.json when the netlist changes.
Pipe.finish calls arrange(self) before buses and draw. No search at world-build time.
"""
from functools import lru_cache
import json
from pathlib import Path

TABLE = Path(__file__).with_name('layout2.json')
LIMITS = {-36: (64, 1156, 356), 4: (-28, 708, 248), 12: (-512, 1048, 336)}
LEFT = tuple(range(8, 192, 4))


def _fixed(g):
    return {n for n in g.rows if (n in g.src and n not in g.ffmap)
            or (g.loads.get(n) and not n.startswith('d:'))}


def _spans(g, rows):
    for (n,), args, x, locked in g.gates:
        assert x is None and not locked
        zs = [rows[v] + 2 for v in args] + [rows[n] + 3]
        a, b = min(zs), max(zs)
        local = (g.y == 4 and a < 90) or any(
            g.src.get(v) == 192 or 192 in g.loads.get(v, ()) for v in (*args, n))
        yield n, a, b, local


def _columns(g, stations):
    for (n,), args, _, _ in g.gates:
        x = stations[n]
        zs = [g.rows[v] + 2 for v in args] + [g.rows[n] + 3]
        g.cols[x].append((min(zs), max(zs)))
        g.src[n] = x + 2
        g.stations[n] = x
        for v in args:
            g.loads[v].append(x)


def _validate(g, rows, stations):
    lo, hi, maxx = LIMITS[g.y]
    fixed = _fixed(g)
    assert set(rows) == set(g.rows) and len(set(rows.values())) == len(rows)
    assert all(rows[n] == g.rows[n] for n in fixed)
    assert all(z % 4 == 0 and z not in g.forbid and (n in fixed or lo <= z <= hi)
               for n, z in rows.items())
    assert all(rows[n] == rows['d:' + n] + 4 for n in g.ffmap)
    if stations is None:
        return
    occupied = {}
    for n, a, b, local in _spans(g, rows):
        x = stations[n]
        assert x in LEFT or (not local and x >= 208 and x <= maxx and not x % 4), (g.y, n, x)
        segments = occupied.setdefault(x, [])
        assert not any(a <= d + 1 and c <= b + 1 for c, d in segments), (g.y, n, x)
        segments.append((a, b))


def _apply(g, rows, stations):
    _validate(g, rows, stations)
    # Move the complete repeater pair, its clock taps, supports and connecting
    # wires as one rigid cell. Remove every old cell before placing any new one.
    blocks, moved = g.f.b, {}
    for n, (master, slave) in g.ffmap.items():
        y, z = g.y, master[2]
        nz = rows['d:' + n]
        if nz == z:
            continue
        for x in range(8):
            for h in range(y - 3, y + 1):
                for t in range(-2, 5):
                    block = blocks.pop((x, h, z + t), None)
                    if block is not None:
                        moved[x, h, nz + t] = block
        g.ffmap[n] = (5, y, nz), (1, y, nz)
        g.pins[n] = g.ffmap[n][1]
    assert all(p not in blocks for p in moved)
    blocks.update(moved)
    g.rows.update(rows)
    if stations is not None:
        g.plan = lambda: _columns(g, stations)
    g._arranged = True


@lru_cache(maxsize=1)
def _table():
    return json.loads(TABLE.read_text(encoding='utf-8'))


def arrange(g, columns=True):
    """Apply layout in place once, before Pipe.buses. Unrelated lanes pass through."""
    if g.y not in LIMITS or getattr(g, '_arranged', False) or _searching:
        return g
    entry = _table()[str(g.y)]
    _apply(g, entry['rows'], entry['stations'] if columns else None)
    return g


_searching = False


def _planes():
    import issue
    import layout
    # Capture the fully elaborated logic before clock or combinational buses.
    saved, previous = issue.Pipe.finish, layout._searching
    try:
        layout._searching = True
        issue.Pipe.finish = lambda g: g
        first = issue.slice32(issue.Fab(), 0)
        front = issue.fetch(issue.Fab())
        middle, ports = issue.interstage(issue.Fab(), first.bus)
        back = issue.execute(issue.Fab(), first.bus, ports)
        return front, middle, back
    finally:
        issue.Pipe.finish = saved
        layout._searching = previous


def _index(g):
    names = list(g.rows)
    idx = {n: i for i, n in enumerate(names)}
    nets = [[idx[n], *(idx[v] for v in args)] for (n,), args, _, _ in g.gates]
    return names, idx, nets


def _priority(g, name):
    if g.y == -36:
        if name.startswith('pc') or name in ('~p0', '~p1', '~p2', '~p3'):
            return 5
        if name.startswith(('target', 'part', 'cy', 'norm', 'pred', 'go', 'd:p', 'seq', 'd:back')):
            return 2
    elif g.y == 12:
        if name.startswith(('!stall', 'stall', 'dep', 'aload', 'bload', '~aload', '~bload')):
            return 3
    return 1


def _rows(g, rng, iterations, initial=None, prices=None):
    """Swap single rows and rigid pairs, including pair-to-two-single moves."""
    from math import exp
    rows = initial or g.rows
    names, idx, nets = _index(g)
    floor = min(g.rows.values()) // 4
    pos = [rows[n] // 4 - floor for n in names]
    prefix = [0]
    for z in range(max(pos) + 1):
        prefix.append(prefix[-1] + (prices or {}).get(z + floor, 0))
    at = [-1] * (max(pos) + 1)
    for i, z in enumerate(pos):
        at[z] = i
    pair = {idx['d:' + n] for n in g.ffmap}
    singles = sorted(set(range(len(pos))) - pair - {idx[n] for n in g.ffmap} -
                     {idx[n] for n in _fixed(g)})
    is_single = set(singles)
    pairs = sorted(pair)
    incident = [set() for _ in names]
    weights = [_priority(g, names[net[0]]) for net in nets]
    for e, net in enumerate(nets):
        for i in net:
            incident[i].add(e)

    def cost(e):
        net = nets[e]
        z = lo = hi = pos[net[0]]
        penalty = 0
        for i in net[1:]:
            v = pos[i]
            if v < lo:
                lo = v
            if v > hi:
                hi = v
            d = abs(z - v)
            penalty += d * (48 + d)
        return (hi - lo) * 150 + penalty * weights[e] + prefix[hi+1] - prefix[lo]

    energy = [cost(e) for e in range(len(nets))]
    total = best = sum(energy)
    solution = pos[:]
    choose, uniform = rng.choice, rng.random
    temperature = 10000 if initial is None else 1800
    cooling = (36 / temperature) ** (1 / iterations)
    for _ in range(iterations):
        temperature *= cooling
        if uniform() < .65:
            i, j = choose(singles), choose(singles)
            if i == j:
                continue
            changes = ((i, j),)
            edges = incident[i] | incident[j]
        else:
            i = choose(pairs)
            if uniform() < .48:
                j = choose(pairs)
                if i == j:
                    continue
            else:
                j = choose(singles)
                if pos[j] + 1 == len(at) or at[pos[j] + 1] not in is_single:
                    continue
            ii, jj = at[pos[i] + 1], at[pos[j] + 1]
            changes = ((i, j), (ii, jj))
            edges = incident[i] | incident[j] | incident[ii] | incident[jj]
        for i, j in changes:
            pos[i], pos[j] = pos[j], pos[i]
        updated = [(e, cost(e)) for e in edges]
        delta = sum(v - energy[e] for e, v in updated)
        if delta <= 0 or uniform() < exp(-delta / temperature):
            for e, v in updated:
                energy[e] = v
            total += delta
            for i, j in changes:
                at[pos[i]], at[pos[j]] = i, j
            if total < best:
                solution = pos[:]
                best = total
        else:
            for i, j in changes:
                pos[i], pos[j] = pos[j], pos[i]
    return {n: 4 * (floor + z) for n, z in zip(names, solution)}


def _plan(g, rows, rng, iterations):
    from math import exp
    names, idx, nets = _index(g)
    allx = LEFT + tuple(range(208, LIMITS[g.y][2] + 1, 4))
    choices = []
    ranges = []
    masks = []
    floor = min(rows.values()) // 4
    for name, a, b, local in _spans(g, rows):
        choices.append(LEFT if local else allx)
        ranges.append((not local, a, -b))
        masks.append(((1 << (b // 4 - a // 4 + 1)) - 1) << (a // 4 - floor))
    gates = list(range(len(nets)))
    busy = {x: 0 for x in allx}
    loc = [0] * len(nets)
    for e in sorted(gates, key=ranges.__getitem__):
        for x in choices[e]:
            if not busy[x] & masks[e]:
                loc[e] = x
                busy[x] |= masks[e]
                break
        else:
            return None

    fixed = [g.src.get(n) for n in names]
    outlets = [g.loads.get(n, ()) for n in names]
    drivers = [None] * len(names)
    sinks = [[] for _ in names]
    for e, net in enumerate(nets):
        drivers[net[0]] = e
        for v in net[1:]:
            sinks[v].append(e)
    weights = [_priority(g, names[net[0]]) for net in nets]

    def cost(i):
        driver = drivers[i]
        x = lo = hi = loc[driver] + 2 if driver is not None else fixed[i]
        penalty = 0
        for t in sinks[i]:
            y = loc[t]
            if y < lo:
                lo = y
            if y > hi:
                hi = y
            d = abs(y - x)
            penalty += d * (40 + d) * weights[t]
        for y in outlets[i]:
            if y < lo:
                lo = y
            if y > hi:
                hi = y
            d = abs(y - x)
            penalty += d * (40 + d) * (weights[driver] if driver is not None else 1)
        return (hi - lo) * 300 + penalty

    energy = list(map(cost, range(len(names))))
    total = best = sum(energy)
    solution = loc[:]
    choose, uniform = rng.choice, rng.random
    temperature = 17500
    cooling = (85 / temperature) ** (1 / iterations)
    for _ in range(iterations):
        temperature *= cooling
        e = choose(gates)
        x = loc[e]
        if uniform() < .5:
            j = choose(gates)
            y = loc[j]
            if x == y or y > choices[e][-1] or x > choices[j][-1]:
                continue
            if (busy[y] ^ masks[j]) & masks[e] or (busy[x] ^ masks[e]) & masks[j]:
                continue
            edges = set(nets[e]).union(nets[j])
            loc[j] = x
        else:
            j = None
            y = choose(choices[e])
            if busy[y] & masks[e]:
                continue
            edges = nets[e]
        loc[e] = y
        updated = [(t, cost(t)) for t in edges]
        delta = sum(v - energy[t] for t, v in updated)
        if delta <= 0 or uniform() < exp(-delta / temperature):
            for t, v in updated:
                energy[t] = v
            change = masks[e] ^ (masks[j] if j is not None else 0)
            busy[x] ^= change
            busy[y] ^= change
            total += delta
            if total < best:
                solution = loc[:]
                best = total
        else:
            loc[e] = x
            if j is not None:
                loc[j] = y
    return {names[net[0]]: x for net, x in zip(nets, solution)}


def metrics(g, rows, stations):
    """Internal NAND delay estimate in redstone ticks, excluding external wiring."""
    src = dict(g.src)
    loads = {n: list(g.loads.get(n, ())) for n in g.rows}
    ends = {n: v[:] for n, v in loads.items() if v}
    graph = {}
    length = 0
    for (n,), args, _, _ in g.gates:
        x = stations[n]
        src[n] = x + 2
        graph[n] = args
        taps = [rows[v] + 2 for v in args] + [rows[n] + 3]
        length += max(taps) - min(taps)
        for v in args:
            loads[v].append(x)
    for n, xs in loads.items():
        length += max(xs + [src[n]]) - min(xs + [src[n]])

    @lru_cache(None)
    def delay(n):
        if n not in graph:
            return 0
        return max(delay(v) + 2 + abs(src[v] - stations[n]) / 12 +
                   abs(rows[v] - rows[n] - 1) / 9 for v in graph[n])

    times = {n: delay(n) + max(abs(src[n] - x) for x in xs) / 12 for n, xs in ends.items()}
    slow = max(times, key=times.get)
    pc = max((t for n, t in times.items() if n.startswith('pc')), default=0)
    return dict(wire=length, width=max(stations.values()), delay=round(times[slow], 1),
                endpoint=slow, pc=round(pc, 1))


def _search(g, seed, rounds):
    import random
    from collections import Counter
    rng = random.Random(seed)
    rows = _rows(g, rng, rounds)
    prices = {}
    limit = len(LEFT) + len(range(208, LIMITS[g.y][2] + 1, 4)) - 5
    for _ in range(12):
        stations = _plan(g, rows, rng, rounds)
        if stations is not None:
            break
        # Charge for crossing congested cuts. A fresh local search redistributes
        # the routes, then another constrained interval coloring is attempted.
        density = Counter(z for _, a, b, _ in _spans(g, rows)
                          for z in range(a // 4, b // 4 + 1))
        for z, count in density.items():
            prices[z] = max(0, prices.get(z, 0) + (count - limit) * 1300)
        rows = _rows(g, rng, 50000, rows, prices)
    else:
        return None
    _validate(g, rows, stations)
    return {'rows': rows, 'stations': stations}


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=123)
    parser.add_argument('--rounds', type=int, default=125000)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    tables = _table() if args.check else {}
    for g in _planes():
        key = str(g.y)
        if not args.check:
            entry = _search(g, args.seed, args.rounds)
            if not entry:
                print(g.y, 'unroutable')
                continue
            tables[key] = entry
        entry = tables[key]
        result = metrics(g, **entry)
        _apply(g, **entry)
        g.finish()
        print(g.y, result, 'blocks', len(g.f.b), flush=True)
    if not args.check and len(tables) == len(LIMITS):
        TABLE.write_text(json.dumps(tables, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()

