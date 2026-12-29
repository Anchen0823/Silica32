"""Local V5 front panel. Positive-logic ports on x=274, CPU to the west.

Call build_console(f, period=6000, scope=(x,y,z[,yaw,pitch])). All returned
points except the optional book destination are LOCAL to the data array.
Run python -B console4.py for structural checks, without a running game.
"""
import json
from types import SimpleNamespace

import osc3
import panel
import siteplan
from fab import Fab, dust, rep, xyz
from panel import line
from studio import blend, shift

RIGHT = 274
DX = RIGHT - panel.R
POSITION = (392+DX, 7, 18, 90, -10)
DEPTH = -310
CLOCK_Y = -12
PULSE_Z, CLEAR_Z, PROTECT_Z = -100, -140, -144


def _delays(period):
    """V3 subtract comparator and feedback, 2 redstone ticks of fixed delay."""
    if type(period) is not int or period % 4:
        raise ValueError('Clock period must be an integer multiple of 4 game ticks')
    # One dust point at 20 drives the COOL lamp. 24 feeds the comparator.
    chain = [(339, z, 'n') for z in range(25, DEPTH, -1)]
    chain += [(342, z, 's') for z in range(DEPTH+1, 24) if z != 20]
    # Hold the last three repeaters at 2 ticks, so retiming the loop does
    # not move the COOL lamp relative to the transition between half cycles.
    sweep, tail = chain[:-3], chain[-3:]
    q, extra = divmod(period//4 - 2 - 6, len(sweep))
    if q < 1 or q + bool(extra) > 4:
        raise ValueError(f'Clock period must be between {4*(len(sweep)+8)} and '
                         f'{4*(4*len(sweep)+8)} game ticks')
    return ([((x,CLOCK_Y,z), rep(d,q+(i<extra))) for i,(x,z,d) in enumerate(sweep)]
            + [((x,CLOCK_Y,z), rep(d,2)) for x,z,d in tail])


def setrate(f, period=6000):
    """Update the local Fab when idle; return optional @put commands for these wires."""
    commands = []
    for (x,y,z), block in _delays(period):
        p = x+DX,y,z
        assert f.b[p].startswith('repeater')
        f.b[p] = block
        commands.append('@put '+xyz(p)+' '+block)
    return commands


def _controls(f, period):
    # Generate before adding anything else, so changes to the old switch lead
    # and the loop turn affect only the original osc3 generator.
    ports = osc3.clock(f, None)
    for x in range(339,343):
        for y in (CLOCK_Y-1, CLOCK_Y):
            del f.b[x,y,-58]
        f.wire(x,CLOCK_Y,DEPTH,dust,osc3.orange)
    for (x,y,z), block in _delays(period):
        if (x,y,z) in f.b:
            assert f.b[x,y,z].startswith('repeater')
            f.b[x,y,z] = block
        else:
            f.wire(x,y,z,block,osc3.orange)

    # Match the WORK and COOL leads at 12 gt after their respective edges.
    # Lamp turn-off adds four more gt, giving a small visible overlap.
    for x,z,d in [(343,20,'e'),(345,9,'n'),(354,3,'e')]:
        assert f.b[x,CLOCK_Y,z] == rep(d)
        f.b[x,CLOCK_Y,z] = rep(d,4)

    # The clear line passes over the lamp leads before turning north below
    # the loop. The protection lead descends earlier on a separate track.
    for p in list(f.b):
        x,y,z = p
        if z == 32 and 348 <= x <= 380:
            del f.b[p]
    f.put(381,7,40,'redstone_lamp')
    ports['protect'] = f.put(381,8,40,'lever[face=floor,facing=east]')
    for name,z,x,end,color in [('clear_out',32,322,CLEAR_Z,'red_concrete'),
                               ('protect_out',40,339,PROTECT_Z,'magenta_concrete')]:
        terminal = (panel.R,-20,end)
        bend = 348 if z == 32 else 365
        path = [(380,7,z),(378,7,z),(369,-2,z),(bend,-2,z),(bend-9,-11,z),
                (bend-13,-11,z),(bend-22,-20,z),(x,-20,z),(x,-20,end),terminal]
        line(f,path,color,14,[1])
        f.b[panel.R+1,-20,end] = rep('w')
        ports[name] = terminal

    # The V3 pulse shaper at x=332 stays intact. Its single output is now
    # the clock reference, before the core splits it into separate phases.
    ports['source'] = ports['pulse']
    ports['pulse'] = (panel.R,-20,PULSE_Z)
    path = [(328,-12,26),(324,-12,26),(316,-20,26),(312,-20,26),
            (312,-20,PULSE_Z),ports['pulse']]
    line(f,path,osc3.orange,14,[1])
    f.b[panel.R+1,-20,PULSE_Z] = rep('w')
    return ports


def _keyboard(f, lanes):
    # Keep the transparent uprights inside the panel. Only the horizontal,
    # isolated last hop meets a datapath Grid's pre-existing smooth-stone pin.
    keyboard = Fab()
    levers = panel.keyboard(keyboard, lanes)
    start = panel.R + 12
    for (x,y,z), block in keyboard.b.items():
        if x < start and z >= 31:
            if y <= -4 and z % 4 == 0:
                continue
            x += 12
        f.put(x,y,z,block)
    f.init.update(keyboard.init)
    for i,g in enumerate(lanes):
        z = 32+4*i
        f.b[start,-4,z] = dust
        f.b[start+1,-4,z] = rep('w')
        line(f,[(start,g.y,z),(panel.R,g.y,z)],'smooth_stone',14,[1,11])
    return levers


def _pc(f):
    flags = {}
    for i in range(4):
        z = 26+4*i
        line(f,[(panel.R,-36,z),(370,-36,z)],'cyan_concrete',13,[1,369-panel.R])
        f.rise(370,-36,z,48)
        # Carry this stair on the east face to clear the switch leads.
        for y in (-2,-1):
            f.b[371,y,z] = f.b.pop((370,y,z-1))
        f.wire(371,12,z,rep('e'),'pearlescent_froglight')
        for y in (11,12,13):
            f.put(372,y,z,'redstone_lamp')
        flags['p'+str(i)] = (372,12,z)
    return flags


def _hall(f, period, scope):
    start = len(f.extra)
    siteplan.console(f)
    # Preserve the architecture and the legends at the eight input levers.
    # All other signs and the lectern are generated for this machine.
    keep = []
    for cmd in f.extra[start:]:
        _, x, y, z, _ = cmd.split(' ',4)
        if int(x)==382 and int(y)==7 and int(z) in range(7,22,2):
            keep.append(cmd)
    f.extra[start:] = keep
    sign = siteplan.sign
    for i in range(4):
        sign(f,373,10,26+4*i,['取指行号','权值 '+str(1<<i),'亮灯相加','范围 0 至 15'],'yellow')
    sign(f,373,8,14,['屏幕输出','十六进制','00 — FF','写地址 36'],'yellow')
    signs = [
        (3,['等待灯','与执行灯','都熄灭后','可再单步'],'yellow'),
        (24,['单步','按一次','推进一拍','等两灯灭'],'lime'),
        (28,['连续运行','拉下启动','停机后等','两灯全灭'],'yellow'),
        (32,['清流水线','开后等 90 秒','单步等灯灭','关后等 90 秒'],'red'),
        (36,['执行灯','运行中请勿','拨清除开关','或改程序'],'yellow'),
        (40,['硬盘写保护','亮灯时只读','停机后切换','运行前确认'],'pink')
    ]
    for z, msg, color in signs:
        sign(f,382,7,z,msg,color)
    if scope is not None:
        if len(scope) not in (3,5) or not all(isinstance(v,(int,float)) for v in scope):
            raise ValueError('scope expects (x,y,z) or (x,y,z,yaw,pitch)')
        location = ' '.join(map(str,scope[:3]))
        command = '/tp @s '+' '.join(map(str,scope))
    else:
        location, command = '坐标见随附手册', None
    seconds = f'{period/20:g}'
    guides = [
        (12,['硅光 32 V5','乱序双发射','纯红石','RISC-V 子集'],'light_blue'),
        (14,['第 1 步','设输入拉杆','默认 5','灯亮为 1'],'white'),
        (16,['第 2 步','开启连续运行','或等两灯灭','按一次单步'],'yellow'),
        (18,['第 3 步','看屏幕','预装输入 5','结果 0F'],'lime'),
        (20,['时钟周期',str(period)+' 游戏刻','原速每拍',seconds+' 秒'],'yellow'),
        (22,['PC 灯区','权值 8421','亮灯相加','取指行号'],'white'),
        (24,['内存 0–12','硬盘 16–28','输入 32','屏幕 36'],'light_blue'),
        (26,['编程台','-85 -11 -147','停机清流水线','再写程序'],'pink'),
        (28,['监视板',location,'右键翻书','查看传送命令'],'light_blue')
    ]
    for z, msg, color in guides:
        sign(f,393,9,z,msg,color,'west')
    sign(f,387,7,29,['右键翻书','前往监视板','操作说明','与编程示例'],'yellow')

    intro = {'text':'硅光 32 V5\n乱序双发射\n\n面向显示屏，右侧蓝色区为输入，左侧是时钟和硬盘开关。\n\n'}
    if command:
        intro['text'] += '点击前往监视板\n'
        intro['extra'] = [{'text':command,'color':'dark_blue','underlined':True,
                           'click_event':{'action':'run_command','command':command}}]
    else:
        intro['text'] += '监视板坐标见随附手册。'
    program = '/tp @s -85 -11 -147 -90 0'
    pages = [
        intro,
        '运行示例\n\n关闭清流水线。输入默认 5，权值 4 和 1 亮起。开连续运行后，屏幕将以十六进制显示 0F，即十进制 15。',
        '时钟\n\n单步按钮按一次推进一拍。执行灯和等待灯都熄灭后才可再按。\n\n每拍 '+str(period)+' 游戏刻。按每秒 20 刻计算，约需 '+seconds+' 秒。',
        '停机与清流水线\n\n关闭连续运行，等两灯全灭。开启清流水线，等 90 秒，按单步一次。两灯灭后关闭清流水线，再等 90 秒才可运行。',
        '复位范围\n\nPC 和预测计数器复位，清除在途指令，保留已提交的数据。\n\n写保护灯亮起时硬盘只读。请在停机后切换。',
        '访存地址\n\n内存 0、4、8、12\n硬盘 16、20、24、28\n输入 32，只读\n屏幕 36，绘图 40，均只写\n\nLW 和 SW 使用 x0 作基址。',
        '指令子集\n\nADD ADDI\nAND ANDI\nOR ORI\nXOR XORI\nLW SW BEQ BNE\n\n寄存器 x0 至 x3。x0 恒为零。分支偏移以字节为单位，需四字节对齐。',
        {'text':'编程台\n\n停机并清流水线后，点击下方命令，或手动输入。\n\n',
         'extra':[{'text':program,'color':'dark_blue','underlined':True,
                   'click_event':{'action':'run_command','command':program}}]},
        '试改一行\n\n按 HOME，等 10 秒。按一次 NEXT，等 10 秒。把第 1 行改为\n00308113\n\n每键隔 3 秒。末键后等 12 秒再按 WRITE。',
        '验证结果\n\n输入 5，重启后屏幕应显示 11，即十进制 17。\n\n恢复原版时，再次停机并清流水线。把第 1 行写回 00108113。'
    ]
    content = dict(title='硅光 32 V5 · 控制台', author='RV32',
                   pages=[{'text':p} if isinstance(p,str) else p for p in pages])
    book = dict(id='minecraft:written_book', count=1,
                components={'minecraft:written_book_content':content})
    f.extra.append('setblock 386 8 29 lectern[facing=east,has_book=true]{Book:'
                   +json.dumps(book,ensure_ascii=False,separators=(',',':'))+',Page:0}')


def build_console(f, period=6000, scope=None):
    """Place the complete V5 interface into a local data-array Fab.

    panel.display, panel.keyboard and siteplan.console combine R-relative and
    fixed coordinates. Move all three as a unit without changing module globals.
    """
    local = Fab()
    ports = _controls(local, period)
    lanes = [SimpleNamespace(y=60+8*i, rows={'video':4*i}) for i in range(8)]
    lamps = panel.display(local, lanes)
    kbd = _keyboard(local, lanes)
    video = [local.wire(panel.R,g.y,4*i) for i,g in enumerate(lanes)]
    key = [(panel.R,g.y,32+4*i) for i,g in enumerate(lanes)]
    flags = _pc(local)
    _hall(local,period,scope)
    h = dict(lamps=lamps, kbd=kbd, panel=ports, flags=flags, key=key, video=video,
             pc=[(panel.R,-36,26+4*i) for i in range(4)])
    # Standardize edge supports so a detached module and an already-routed
    # datapath can share the same terminal dust without replacing one another.
    for x,y,z in video + key + h['pc'] + [ports[n] for n in ('pulse','clear_out','protect_out')]:
        support = x+DX,y-1,z
        local.b[x,y-1,z] = f.b.get(support,'smooth_stone') if f.b.get((x+DX,y,z)) == dust else 'smooth_stone'
    offset = (DX,0,0)
    blend(f,local,offset)
    return shift(h,offset)


def _walk(f,start):
    """Static directed wire reachability with attenuation and repeater delays."""
    from collections import deque
    q = deque([(start,15,0)])
    strength, delay = {}, {}
    directions = [(1,0,'west'),(-1,0,'east'),(0,1,'north'),(0,-1,'south')]
    while q:
        p,n,t = q.popleft()
        if strength.get(p,0) >= n:
            continue
        strength[p] = n
        delay[p] = min(t,delay.get(p,t))
        x,y,z = p
        wire = f.b[p]
        for dx,dz,facing in directions:
            if wire != dust and facing not in wire:
                continue
            xx, zz = x+dx,z+dz
            for dy in (0,1,-1) if wire == dust else (0,):
                end = xx,y+dy,zz
                dst = f.b.get(end,'')
                if dy == 0 and dst.startswith('repeater') and facing in dst:
                    q.append((end,15,t+int(dst.split('delay=')[1][0])*2))
                if dst != dust:
                    continue
                if dy:
                    roof = f.b.get((x,y+1,z) if dy>0 else (xx,y,zz),'')
                    if roof and 'glass' not in roof:
                        continue
                    if dy<0 and 'glass' in f.b[x,y-1,z]:
                        continue
                q.append((end,15 if wire!=dust else n-1,t))
    return delay


def check_console(f,h,period):
    """Checks for an isolated console only. No server or world updates."""
    for (x,y,z),s in f.b.items():
        assert x >= RIGHT and -500 <= z <= 340 and (y < 50 or 0 <= z <= 60)
        if s == dust or s.startswith(('repeater','comparator')):
            support = f.b[x,y-1,z]
            assert not support.startswith(('repeater','comparator',dust))
    assert all('硅光 32 V3' not in cmd and '矿车' not in cmd for cmd in f.extra)
    assert len(h['lamps']) == 42 and len(h['kbd']) == 8
    panel4 = h['panel']
    p = lambda x,z: (x+DX,CLOCK_Y,z)
    master = _walk(f,panel4['master'])
    assert f.b[p(340,26)] == f.b[p(332,26)] == 'comparator[facing=east,mode=subtract]'
    # Subtractor compares the fast path against a delayed copy. Comparator
    # propagation adds 2 gt on both edges, so the pulse width is the difference.
    width = master[p(332,27)]-master[p(333,26)]
    assert width == 22 and (master[p(340,25)]+2)*2 == period
    assert master[p(341,26)] == 4
    assert master[380+DX,7,36] == 12 and master[380+DX,7,3] == period//2 + 12
    sinks = [panel4[k] for k in ['pulse','clear_out','protect_out']]
    assert sinks == [(RIGHT,-20,z) for z in (PULSE_Z,CLEAR_Z,PROTECT_Z)]
    pcs = [(371+DX,12,26+4*i) for i in range(4)]
    decoders = [(216+DX,4,4*i) for i in range(8)]
    logic = p(341,26)
    ends = {logic,*sinks,*pcs,*decoders,*h['key']}
    def path(start,dest):
        r = _walk(f,start)
        assert r.keys() & ends == {dest}, (start,dest,r.keys() & ends)
        return r[dest]
    for i in range(8):
        assert path(h['video'][i],decoders[i]) > 0
        assert path((380+DX,7,7+2*i),h['key'][i]) > 0
    for i in range(4):
        assert path(h['pc'][i],pcs[i]) == 44
    step = path((380+DX,7,24),logic)
    assert path((380+DX,7,28),logic) == step
    pulse = path(panel4['source'],sinks[0])
    clear = path((380+DX,7,32),sinks[1])
    protect = path((380+DX,7,40),sinks[2])
    # Include both comparators and the fast pulse-shaper path.
    return dict(period=period, width=width, button_to_edge=step+2+master[p(333,26)]+2+pulse,
                clear=clear, protect=protect)


if __name__ == '__main__':
    front = Fab()
    meta = build_console(front)
    front.info()
    for rate in (6000,4500,10000):
        if rate != 6000:
            setrate(front,rate)
        print('Static delay in game ticks',check_console(front,meta,rate))
