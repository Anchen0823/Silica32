"""GPU expansion geometry. The CPU occupies the west of x=1138."""
from fab import Fab,rep,dust,ext
from panel import line
from studio import blend,shift
from routes4 import Shift
import draw5,sprite5,raster5,bridge5,pulse5,cabinet5
from pathlib import Path
import pickle,sys
BASE=1280,0,-960
SX=338
RX=380
FACE=RX+raster5.FACE
HOME=(BASE[0]+FACE+171.5,150,BASE[2]+204.5,90,-1)
def graphics():
    f=Fab()
    c,cout=draw5.control(f)
    h={'ctrl':c.ffmap,'cmd':cout,'cpins':c.pins.copy()}
    h.update(pulse5.pulse(f,RX,FACE))
    h['pad']=cabinet5.build(f,FACE,raster5.Z0)
    h['pad']['spawn']=HOME
    for j in range(24):
        z=draw5.CMD+4*j
        line(f,[(-40,20,z),(-6,20,z)],'light_blue_concrete',12,[1])
    sh=sprite5.build(Shift(f,SX))
    for n,p in sh['inputs'].items():
        q=shift(p,(SX,0,0));a=cout[n]
        line(f,[a,q],'cyan_concrete',12,[1,q[0]-a[0]-1])
    # The lower controller also drives the four row commands and five Y lines.
    for n,p in raster5.PORTS.items():
        q=shift(p,(RX,0,0))
        a=shift(sh['outputs'][n],(SX,0,0)) if n in sh['outputs'] else cout[n]
        assert a[1:]==q[1:],(n,a,q)
        line(f,[a,q],'lime_concrete' if n in sh['outputs'] else 'blue_concrete',12,[1,q[0]-a[0]-1])
    sub=Fab()
    raw=raster5.build(sub)
    raw['roots']=list(raw['roots'])
    raw['ff']={n:list(pair) for n,pair in raw['ff'].items()}
    h['tiles']=shift(raw,(RX,0,0))
    for (i,j,k),v in sub.b.items():
        if (RX+i,j,k) in f.b and j in (17,19,27,35,43,51) and i in (-24,-18,-6,raster5.FOLD-6):continue
        f.put(RX+i,j,k,v)
    del sub
    p=h['tiles']['hit']
    x,y,z=p
    links=[p,(x+10,y,z)]
    for j in range(6):
        z-=6;links.append((x+10,y,z))
        z-=8;y-=8;links.append((x+10,y,z))
    links.extend([(x+10,-28,224),(FACE+30,-28,224)])
    line(f,links,'magenta_concrete',12,[1])
    f.b[FACE+29,-28,224]=rep('e')
    h['ctrl']={n:list(pair) for n,pair in h['ctrl'].items()}
    h=shift(h,BASE)
    assert h['ctrl']['qx0'][0][0]==1285 and h['tiles']['ff'][0,0][0][0]==BASE[0]+RX+raster5.ORIGIN+5
    h['pad']['spawn']=HOME
    h['tiles'].update(face=BASE[0]+FACE,z0=raster5.Z0+BASE[2])
    # Translate in place only after routing the local screen.
    b=f.b
    f.b={(x+BASE[0],y,z+BASE[2]):v for (x,y,z),v in b.items()}
    del b
    f.init={shift(p,BASE) for p in f.init}
    subset=Fab();subset.extra=f.extra;f.extra=[];blend(f,subset,BASE)
    h['bridge']=bridge5.build(f)
    return f,h
def get():
    return pickle.loads(Path('qa/graphics.pkl').read_bytes())
def make():
    f,h=graphics()
    Path('qa/graphics.pkl').write_bytes(pickle.dumps(h))
    print(len(f.b),len(f.extra),ext(f.b),h['pad'],flush=True)
    return f,h
if __name__=='__main__':make()
