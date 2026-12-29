from imem import *
from front import *
from addr import address
from keypad import keypad
from viewer import viewer
from turbo import turbo,PERIOD
from siteplan import *
K=(4,-20,-56)
A=(-32,-24,72)
V=(0,-9,-208)
def shift(pt,delta,turn=False):
    if isinstance(pt,dict):return {k:shift(v,delta,turn) for k,v in pt.items()}
    if isinstance(pt,list):return [shift(v,delta,turn) for v in pt]
    if isinstance(pt,tuple) and len(pt)==3 and all(type(v)==int for v in pt):
        return tuple(x*(-1 if turn and j!=1 else 1)+d for j,(x,d) in enumerate(zip(pt,delta)))
    return pt
def mirror(s):
    for a,b in [('west','east'),('north','south')]:s=s.replace(a,'#@#').replace(b,a).replace('#@#',b)
    return s
def blend(f,sub,delta,turn=False):
    for pt,s in sub.b.items():f.put(*shift(pt,delta,turn),mirror(s) if turn else s)
    f.init.update(shift(pt,delta,turn) for pt in sub.init)
    for cmd in sub.extra:
        if cmd.startswith('setblock '):
            op,x,y,z,s=cmd.split(' ',4)
            f.extra.append(op+' '+xyz(shift(tuple(map(int,[x,y,z])),delta,turn))+' '+(mirror(s) if turn else s))
        else:raise ValueError(cmd)
def module(f,call,delta,turn=False):
    b=Fab()
    k=call(b)
    blend(f,b,delta,turn)
    return shift(k,delta,turn)
def data(f):
    # Southbound data bus under the clock trunks. Readback returns above it.
    for i in range(32):
        x=12+4*i
        pts=[(x,-20,-56),(x,-20,-54),(x,-28,-46),(x,-28,-42),(x,-36,-34),(x,-36,-30),(x,-42,-24),(x,-42,1),(x,-36,7),(x,-36,11),(x,-30,17),(x,-26,21),(x,-26,50),(x,-30,54),(x,-30,62)]
        line(f,pts,'light_blue_concrete',12,[1,117])
        x-=4
        turn=-232-4*i
        pts=[(x,-9,62),(x,-9,-184),(x,-17,-192),(x,-17,turn),(-x+2,-17,turn),(-x+2,-17,-187),(-x,-17,-187),(-x,-17,-190),(-x,-9,-198),(-x,-9,-208)]
        line(f,pts,'cyan_concrete',12,[1])
        f.b[-x,-9,-207]=rep('n')
def port(f):
    buttons={};LEDS=[]
    for i,name in enumerate(['home','next','write']):
        z=-151+i*4;x=-104+i*4;end=-76+4*i
        j=-62-8*i
        f.put(-92,-10,z,'waxed_cut_copper' if i==2 else 'polished_blackstone')
        buttons[name]=f.put(-91,-10,z,'stone_button[face=wall,facing=east]')
        pts=[(-93,-10,z),(x,-10,z),(x,-10,-140),(x,-18,-132),(x,-18,-128),(x,-26,-120),(x,-26,j),(end,-26,j),(end,-26,24)]
        line(f,pts,'orange_concrete',12,[1])
        f.b[-93,-10,z]=rep('w')
        f.b[end,-26,23]=rep('s')
    for i in range(4):
        x=-55-i*6;z=-154+4*i
        head=x;x=[-55,-61,-66,-74][i]
        line(f,[(head,-9,24),(head,-9,21),(x,-9,21),(x,-9,19),(x,-17,11),(x,-17,7),(x,-25,-1),(x,-25,-5),(x,-33,-13),(x,-33,z),(-109,-33,z)],'yellow_concrete',12,[1])
        f.b[-108,-33,z]=rep('w')
        f.rise(-109,-33,z,32)
        line(f,[(-109,-1,z),(-106,-1,z),(-100,-7,z),(-93,-7,z)],'yellow_concrete',12,[1,12])
        LEDS.append(f.put(-92,-7,z,'redstone_lamp'))
    return buttons,LEDS
def equipment(f):
    for z in range(72,133,4):
        for h in [-13,-25]:del f.b[-32,h,z]
    k=module(f,keypad,K);ad=module(f,lambda s:address(s,remote=True),A)
    data(f);ctrl,led=port(f)
    return k,ad,ctrl,led
def combined(part=False):
    if part:
        f,r,locks,out=raw()
        a=d=p=lamps=kbd=panel=None
    else:
        f,a,d,r,p,lamps,kbd,panel=whole(demo)
        f.b.update(upgrades(f,p).b);turbo(f)
        locks,out=make(f,r)
    k,ad,ctrl,led=equipment(f)
    view=module(f,viewer,V,True)
    return f,dict(view=view,a=a,d=d,r=r,p=p,lamps=lamps,kbd=kbd,panel=panel,locks=locks,out=out,k=k,ad=ad,ctrl=ctrl,led=led)
if __name__=='__main__':
    f,h=combined();f.info()
    print(h['ctrl'],h['led'])




