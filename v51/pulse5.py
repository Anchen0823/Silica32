"""Nine event stretchers and an independent two-phase GPU step generator."""
from fab import Fab,dust,rep
from draw5 import KEYPORT,EVENTS
from panel import line
from timing3 import trace_wire
ORANGE='orange_concrete'
AMBER='yellow_concrete'
CYAN='cyan_concrete'
PURPLE='purple_concrete'
# All timings in game ticks. gputime.py checks setup/hold on all 410
# capture pairs, pulse recovery and the tail to the last HIT indicator.
MA=900
PHASE=216
N=86
ECHO=152

def stretch(f,x,z):
    y=-4
    def w(a,b=0,s=dust):
        return f.wire(x+a,y,z+b,s,ORANGE)
    # active latch: short positive feedback and long inhibit feedback.
    w(0,0,'comparator[facing=west,mode=subtract]')
    w(-2,0,rep('e'));w(-1);w(1)
    w(1,1,rep('s'));w(1,2)
    for i in (-1,0,1):w(i,3)
    w(-1,2);w(-1,1,rep('n'))
    w(4,-1,rep('n'));w(4,-2)
    for b in (-3,-7):
        for a in range(4 if b==-3 else 1,N+1):
            w(a,b,dust if a==N or (a==4 and b==-3) else rep('e' if b==-3 else 'w',4))
    for b in (-4,-5,-6):w(N,b)
    for b in range(-7,0):w(0,b,rep('s') if b==-1 else dust)
    for a in range(2,25):w(a,0,rep('e') if a in (3,13,23) else dust)
    # top drives the controller, intermediate tap drives the OR line.
    f.rise(x+24,y,z,24)
    line(f,[(x+24,20,z),(-6,20,z)],CYAN,11,[1])
    f.wire(x+25,4,z,rep('e'),ORANGE)
    f.wire(x+26,4,z,dust,ORANGE)
    return x+24,y,z

def edge(f):
    z=-76; y=4
    x=-28
    def w(i,j=0,s=dust):f.wire(x+i,y,z+j,s,ORANGE)
    # pulse on leading edge: subtract a delayed copy
    w(0,0,'comparator[facing=west,mode=subtract]')
    w(-1);w(-2);w(-3,0,rep('e'));w(1);w(2,0,rep('e'));w(3)
    w(-4);w(-4,1,rep('s',4));w(-4,2)
    for i in (-4,-3,-2,-1,0):w(i,3,rep('e',4) if i==-2 else dust)
    w(0,2);w(0,1,rep('n',4))
    line(f,[(-45,4,z),(-32,4,z)],ORANGE,11,[2,10])
    return (x+3,4,z)
def tune(f,origin,tip,path,target):
    d=trace_wire(f.b,origin,lambda x:True)[tip]
    assert target>=d and (target-d)%2==0,(tip,target,d)
    need=(target-d)//2
    for p in path:
        if not need:break
        q=f.b[p]
        add=min(need,3)
        if q.startswith('repeater[delay=1,'):
            f.b[p]=q.replace('delay=1','delay='+str(1+add));need-=add
        elif q==dust:
            add=min(need,4);f.b[p]=rep('s',add);need-=add
    assert not need,(need,tip)

def pulse(f,rx,face):
    ends={}
    for j,(n,z) in enumerate(KEYPORT.items()):
        ends[n]=stretch(f,-72,z)
        if n=='cpu':
            line(f,[(-100,-4,-96),(-94,-4,-96),(-94,-4,z),(-75,-4,z)],ORANGE,10,[1])
            # drive the last repeater from the bridge
            continue
        # Crossing harness. At the crossings the three sets are at -28,-20,-12.
        a=220+6*j;b=184+4*j
        line(f,[(face+30,-28,b),(a,-28,b),(a,-28,b-1),(a,-20,b-9),(a,-20,z+18),(a,-12,z+10),
                (a,-12,z+6),(-78,-12,z+6),(-86,-4,z+6),(-90,-4,z+6),(-90,-4,z),(-75,-4,z)],
                CYAN if j%2 else PURPLE,12,[1,face+30-a-1])
    for j,(n,z) in enumerate(KEYPORT.items()):
        start=(-100,-4,-96) if n=='cpu' else (face+30,-28,184+4*j)
        route=trace_wire(f.b,start,lambda x:True)
        assert [q for q,v in KEYPORT.items() if (-74,-4,v) in route]==[n],n
    # OR on a perpendicular bus. Each tap has a dedicated isolator.
    for j,z in enumerate(KEYPORT.values()):
        if j:
            f.wire(-45,4,z-1,rep('s'),AMBER)
        for v in range(z,z+11 if j<8 else -75):
            f.wire(-45,4,v,rep('s') if j==8 and v in (-103,-92,-81) else dust,AMBER)
    start=edge(f)
    # delay along Z before the replicated master edge
    ex=[1,6,22,483]
    line(f,[start,(-20,4,-76),(-20,4,340),(-56,4,340),(-56,4,360),(-49,4,360)],ORANGE,11,ex)
    am=(-49,4,360);bs=(-45,2,368)
    tune(f,start,am,[(-20,4,z) for z in range(-69,330)],MA)
    # two branches see a common root, independent of distance to the panels
    line(f,[am,(-49,4,406),(-45,4,406),(-45,4,399),(-45,2,397),bs],AMBER,10,[1,48,85])
    tune(f,am,bs,[(-49,4,z) for z in range(363,405)],PHASE)
    for i,(p,end,dx) in enumerate([(am,(-16,20,360),18),(bs,(-22,18,368),24)]):
        x,y,z=p;mat=[ORANGE,AMBER][i]
        f.rise(x,y,z,16)
        line(f,[(x,y+16,z),end],mat,12,[1])
        line(f,[p,(rx-dx,y,z)],mat,12,[1,rx-dx-x-1])
        f.rise(rx-dx,y,z,16,1,'orange_stained_glass')
    # BUSY = active OR a delayed copy. Stays on throughout latch recovery.
    line(f,[(-45,4,-76),(-45,4,-18),(-40,4,-18),(-32,-4,-18),(-26,-4,-18),(-18,-12,-18),
            (-12,-12,-18),(-4,-20,-18),(2,-20,-18),(10,-28,-18),(16,-28,-18),(24,-36,-18),
            (80,-36,-18),(80,-36,220),(102,-36,220)],AMBER,11,[1])
    line(f,[(102,-36,220),(320,-36,220)],AMBER,12,[1,217])
    line(f,[(102,-36,220),(102,-36,216),(320,-36,216),(320,-36,220)],AMBER,12,[1,225])
    for x in range(103,103+ECHO):f.b[x,-36,216]=rep('e',4)
    line(f,[(320,-36,220),(face,-36,220),(face+8,-28,220),(face+30,-28,220)],AMBER,12,[1,face+29-320])
    return dict(active=ends,start=start,master=am,slave=bs)
if __name__=='__main__':
    f=Fab();h=pulse(f,708,1154);print(h);f.info()
