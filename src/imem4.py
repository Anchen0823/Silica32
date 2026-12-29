"""Silica 32 V5. One 16 x 32 physical program store with three read ports.

front4(f) builds both active-low fetch selectors, both positive-logic word
buses, the independent readback/keyboard/write circuitry and its entrance.
The caller supplies the PC/PC+1 decode and drives the incoming dust from +X.
Use imem.preset(h['locks'], words) to initialize the single array as in V3.
This module never starts a server. Running it directly performs static checks.
"""
import json

from control import wordrow
from edition import lab
from fab import Fab, Grid, dust, rep, torch
from imem import Y, make
from panel import line
from siteplan import font, glow, sign, teal
from studio import equipment, module, V
from viewer import viewer
from welcome import polish

EDGE, MATRIX = 256, 156
# Port -> (gate Y, first selector Z, first data Z, wiring colour).
PORTS = {
    'A': (Y, 72, 240, 'lime_concrete'),
    'B': (Y + 16, 136, 368, 'orange_concrete'),
}
SELECT_Y, DATA_Y = -36, 4


def _plane(f, port):
    """Low row-select and low /Q enable a single torch in a wired-OR column."""
    y, sz, dz, color = PORTS[port]
    g = Grid(f, y, right=MATRIX, material=color)
    rows = [g.inp('pc'+str(j), wordrow(j), True) for j in range(16)]
    for i in range(32):
        b = g.nand('b'+str(i), *rows, z=dz+4*i, x=8+4*i)
        g.out(b, True)
    g.draw()
    select, data = [], []
    for j in range(16):
        z = wordrow(j)
        entry = (EDGE, SELECT_Y, sz+4*j)
        select.append(entry)
        if port == 'A':
            line(f, [entry, (MATRIX, SELECT_Y, z)], color, 14, [1, EDGE-MATRIX-1])
            f.rise(MATRIX, SELECT_Y, z, 16, d=-1)
        else:
            # Shift the 16 east-west B nets north by 64 on a dedicated level.
            # The 8-block glass riser exits two blocks west of its bottom.
            x = 166+4*j
            line(f, [entry, (x+2, SELECT_Y, z+64)], color, 14, [1, EDGE-x-3])
            f.rise(x+2, SELECT_Y, z+64, 8, mat='orange_stained_glass')
            line(f, [(x, -28, z+64), (x, -28, z)], color, 14, [1, 63])
            f.rise(x, -28, z, 24, mat='orange_stained_glass')
            line(f, [(x-2, y, z), (MATRIX, y, z)], color, 14, [1, x-MATRIX-3])
    for i in range(32):
        z = dz+4*i
        end = (EDGE, DATA_Y, z)
        data.append(end)
        # Both the 24-block and the 8-block riser exit two blocks east.
        f.rise(MATRIX, y, z, DATA_Y-y, d=-1)
        line(f, [(MATRIX+2, DATA_Y, z), end], color, 14, [1, EDGE-MATRIX-3])
    return g, select, data


def _store(f):
    r, select, fetch = {}, {}, {}
    for port in PORTS:
        r[port], select[port], fetch[port] = _plane(f, port)

    # imem.make replaces the former lever apertures with a locked repeater
    # plus a chain of inverters. Reserve exactly those coordinates temporarily.
    r['A'].levers = {}
    for j in range(16):
        for i in range(32):
            x, z = 8+4*i, wordrow(j)+2
            r['A'].levers[j, i] = f.put(x+1, Y, z, 'air')
            f.init.add((x, Y, z))
    locks, out = make(f, r['A'])
    for j in range(16):
        for i in range(32):
            x, z = 8+4*i, wordrow(j)+2
            # /Q already appears at Y (A) and Y+8 (programmer). Four more
            # inverters preserve the polarity at Y+16 without driving either tap.
            for dy in (9, 11, 13, 15):
                f.put(x+2, Y+dy, z, torch)
                f.put(x+2, Y+dy+1, z, 'smooth_quartz')
            f.wire(x+1, Y+16, z, rep('w'), 'waxed_cut_copper')
            f.init.add((x, Y+16, z))
    return dict(locks=locks, out=out, select=select, fetch=fetch, imem4=r)


def _hall(f, h, cpu):
    first = len(f.extra)
    lab(f, h)
    finish = polish(Fab())
    for p, block in finish.b.items():
        if p in f.b and p[1] != -12:
            raise AssertionError((p, f.b[p], block))
        f.b[p] = block
    # Repaint the 3-by-5 numeral on the existing north-wall fascia.
    for i, bit in enumerate('111100111001111'):
        f.b[-55+i%3, 15-i//3, -213] = glow if bit == '1' else teal

    # Keep the physical stand, signs for the address buttons and other decor.
    # Replace the sample program, route and book before the first block update.
    guide = [
        (-161,['硅光 32 V5','硬件编程台','朝北看读回屏','改写前停机'],'yellow'),
        (-163,['改第 1 行','HOME 后','按一次 NEXT','每次等 10 秒'],'light_blue'),
        (-165,['原值','00108113','加一改加三','输入新值'],'white'),
        (-167,['00308113','依次按 0030','再按 8113','每键隔 3 秒'],'lime'),
        (-169,['末键等 12 秒','按 WRITE','自动到第 2 行','重新选行核对'],'yellow')
    ]
    replace = {(-94,-9,z) for z, _, _ in guide}
    replace.update([(-81,-10,-118), (-81,-10,-121), (-82,-10,-141), (-83,-11,-141)])
    keep = []
    for cmd in f.extra[first:]+finish.extra:
        op, x, y, z, block = cmd.split(' ',4)
        assert op == 'setblock'
        if (int(x),int(y),int(z)) not in replace:
            keep.append(cmd)
    f.extra[first:] = keep
    for z, msg, color in guide:
        sign(f,-94,-9,z,msg,color)
    sign(f,-83,-11,-141,['右键看书','前往 CPU','操作说明','编程示例'],'yellow','west')
    sign(f,-81,-10,-121,['返回编程台','向北走','键盘右侧','右键看书'],'light_blue','west')

    intro = {'text':'硅光 32 V5\n硬件编程台\n\n朝东输入机器码，转身选行和写入。北面是八位读回屏。\n\n'}
    if cpu is not None:
        if len(cpu) not in (3,5) or not all(isinstance(n, (int,float)) for n in cpu):
            raise ValueError('cpu expects (x,y,z) or (x,y,z,yaw,pitch)')
        command = '/tp @s '+' '.join(map(str, cpu))
        intro['text'] += '点下方命令去 CPU，也可手动输入。\n'
        intro['extra'] = [{'text':command, 'color':'dark_blue', 'underlined':True,
                           'click_event':{'action':'run_command','command':command}}]
        coords = ' '.join(map(str, cpu[:3]))
    else:
        intro['text'] += '前往 CPU 的坐标见随附手册。'
        coords = '坐标见随附手册'
    sign(f,-81,-10,-118,['CPU 控制台',coords,'传送目的地','编程台看书'],'light_blue','west')
    pages = [
        intro,
        '先跑出厂程序\n\n确认输入为 5，清流水线开关关闭。开启连续运行，或按单步推进一拍。\n\n屏幕应显示 0F，也就是十进制 15。',
        '两路取指\n\n每拍最多取两条指令。两路取指和读回屏共用一份 16 行的程序。\n\n出厂程序先算 5 加 1，再算 7 加 2。相加得 15。随后绘图指令将精灵设到 (7,14)。',
        '改写前先停机\n\n关闭连续运行，等时钟灯全灭。开启清流水线，等 90 秒，按一次单步。再次等时钟灯全灭，关闭清流水线。\n\n关闭后至少等 90 秒再运行。',
        '清流水线\n\nPC 和预测计数器复位。丢弃在途指令，保留已经提交的数据。\n\n回编程台可输入\n/tp @s -85 -11 -147 -90 0',
        '改第 1 行\n\n把输入加一改成加三。编程地址从 0 开始。\n\n按 HOME，等 10 秒。按一次 NEXT，等 10 秒。确认只有权值 1 的地址灯亮。',
        '输入机器码\n\n面向键盘，从左到右按\n0 0 3 0 8 1 1 3\n\n每键隔 3 秒，错了可重新输满八位。最后等 12 秒，再转身按 WRITE。',
        '核对读回\n\n写完自动选第 2 行。等 10 秒，再用 HOME 和一次 NEXT 选回第 1 行。两键相隔 10 秒。\n\n选行约 45 秒后，朝北应读到 00308113。',
        '再次运行\n\n回到 CPU，保持输入 5。新结果为十进制 17，屏幕显示 11。\n\n要恢复原程序，先停机并清流水线，再把第 1 行写回 00108113。'
    ]
    content = dict(title='硅光 32 V5 · 入门', author='RV32',
                   pages=[{'text':p} if isinstance(p,str) else p for p in pages])
    book = dict(id='minecraft:written_book', count=1,
                components={'minecraft:written_book_content':content})
    f.extra.append('setblock -82 -10 -141 lectern[facing=west,has_book=true]{Book:'
                   +json.dumps(book, ensure_ascii=False, separators=(',', ':'))+',Page:0}')


def front4(f, cpu=None):
    """Pass an optional CPU teleport destination (x,y,z[,yaw,pitch])."""
    h = _store(f)
    h['k'], h['ad'], h['ctrl'], h['led'] = equipment(f)
    h['view'] = module(f, viewer, V, True)
    _hall(f, h, cpu)
    return h

def _reach(blocks, start):
    """Directed, strength-limited static wire walk. Excludes gates and locks."""
    from collections import deque
    todo = deque([(start, 15, 0)])
    seen, times = {}, {}
    while todo:
        p, strength, gt = todo.popleft()
        if strength <= seen.get(p, 0):
            continue
        seen[p] = strength
        times[p] = min(times.get(p, gt), gt)
        x, y, z = p
        wire = blocks[p]
        for dx, dz, d in ((1,0,'e'), (-1,0,'w'), (0,1,'s'), (0,-1,'n')):
            if wire != dust and wire != rep(d):
                continue
            xx, zz = x+dx, z+dz
            for dy in (0, 1, -1) if wire == dust else (0,):
                q = (xx, y+dy, zz)
                other = blocks.get(q)
                if not dy and other == rep(d):
                    todo.append((q, 15, gt+2))
                    continue
                if other != dust:
                    continue
                if dy:
                    roof = blocks.get((x, y+1, z) if dy>0 else (xx, y, zz), '')
                    if roof and 'glass' not in roof:
                        continue
                    if dy < 0 and 'glass' in blocks[x, y-1, z]:
                        continue
                todo.append((q, 15 if wire != dust else strength-1, gt))
    return times


def check4(f, h):
    """Static netlist checks on the isolated front4 build, not an MC simulation."""
    assert max(x for x, y, z in f.b) <= EDGE
    assert len(h['locks']) == 512
    assert len(set(h['locks'].values())) == 512
    assert not any('硅光 32 V3' in cmd or '矿车' in cmd for cmd in f.extra)
    loads = {(8+4*i, y, wordrow(j)+1)
             for y in (Y, Y+8, Y+16) for i in range(32) for j in range(16)}
    returns = set(h['out'].values()) | {p for port in h['fetch'].values() for p in port}
    selectors = {p for port in h['select'].values() for p in port}
    for (j, i), p in h['locks'].items():
        x, z = 8+4*i, wordrow(j)+2
        assert p == (x+2, Y-2, z-1) and f.b[p] == rep('s')
        assert f.b[x+1, Y-2, z-1] == rep('e')
        for dy in range(-2,17):
            assert f.b[x+2,Y+dy,z] == (torch if dy%2 else 'smooth_quartz')
        for y in (Y,Y+8,Y+16):
            assert f.b[x+1,y,z] == rep('w')
            assert f.b[x,y,z-1] == rep('s')
            assert f.b[x,y,z] == 'smooth_quartz'
            assert f.b[x,y+1,z] == torch
            assert f.b[x,y+2,z] == 'calcite'
    timing = {}
    for port, (y, sz, dz, _) in PORTS.items():
        delays = []
        outputs = h['fetch'][port]
        for i, p in enumerate(outputs):
            assert p == (EDGE,DATA_Y,dz+4*i) and f.b[p] == dust
            assert f.b[EDGE-1,DATA_Y,p[2]] == rep('e')
        for j, p in enumerate(h['select'][port]):
            assert p == (EDGE,SELECT_Y,sz+4*j) and f.b[p] == dust
            assert f.b[EDGE-1,SELECT_Y,p[2]] == rep('w')
            row = _reach(f.b, p)
            z = wordrow(j)+2
            assert row.keys() & loads == {(8+4*i,y,z-1) for i in range(32)}, (port,j)
            assert row.keys() & (selectors | returns) == {p}
            for i in range(32):
                x = 8+4*i
                col = _reach(f.b, (x, y+3, z))
                assert col.keys() & (selectors | returns | loads) == {outputs[i]}, (port,j,i)
                delays.append(row[x,y,z-1] + 2 + col[outputs[i]])
        timing[port] = (min(delays), max(delays))
    return timing


if __name__ == '__main__':
    fab = Fab()
    header = front4(fab)
    fab.info()
    print('Select-to-data static delay (game ticks):', check4(fab, header))
