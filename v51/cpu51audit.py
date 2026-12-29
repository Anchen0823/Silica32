"""Read-only controller audit, one V5.1 plane at a time. No game running."""
from pathlib import Path
import json
from collections import Counter
from fab import Fab,rep,dust
import console4
import routes4
import pipeline
from world4 import PHASE,PERIOD

def levels(c,rows,side,st):
    """The local portion of routes4.control (no inter-plane trunks)."""
    invff=set(c.ff.values())
    for i in c.planes:
        f=Fab()
        g=routes4.Cell(f,routes4.Y(i),i)
        for n,lev in c.floor.items():
            if i!=lev:continue
            if n in c.ff:g.reg(c,n,rows[n],st)
            elif n not in invff and n not in c.inputs:g.nand(n,*c.gates[n],z=rows[n],x=st[n])
        for n,sign in side.items():
            if i not in c.span[n]:continue
            if c.floor[n]==i and n not in c.inputs:g.transmitter(n,sign)
            elif any(c.floor[k]==i for k in c.users[n]):g.inp(n,rows[n],right=sign=='R')
        if g.ffmap:
            old=pipeline.MA,pipeline.SL
            pipeline.MA,pipeline.SL=routes4.CM,routes4.CS
            try:g.buses()
            finally:pipeline.MA,pipeline.SL=old
        g.draw()
        yield i,g

def audit(c,rows,side,st):
    stats=Counter(); columns=set(); chunks=set()
    minima=dict(horizontal=15,nand=15)
    for i,g in levels(c,rows,side,st):
        y=g.y
        b=g.f.b
        stats.update([s.split('[')[0] for s in b.values()])
        columns.update((x,z) for x,y,z in b)
        chunks.update(((routes4.CX+x)//16,z//16) for x,y,z in b)
        for (n,),args,_,_ in g.gates:
            x=g.stations[n]
            out=rows[n]+3
            for a in args:
                ra=rows[a]
                src=g.src[a]
                assert b[x,y,ra+1]==rep('s')
                assert b[x,y,ra]==dust
                step=1 if src<x else -1
                power=1 if a in g.stations else 15
                for u in range(src+step,x+step,step):
                    block=b[u,y,ra]
                    if block==dust:
                        power-=1
                        assert power>0,(i,n,a,src,u,x)
                        minima['horizontal']=min(minima['horizontal'],power)
                    else:
                        assert block==rep('e' if step==1 else 'w')
                        power=16
                z=ra+2
                power=15
                step=1 if z<out else -1
                for u in range(z+step,out+step,step):
                    block=b[x,y+3,u]
                    if block==dust:
                        power-=1
                        assert power>0,(i,n,a,z,u,out)
                    else:
                        assert block==rep('s' if step==1 else 'n')
                        power=16
                power-=4
                assert power>0,(i,n,a,z,out)
                minima['nand']=min(minima['nand'],power)
    return dict(blocks=sum(stats.values()),columns=len(columns),chunks=len(chunks),
                wire=stats[dust],repeaters=stats['repeater'],min_segment_power=minima)

def main():
    c,rows,side,new=routes4.loadplan()
    baseline=Path('../src/qa/layout.json')
    if baseline.exists():
        a,b,old=json.loads(baseline.read_text())
        assert rows==a and side==b and set(new)==set(old)
        print('Changed NAND stations',sum(new[n]!=v for n,v in old.items()))
        original=audit(c,rows,side,old)
        print('V5 local control planes',original,flush=True)
    current=audit(c,rows,side,new)
    print('V5.1 local control planes',current,flush=True)
    if baseline.exists():
        for n in ('blocks','columns','chunks'):
            assert current[n]<=original[n],n
    f=Fab()
    h=console4.build_console(f,PERIOD)
    print('CPU phase',PHASE,console4.check_console(f,h,PERIOD))

if __name__=='__main__':main()
