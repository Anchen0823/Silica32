"""Translate the 39 control planes into physical NAND matrices and risers."""
from floor4 import *
from pipeline import Pipe,Fab,rep,dust,line,spiral
import pipeline
import time
CX=340
W=444
DX=CX+W+80
L=-6
class Shift:
    def __init__(self,f,x0=0,sign=1):
        self.base=f;self.x=x0;self.sign=sign
    def put(self,x,y,z,s):return self.base.put(self.x+self.sign*x,y,z,s)
    def rise(self,x,y,z,h,d=1,mat='light_blue_stained_glass'):
        return self.base.rise(self.x+self.sign*x,y,z,h,d*self.sign,mat)
    def wire(self,x,y,z,s=dust,m='smooth_stone'):
        if self.sign<0 and s.startswith('repeater'):
            s=s.replace('west','temp').replace('east','west').replace('temp','east')
        return self.base.wire(self.x+self.sign*x,y,z,s,m)
class Cell(Pipe):
    def __init__(self,f,y,i):
        super().__init__(f,y,['cyan_concrete','purple_concrete','orange_concrete','pink_concrete','blue_concrete','light_blue_concrete'][i%6],W)
    def plan(self):
        for (n,),args,x,_ in self.gates:
            assert x<=W-8 and x%4==0,(self.y,n,x)
            self.src[n]=x+2;self.stations[n]=x
            for k in args:self.loads[k].append(x)
    def reg(self,c,n,z,stations):
        self.pos=lambda a,b:z-4
        d=c.ff[n]
        self.ff(n,*c.gates[d],c='yellow_concrete')
        self.src.pop('d:'+n,None)
        self.rows[d]=self.rows.pop('d:'+n)
        self.loads[d]=self.loads.pop('d:'+n)
        self.gates[-1]=([d],c.gates[d],stations[d],False)
    def transmitter(self,n,r):
        if n in self.ffmap and r=='L':
            z=self.rows[n]
            for x in range(-6,0):
                self.f.wire(x,self.y,z,rep('w') if x in [-5,-1] else dust,'yellow_concrete')
            return
        self.out(n,right=r=='R')
def loadplan():
    c=hardware()
    row,side,stations=json.loads(Path('qa/layout.json').read_text())
    assert set(row)==set(c.floor) and set(stations)==set(c.gates)
    return c,row,side,stations
def control(f,plan=None):
    c,row,side,stations=loadplan() if plan is None else plan
    local=Shift(f,CX)
    invff={d:n for n,d in c.ff.items()}
    ext={c.key(n):(i,r,z) for n,(i,r,z) in c.ports.items()}
    ff={};gs={}
    for i in c.planes:
        y=Y(i)
        g=Cell(local,y,i)
        gs[i]=g
        for n,lev in c.floor.items():
            if i!=lev:continue
            if n in c.ff:
                g.reg(c,n,row[n],stations)
                ff[n]=tuple((x+CX,yy,z) for x,yy,z in g.ffmap[n])
            elif n not in invff and n not in c.inputs:
                g.nand(n,*c.gates[n],z=row[n],x=stations[n])
        for n in side:
            if i not in c.span[n]:continue
            if c.floor[n]==i and n not in c.inputs:
                g.transmitter(n,side[n])
            elif any(c.floor[k]==i for k in c.users[n]):
                g.inp(n,row[n],right=side[n]=='R')
        if g.ffmap:
            old=pipeline.MA,pipeline.SL
            pipeline.MA,pipeline.SL=CM,CS
            g.buses()
            pipeline.MA,pipeline.SL=old
        g.draw()
    # Trunk offsets measured outward from a local board pin. The interior path
    # always ends at an isolated repeater before the glass or downward stair.
    for n,r in side.items():
        s=1 if r=='R' else -1
        x=W if s==1 else L
        near=8 if s==1 else 34
        far=near+12
        z=row[n]
        lev=c.floor[n];top=max(c.span[n]);bot=min(c.span[n])
        if top>lev:
            f.rise(CX+x+s*near,Y(lev),z,Y(top)-Y(lev),-s,'cyan_stained_glass')
        if bot<lev:
            spiral(Shift(f,CX,s),s*x+far,Y(lev),z,Y(bot),'purple_concrete')
        for i in c.span[n]:
            isExt=n in ext and ext[n][0]==i
            transmit=i==lev and n not in c.inputs
            recv=not transmit and any(c.floor[t]==i for t in c.users[n])
            inward=n in c.inputs if isExt else not transmit
            trans=i==lev
            up=top>lev if trans else i>lev
            down=bot<lev if trans else i<lev
            points=[]
            if transmit or recv:points.append(0)
            if up:points.append(near)
            if down:points.append(far)
            if isExt:points.append(84+x if s==-1 else 48)
            if len(points)<2:raise ValueError((n,points,lev,i,transmit,recv,isExt))
            lo,hi=min(points),max(points)
            two_way=isExt and not inward and not transmit and recv
            assert not two_way,(n,points)
            force=set()
            if down:force.update([far-1,far+1,far+2,far+3,far+4])
            if up:force.add(near-1)
            if lo==0:force.add(1)
            if isExt:force.add(hi-1)
            pts=[(CX+x+s*d,Y(i),z) for d in [lo,hi]]
            if inward:pts.reverse()
            extra=[hi-t if inward else t-lo for t in force if lo<t<hi]
            if down:
                # When a wire feeds both towers, the near x must remain dust.
                assert far-near==12
            line(f,pts,'pink_concrete' if s>0 else 'cyan_concrete',interval=12,extra=extra)
            if up and isExt and n in c.inputs:
                # An incoming dual-ended tap has used up 10 units traversing
                # the gap from the downward coil to the upward glass tower.
                f.b[CX+x+s*(near+1),Y(i),z]=rep('e' if s<0 else 'w')
            if up:assert f.b[CX+x+s*near,Y(i),z]==dust
            if down:assert f.b[CX+x+s*far,Y(i),z]==dust
    return dict(c=c,g=gs,ff=ff,row=row,side=side,stations=stations)
if __name__=='__main__':
    f=Fab()
    h=control(f)
    f.info()
    print('FF',len(h['ff']))
