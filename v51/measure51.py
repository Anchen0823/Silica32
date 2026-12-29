"""Measure a real pad move, far-write and expansion connector load before release."""
from accept5 import *
from commands5 import drive
def measure():
    h=get()
    sample(h,'prewave51',cleanbridge(h)+seed(h),Screen(),True)
    b=h['pad']
    expected=Screen();expected.send('left')
    pts={'busy':b['busy'],'hit':b['hit'],'ma':h['master'],'sl':h['slave']}
    old=Screen().layers()[0]
    new=expected.layers()[0]
    for r in range(24):
        for k in range(16):
            if (old[r]^new[r])>>k&1:
                pts[f'p{k}_{r}']=h['tiles']['lamps'][k,r]
    def trace(cmds,name,pts):
        cmds+=['@fast 4',*[read(p) for p in pts.values()]]*900
        data=parse(batch(cmds,name))
        for n,p in pts.items():
            last=None; edges=[]
            for t,r in data.items():
                if p not in r:continue
                v=blockval(r[p])
                if last!=v:edges.append([t,v])
                last=v
            print(name,n,edges[:8],flush=True)
    trace([use(b['buttons']['left'])],'wave51',pts)
    sample(h,'left51',[],expected,True)
    sample(h,'seed51',seed(h),Screen(),True)
    far=h['tiles']['lamps'][15,23]
    word=0xffffb9
    pts={'near':h['tiles']['lamps'][0,23],'far':far,'busy':b['busy']}
    trace(drive(h,word)[:-1],'far51',pts)
    cmd=Screen();cmd.send(word)
    sample(h,'farcheck51',[],cmd,True)
    sample(h,'recovery51',cleanbridge(h)+seed(h),Screen(),True)
if __name__=='__main__':measure()
