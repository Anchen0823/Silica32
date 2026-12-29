"""Five independent positive edge buttons and a two-phase game clock.

All coordinates are local to the game board. Durations are Java game ticks.
Input pulses are 30 gt for wood buttons or 22 gt at the CPU port.
Leave at least hold+40 gt between accepted requests at the same input.
Do not issue a new action until the game logic has also had time to settle.
"""
from fab import Fab, dust, rep
from panel import line
from console4 import _walk
from timing3 import delay

KEYS=('left','right','turn','down','reset')
Z={name:-88+12*j for j,name in enumerate(KEYS)}
CPU=(80,-56,-52)
MA=(322,-36,-708)
SL=(316,-38,-700)
BUSY=(880,-56,-20)
OR=(175,-48,-30)
EDGE=(193,-48,-30)
SHAPE=(191,-48,-30)
SIDE=(192,-48,-29)
CYAN='cyan_concrete'
GOLD='yellow_concrete'
ORANGE='orange_concrete'
MAGENTA='magenta_concrete'


def extend(f,paths,extra):
    """Insert extra even delays only on the interiors of straight runs."""
    assert extra>=0 and not extra%2,extra
    dirs={'e':(1,0),'s':(0,1),'w':(-1,0),'n':(0,-1)}
    for a,d,n in paths:
        dx,dz=dirs[d]
        for step in range(n):
            if not extra:return
            q=(a[0]+step*dx,a[1],a[2]+step*dz)
            old=f.b[q]
            t=delay(old)
            assert not t or old==rep(d,t//2),(q,d,old)
            add=min(extra,8-t)
            f.b[q]=rep(d,(t+add)//2)
            extra-=add
    if extra:raise ValueError(f'Insufficient straight run for {extra} extra game ticks')


def latch(f,z,hold):
    # A short raw pulse is sampled *before* the latch and later resets
    # its side input. Reset therefore lasts just the original 22 or 30 gt.
    # Taking the delay from the latch itself would double recovery time.
    c=148
    def w(a,b=0,s=dust):
        return f.wire(c+a,-56,z+b,s,ORANGE)
    w(0,0,'comparator[facing=west,mode=subtract]')
    for a in range(-12,0):w(a,0,rep('e') if a==-2 else dust)
    w(1);w(1,1,rep('s'));w(1,2)
    for a in (-1,0,1):w(a,3)
    w(-1,2);w(-1,1,rep('n'))
    for a in range(2,25):w(a,0,rep('e') if a in (3,13,23) else dust)
    for b in range(-1,-8,-1):w(-12,b,rep('n') if b==-1 else dust)
    n=(hold-82+15)//16
    # 2n+10 delay repeaters. The side entry adds 2 gt net versus
    # the direct set branch. Shorten the last few repeaters as required.
    shorten=(16*n+82-hold)//2
    for b,start,way in [(-7,-11,'e'),(-3,1,'w')]:
        for a in range(start,n):
            step=min(shorten,3)
            w(a,b,rep(way,4-step));shorten-=step
    assert shorten==0
    for b in range(-7,-2):w(n,b)
    w(0,-3);w(0,-2);w(0,-1,rep('s'))
    return (149,-56,z)


def wire_key(f,i,name,hold):
    z=Z[name]
    # Westbound button lines and the eastbound CPU pulse meet beneath
    # the down key. Both incoming repeaters point into a glass riser.
    start=(880,-56,z)
    line(f,[start,(876,-56,z),(868,-64,z),(864,-64,z),(856,-72,z),
            (118,-72,z)],CYAN,12,[1,3,14,25,761])
    if name=='down':
        line(f,[CPU,(84,-56,z),(92,-64,z),(96,-64,z),(104,-72,z),
                (118,-72,z)],MAGENTA,12,[1,3,14,25,37])
    f.rise(118,-72,z,16)
    line(f,[(118,-56,z),(136,-56,z)],CYAN,12,[1,17])
    active=latch(f,z,hold)
    f.rise(172,-56,z,16)
    line(f,[(172,-40,z),(182,-40,z),(186,-36,z),(256,-36,z)],CYAN,12,[1,8,83])
    # Compensate one OR-bus repeater per subsequent tap. All five
    # controls see the same delay between the board pin and the clock.
    f.wire(173,-48,z,rep('e',1+min(i,3)),GOLD)
    f.wire(174,-48,z,rep('e',1+max(0,i-3)),GOLD)
    return start,active,(256,-36,z)


def edge(f):
    for z in range(-88,-29):
        f.wire(175,-48,z,rep('s') if z+1 in tuple(Z.values())[1:] else dust,GOLD)
    line(f,[OR,(188,-48,-30)],ORANGE,11,[1,11])
    def w(a,b=0,s=dust):
        f.wire(192+a,-48,-30+b,s,ORANGE)
    # Compare an input to a delayed copy. The two arms differ by 22 gt.
    w(0,0,'comparator[facing=west,mode=subtract]')
    w(-1);w(-2);w(-3,0,rep('e'));w(1)
    w(-4,1,rep('s',4));w(-4,2)
    for a in range(-4,1):w(a,3,rep('e',4) if a==-2 else dust)
    w(0,2);w(0,1,rep('n',4))


def busy_tail(f,hold,busy):
    # OR delayed copies of the stretched key. Adjacent copies overlap
    # throughout the active interval. Repeated requests extend BUSY.
    start=(224,-56,-20);end=(860,-56,-20)
    line(f,[OR,(175,-48,-20),(181,-48,-20),(189,-56,-20),start],
         MAGENTA,12,[1,13,15,25,58])
    line(f,[start,end],MAGENTA,12,[1,635])
    direct=_walk(f,start)[end]
    target=busy-hold
    taps=0
    if target:
        taps=(target+hold-97)//(hold-96)
        assert -20+4*taps<=650
        for k in range(1,taps+1):
            z=-20+4*k
            line(f,[(224,-56,z-4),(224,-56,z)],MAGENTA,12,[1])
            line(f,[(860,-56,z),(860,-56,z-4)],MAGENTA,12,[1])
            line(f,[(224,-56,z),(860,-56,z)],MAGENTA,12,[1,635])
            paths=[((225,-56,z),'e',635)]
            wanted=direct+2*round(target*k/(taps*2))-4*k
            have=_walk(f,(224,-56,z))[(860,-56,z)]
            extend(f,paths,wanted-have)
    line(f,[end,BUSY],MAGENTA,12,[1,19])
    # Each branch can be probed independently by isolating its last
    # eastward repeater. This also detects dead spots in the delay line.
    times=[]
    for j in range(1+taps):
        removed={}
        for k in range(1+taps):
            if k!=j:
                q=(859,-56,-20+4*k)
                removed[q]=f.b.pop(q)
        times.append(_walk(f,OR)[BUSY])
        f.b.update(removed)
    assert times[-1]-times[0]+hold==busy,times
    assert all(0<b-a<hold for a,b in zip(times,times[1:])),times
    return times


def clocks(f,ma,phase,lead):
    # Align MA from the actual controller inputs rather than the pad.
    trunk=[EDGE,(205,-48,-30),(205,-48,-708)]
    paths=[((205,-48,-31),'n',677)]
    if ma>5100:
        trunk.extend([(211,-48,-708),(211,-48,-100),(217,-48,-100),(217,-48,-708)])
        paths.extend([((211,-48,-707),'s',607),((217,-48,-101),'n',607)])
    joint=(230,-48,-708)
    line(f,trunk+[joint],ORANGE,12,[1])
    line(f,[joint,(298,-48,-708),(302,-52,-708),(318,-52,-708)],ORANGE,12,[1,66,74,87])
    f.rise(318,-52,-708,16)
    line(f,[(318,-36,-708),MA],ORANGE,12,[3])
    zturn=-680+max(0,(phase-640+15)//16)
    if zturn>-80:raise ValueError('Requested phase is too long')
    pts=[joint,(230,-48,zturn),(240,-48,zturn),(240,-48,-700),
         (282,-48,-700),(288,-54,-700),(312,-54,-700)]
    # Force repeaters around the six-step descent.
    knee=(zturn+708)+10+(zturn+700)+42
    line(f,pts,GOLD,12,[1,knee-2,knee+8,knee+29])
    f.rise(312,-54,-700,16)
    line(f,[(312,-38,-700),SL],GOLD,12,[3])
    net=_walk(f,EDGE)
    extend(f,paths,ma-lead-net[MA])
    legs=[((230,-48,-706),'s',zturn+706),((240,-48,zturn-1),'n',zturn+699),
          ((241,-48,-700),'e',41),((289,-54,-700),'e',23)]
    extend(f,legs,phase+net[MA]-net[SL])
    final=_walk(f,EDGE)
    assert final[MA]+lead==ma and final[SL]-final[MA]==phase
    return final[MA],final[SL]


def build(f,ma=1160,phase=240,hold=1420,busy=2620):
    """Return input, output and probe coordinates, and measured delays.

    ma is measured from the board key input, phase from MA to SL. busy
    is the high width at the BUSY output. Hold and busy are in game ticks.
    """
    if any(type(t)!=int or t%2 for t in (ma,phase,hold,busy)):
        raise ValueError('Use even integer game ticks')
    if not (240<=ma<=14000 and 40<=phase and 180<=hold<=10900 and
            hold<=busy<=hold+4800 and (busy==hold or busy-hold>=8)):
        raise ValueError('Unsupported delay settings')
    ports={};active={};inputs={}
    for i,n in enumerate(KEYS):ports[n],active[n],inputs[n]=wire_key(f,i,n,hold)
    edge(f)
    high=busy_tail(f,hold,busy)
    lead=[];front={};busy_lead=[]
    for name,origin in {**ports,'cpu':CPU}.items():
        n='down' if name=='cpu' else name
        z=Z[n]
        raw=_walk(f,origin)
        assert {q for q in KEYS if (147,-56,Z[q]) in raw}=={n},name
        assert raw[148,-56,z-1]-raw[147,-56,z]==hold
        out=_walk(f,active[n])
        assert set(inputs.values())&out.keys()=={inputs[n]},n
        assert out[SIDE]-out[SHAPE]==22
        assert (147,-56,z) in out and (148,-56,z-1) not in out
        lead.append(out[SHAPE]+2-out[inputs[n]])
        busy_lead.append(out[OR]+high[0]-out[inputs[n]])
        front[name]=raw[147,-56,z]+2+out[inputs[n]]
    assert len(set(lead))==len(set(busy_lead))==1
    clock=clocks(f,ma,phase,lead[0])
    assert f.b[321,-36,-708]==f.b[315,-38,-700]==f.b[879,-56,-20]==rep('e')
    return dict(ports=ports,cpu=CPU,inputs=inputs,active=active,ma=MA,sl=SL,
                busy=BUSY,start=EDGE,collector=OR,master=MA,slave=SL,
                timing=dict(front=front,ma=ma,phase=phase,hold=hold,busy=busy,
                            busy_on=busy_lead[0],busy_off=busy_lead[0]+busy,
                            min_interval=hold+40,width=22,edge_lead=lead[0],clock=clock))


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(description=__doc__)
    for n,v in dict(ma=1160,phase=240,hold=1420,busy=2620).items():
        ap.add_argument('--'+n,type=int,default=v)
    f=Fab()
    h=build(f,**vars(ap.parse_args()))
    f.info()
    print(h)
