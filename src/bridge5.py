"""V5 CPU commit bridge. Only new blocks are added to a supplied Fab.

The CPU presents command data and valid together before its master edge.
An isolated tap from the console clock is delayed to that edge, then ANDed
with valid. This qualified pulse unlocks the 24 repeaters and continues to
the GPU as a request. A non-MMIO retirement leaves all 24 outputs intact.
"""
from fab import Fab, rep, dust, torch
from control import spiral
from panel import line
from timing3 import trace_wire, delay


PORT = [(1138, 60+8*i, -752+4*i) for i in range(24)]
VALID = (1138, 60, -656)
TAP = (1116, -20, -100)
PULSE = (1180, -4, -1056)
OUT = [(1240, 20, p[2]) for p in PORT]
TRUNK = (1168, 18, -654)
OR = (1156, 23, -654)
CLK = (1155, 20, -652)
WR = (1155, 20, -656)
QUAL = (1159, 24, -654)


def _descend(f, pin):
    # A spiral ends alternately on its left or right. Take the right
    # landing in both cases, before or after the last internal repeater.
    _, high, z = pin
    for x in (1139,1140,1141):
        f.wire(x,high,z,rep('e') if x==1139 else dust,'cyan_concrete')
    spiral(f,1142,high,z,20,'light_blue_concrete')
    f.wire(1144,20,z,dust,'cyan_concrete')
    f.wire(1145,20,z,rep('e'),'cyan_concrete')


def _capture(f, z):
    _descend(f,PORT[(z+752)//4])
    # Eastbound single latch, normally locked by the side repeater.
    for x in range(1146,1241):
        repeat = x in (1155,1165,1170,1180,1190,1200,1210,1220,1230,1239)
        f.wire(x,20,z,rep('e') if repeat else dust,
               'gold_block' if x==1170 else 'cyan_concrete')
    f.wire(1170,20,z-1,rep('s'),'orange_concrete')
    f.put(1170,20,z-2,'smooth_quartz')
    f.put(1170,19,z-2,torch)
    f.put(1170,18,z-2,'smooth_quartz')
    f.wire(1169,18,z-2,rep('e'),'orange_concrete')
    return (1170,20,z)


def _clock(f):
    # The tap is the original dust between the westbound repeater at
    # x=1117 and the first descending step of the CPU phase distributor.
    # Place a repeater immediately north of it; the original is untouched.
    points=[(1116,-20,-101)]
    for i in range(5):
        points.extend([(1116,-20+8*i,-103-12*i),(1116,-12+8*i,-111-12*i)])
    points.extend([(1116,20,-652),CLK])
    fixed=[12*i for i in range(1,6)] + list(range(64,548,8))
    line(f,points,'orange_concrete',12,fixed)
    f.b[1116,-20,-101]=rep('n')
    f.b[CLK]=rep('e')
    # 6 game ticks between (1138,-20,-100) and the clock tap.
    # Target 346 gt to the gate input, then 8 gt through the AND gate
    # and 8 to 24 gt through the clock distributor and side locks.
    path=trace_wire(f.b,(1116,-20,-101),lambda x:x<=1155)
    remaining=346-delay(f.b[1116,-20,-101])-path[CLK]
    assert remaining>=0 and remaining%2==0
    for z in range(-164,-650,-1):
        p=1116,20,z
        if f.b[p]==rep('n') and remaining:
            add=min(remaining//2,3)
            f.b[p]=rep('n',1+add)
            remaining-=2*add
    assert not remaining


def _qualify(f):
    _descend(f, VALID)
    for x in range(1146,1156):
        f.wire(x,20,-656,rep('e') if x==1155 else dust,'yellow_concrete')
    # Inverted valid and inverted clock share the upper dust rail.
    for z in (-656,-652):
        f.put(1156,20,z,'smooth_quartz')
        f.put(1156,21,z,torch)
        f.put(1156,22,z,'calcite')
    for z in range(-656,-651):
        f.wire(1156,23,z,dust,'deepslate_tiles')
    f.wire(1157,23,-654,rep('e'),'orange_concrete')
    f.put(1158,23,-654,'smooth_quartz')
    f.put(1158,24,-654,torch)
    f.wire(*QUAL,rep('e'),'orange_concrete')
    line(f,[(1160,24,-654),(1166,18,-654),TRUNK],'orange_concrete')
    for z in range(-655,-762,-1):
        f.wire(1168,18,z,rep('n') if (z+655)%12==0 else dust,'orange_concrete')
    # The last lock has opened before this request can reach the GPU.
    points=[(1168,18,-761),(1168,18,-764),(1168,10,-772),
            (1168,10,-776),(1168,2,-784),(1168,2,-788),
            (1168,-4,-794),(1168,-4,-1056),PULSE]
    line(f,points,'yellow_concrete',12,[2,14,26,36,306])


def build(f):
    # No world4 or game imports, no calls into the game or command runner.
    bits=[_capture(f,p[2]) for p in PORT]
    _clock(f)
    _qualify(f)
    return dict(bits=bits, pulse=PULSE, refresh=[*PORT,VALID,TAP], out=OUT)


def _strength(blocks, origin, limit):
    """Static dust attenuation, with directional repeaters treated as open.

    The sources are the CPU's regenerated endpoint dust or a repeater.
    Follow the same connections as trace_wire but do not propagate a
    signal of strength 1 into another dust. Only includes direct wires.
    """
    from collections import deque
    from timing3 import DIR
    available={origin:15}
    queue=deque([origin])
    while queue:
        p=queue.popleft()
        x,y,z=p
        b=blocks[p]
        for (dx,dz),facing in DIR.items():
            xx,zz=x+dx,z+dz
            if not limit(xx) or (b!=dust and facing not in b):
                continue
            for dy in ((0,1,-1) if b==dust else (0,)):
                q=xx,y+dy,zz
                other=blocks.get(q,'')
                if dy:
                    if other!=dust:
                        continue
                    roof=blocks.get((x,y+1,z) if dy>0 else (xx,y,zz),'')
                    if (roof and 'glass' not in roof) or (dy<0 and 'glass' in blocks[x,y-1,z]):
                        continue
                elif other!=dust and not (other.startswith('repeater') and facing in other):
                    continue
                value=15 if other!=dust or b!=dust else available[p]-1
                if value>available.get(q,0):
                    available[q]=value
                    queue.append(q)
    return available


def check():
    import world4
    cpu=Fab()
    world4.ext4(cpu)
    f=Fab()
    h=build(f)
    f.info()
    assert not f.b.keys() & cpu.b.keys()
    assert all(-1080<=z and (x<=1179 or z> -880 or (x,y,z)==PULSE or (x,y+1,z)==PULSE)
               and (x<=1220 or y in (19,20) and -752<=z<=-660)
               for x,y,z in f.b)
    assert TAP in cpu.b and cpu.b[TAP]==dust
    for p in [*PORT,VALID]:
        cpu.wire(*p)
    cpu.b.update(f.b)
    b=cpu.b
    def routed(p,limit=lambda x:True):
        t=trace_wire(b,p,limit)
        power=_strength(b,p,limit)
        assert power.keys()==t.keys(), (p,sorted(t.keys()-power.keys())[:5])
        return t
    regs=h['bits']
    targets=set([*regs,*OUT,WR,CLK,TRUNK,PULSE])
    data=[]
    for pin,reg,end in zip(PORT,regs,OUT):
        t=routed(pin,lambda x:x>=1138)
        assert targets & t.keys()=={reg,end}
        assert b[end]==dust and b[1239,20,pin[2]]==rep('e')
        data.append((t[reg]-delay(b[reg]), t[end]-t[reg]))
    t=routed(VALID,lambda x:x>=1138)
    assert targets & t.keys()=={WR}
    c=routed((1138,-20,-100))
    assert targets & c.keys()=={CLK}
    assert [c[p] for p in world4.roots]==[362,698,362,698]
    o=routed((1156,23,-652))
    assert o[1157,23,-654]==2 and o[1156,23,-656]==0
    q=routed(QUAL)
    assert targets & q.keys()=={TRUNK,PULSE}
    assert b[PULSE]==dust and b[1179,-4,-1056]==rep('e')
    # Input repeater already included in c[CLK]. Count first inverter,
    # shared wire, second inverter, then QUAL repeater.
    ma=c[world4.roots[0]]
    and_out=c[CLK]+2+o[1157,23,-654]+2+delay(b[QUAL])-ma
    locks=[and_out+q[1169,18,z-2]+2+2 for x,y,z in regs]
    request=and_out+q[PULSE]
    settled=max(t+2+tail for t,(_,tail) in zip(locks,data))
    print('CPU tap, gate clock, MA, post-AND',c[TAP],c[CLK],ma,ma+and_out)
    print('Relative to MA: unlock',min(locks),max(locks),
          'latest register bus stable',settled,'request',request,'lead',request-settled)
    # See qa/bounds.txt. Combinational pin stability, stable controls and
    # valid clock pulses are assumptions; pulse shape is checked in-game.
    assert -2496+t[WR]<c[CLK]-ma and 658+t[WR]>c[CLK]-ma+22
    assert all(-2496+arrive<op and 658+arrive>op+22
               for op,(arrive,_) in zip(locks,data))
    assert settled+20<=request
    print('PASS 24 isolated lanes, valid and clock, gate trunk, all taps, no dust underflow')


if __name__=='__main__':
    check()
