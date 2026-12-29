"""Full Silica V5 physical installation. All positions are overworld blocks."""
from routes4 import *
import datapath4,console4,scope4,imem4
from fab import xyz,read,blockval,use,ext,batch,parse,torch,mc
from studio import blend,shift
from timing3 import trace_wire
from ooo import experiments
from program import *
from imem import preset
import gc
from game5 import WORDS
CPU=(DX+472,7,18,90,-10)
PERIOD=3720
PHASE=336
R=DX+datapath4.RIGHT
ctrlroots=[(CX-18,-36,CM),(CX-24,-38,CS)]
dataroots=[(DX-18,36,360),(DX-24,34,368)]
roots=ctrlroots+dataroots
def clocks(f,points,height):
    for x,y,z in points:
        f.rise(x,y,z,height,-1,'orange_stained_glass')
        f.wire(x+1,y,z)
        for t in range(y+16,y+height+1,16):f.b[x+2,t-1,z]='orange_stained_glass'
def ctrl(f):
    h=control(f)
    clocks(f,ctrlroots,Y(max(h['g']))+36)
    return h
def datapath(f):
    a=datapath4.slices(Shift(f,DX),32)
    for n,z in datapath4.BUS.items():
        top=max(g.y for g in a if n in g.bus)
        f.rise(DX-6,36,z,top-36)
        line(f,[(CX+W+48,36,z),(DX-6,36,z)],'lime_concrete',12,[1,DX-6-(CX+W+48)-1])
    clocks(f,dataroots,a[-1].y-36)
    prop=432
    spiral(f,R+4,a[-1].y,prop,-4,'magenta_concrete')
    for g in a:
        for j in [1,2,3]:f.wire(R+j,g.y,prop,rep('e') if j==2 else dust)
    line(f,[(R+4,-4,prop),(CX+W+48,-4,prop)],'magenta_concrete',12,[2,R+4-(CX+W+48)-1])
    return a
def clockfeed(f):
    # A common bus feeds four separately delay-matched spurs at its first edge.
    y=-42
    left=CX+W+48
    start=(R,-20,-100)
    sep=[(1008,360),(1016,368)]
    leads=[(272,CM),(280,CS)]
    taps=[x for x,_ in leads+sep]
    # Westbound distribution rail below all controller planes.
    pts=[start,(1116,-20,-100),(1105,-31,-100),(1100,-31,-100),(1089,y,-100),(272,y,-100)]
    force=[1]
    for x in taps:
        for q in [x-1,x+1]:
            if 272<q<1086:force.append(R-q)
    line(f,pts,'orange_concrete',13,force)
    branches=[]
    for j,(x,z) in enumerate(leads):
        end=ctrlroots[j]
        rise=end[1]-y
        branches.append([(x,y,-100),(x,y,z),(288,y,z),(288+rise,y+rise,z),end])
    for j,(x,z) in enumerate(sep):
        end=dataroots[j];v=y
        pts=[(x,y,-100),(x,y,z)]
        for i in range(10):
            x-=5;pts.append((x,v,z))
            slope=min(8,end[1]-v)
            x-=slope;v+=slope;pts.append((x,v,z))
        branches.append(pts+[end])
    for j,pts in enumerate(branches):
        x=pts[0][0]
        line(f,pts,'orange_concrete' if j%2==0 else 'yellow_concrete',12,[1])
        # Fill the long straight stretch with repeaters as needed, never using turns.
        way=-1 if j<2 else 1
        end=pts[1][2]
        locs=[(x,y,z) for z in range(-100+way,end-way,way)]
        for p in locs[4:300:4]:f.b[p]=rep('n' if j<2 else 's')
    t=trace_wire(f.b,start,lambda x:True)
    delays=[]
    for j,pts in enumerate(branches):
        x=pts[0][0]
        target=360+PHASE*(j%2)
        dt=target-t[pts[-1]]
        assert dt>=0 and dt%2==0,(j,target,t[pts[-1]])
        d='n' if j<2 else 's';way=-1 if j<2 else 1
        for z in range(-100+way,pts[1][2]-way,way):
            p=(x,y,z)
            if f.b[p]==rep(d):
                n=min(dt//2,3);f.b[p]=rep(d,1+n);dt-=2*n
                if not dt:break
        assert not dt,(j,dt)
    for j,(x,y,z) in enumerate(roots):
        p=x+(-1 if j<2 else 2),y,z
        assert f.b[p]==dust
        f.b[p]=rep('e' if j<2 else 'w')
    tt=trace_wire(f.b,start,lambda x:True)
    for j,pt in enumerate(roots):
        assert tt[pt]==362+PHASE*(j%2),(j,tt[pt])
    return [tt[k] for k in roots]
def ext4(f,period=PERIOD):
    h=imem4.front4(f,CPU)
    h['scope']=scope4.scope(f,CPU)
    sub=Fab()
    co=console4.build_console(sub,period,scope4.POSITION)
    delta=(DX,0,0)
    h.update(shift(co,delta))
    blend(f,sub,delta)
    left=CX+W+48
    for j in range(4):
        z=24+4*j
        line(f,[(left,-36,z),(left+7,-36,z),(left+7,-36,z+2),(R,-36,z+2)],'cyan_concrete',13,[1,R-left+1])
    for z in [-140,-144]:
        line(f,[(R,-20,z),(left,-20,z)],'magenta_concrete',12,[1,R-left-1])
    ck=Fab()
    h['times']=clockfeed(ck)
    ck.b.pop((R,-21,-100))
    blend(f,ck,(0,0,0))
    return h
def build_all():
    f=Fab();h=ext4(f)
    h.update(ctrl(f));h['a']=datapath(f)
    return f,h
if __name__=='__main__':
    f=Fab();h=ext4(f);print(h['times']);f.info()
    if 'all' in sys.argv:
        h.update(ctrl(f));f.info()
        h['a']=datapath(f)
        f.info()

