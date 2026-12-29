"""Automated acceptance on the Fabricator's local vanilla V5 save."""
from test4 import *
from fabric5 import seed,statebits
from world5 import get,HOME
from game5 import Screen
from gpucheck5 import PORT,VALID,read_pins
from program import *
from game5 import WORDS
import time,json

def points(h,full=False):
    pts={p for p,b in statebits(h,Screen())}
    for x,y,z in h['tiles']['lamps'].values():
        pts.add((x,y,z))
        if full:
            for i in range(-2,3):
                for j in range(-2,3):pts.add((x,y+i,z+j))
    pts.update([*h['active'].values(),*h['cmd'].values(),h['start'],h['master'],h['slave'],*h['tiles']['roots'],
                h['tiles']['hit'],h['pad']['hit'],h['pad']['busy'],*h['bridge']['bits'],h['bridge']['pulse'],*h['cpins'].values()])
    return [read(p) for p in sorted(pts)]
def describe(h,w,s,full=False):
    v=lambda p:blockval(w[p])
    def bits(n,m):return sum(v(h['ctrl'][n+str(i)][1])<<i for i in range(m))
    sim,hit=s.layers()
    field={p:b for p,b in statebits(h,s)}
    delta=[(p,b,w[p]) for p,b in field.items() if v(p)!=b or 'locked=true' not in w[p]]
    field={}
    for (k,r),(x,y,z) in h['tiles']['lamps'].items():
        field[x,y,z]=sim[r]>>k&1
        if full:
            for a in range(-2,3):
                for b in range(-2,3):field[x,y+a,z+b]=sim[r]>>k&1
    for p in [*h['active'].values(),h['pad']['busy'],h['start'],h['master'],h['slave'],*h['tiles']['roots'],h['bridge']['pulse']]:field[p]=0
    for p in [h['tiles']['hit'],h['pad']['hit']]:field[p]=hit
    delta.extend((p,b,w[p]) for p,b in field.items() if v(p)!=b)
    result=dict(x=bits('qx',4),y=bits('qy',5),p=bits('pic',16),en=v(h['ctrl']['vis'][1]),hit=v(h['pad']['hit']),
            bridge=sum(v(p)<<j for j,p in enumerate(h['bridge']['bits'])),busy=v(h['pad']['busy']),
            bg=[sum(v(h['tiles']['ff'][k,r][1])<<k for k in range(16)) for r in range(24)],
            screen=[sum(v(h['tiles']['lamps'][k,r])<<k for k in range(16)) for r in range(24)],diff=len(delta))
    print('xy',result['x'],result['y'],'p',hex(result['p']),'en',result['en'],'hit',result['hit'],'busy',result['busy'],'bus',hex(result['bridge']),'diff',len(delta),delta[:2],flush=True)
    return result
def sample(h,name,cmds,s,full=False):
    print('START',name,time.strftime('%H:%M:%S'),flush=True)
    w=list(parse(batch(['tick rate 3000','@sync 5000',*cmds,*points(h,full),'@stats'],name)).values())[-1]
    res=describe(h,w,s,full)
    Path('qa',name+'.json').write_text(json.dumps(res,indent=1))
    assert not res['diff'],name
def pad(h,keys,label='pad',initial=True,mode='@fast'):
    s=Screen()
    cmds=seed(h) if initial else []
    for key in keys:
        if key=='clear':s.send(0)
        else:s.send(key)
        cmds+=[use(h['pad']['buttons'][key]),mode+' 3600']
        sample(h,label+'_'+key,cmds,s,True)
        cmds=[]
def cleanbridge(h):
    return ['@put '+xyz(p)+' repeater[facing=west,locked=true,powered=false]' for p in h['bridge']['bits']]+['@update '+xyz(p) for p in h['bridge']['bits']]
def cpu(h,words,steps,name):
    c=pinmap();s=sim4.Sim(words);d=Screen()
    init=prepare(c,words)+cleanbridge(h)+seed(h)
    ins=observe(c)+[read(p) for p in [*PORT,VALID]]
    reads=ins+points(h)
    raw=batch(['tick rate 3000','@sync 5000',*init,*reads],name+'_begin')
    def judge(w):
        diff=compare(c,s,w)
        print('CPU',s.cycle,fmt(readstate(c,w)),len(diff),list(diff.items())[:3],flush=True)
        assert not diff
        assert read_pins(w)==(s.signals()['gpu_word'] if s.signals()['gpu_valid'] else None)
        return read_pins(w)
    cmd=judge(list(parse(raw).values())[-1])
    press=use(c['panel']['auto'])
    cmds=[press]
    for j in range(steps):
        if j==steps-1:cmds+=['@fast '+str(PERIOD-120),press,'@fast 1920']
        else:cmds+=['@fast '+str(PERIOD)]
        cmds+=reads
    print('RUN',name,time.strftime('%H:%M:%S'),flush=True)
    data=parse(batch(cmds+['@stats'],name))
    events=[];last=0
    for t,w in data.items():
        if cmd is not None:d.send(cmd);last=cmd
        s.step()
        r=describe(h,w,d)
        events.append(dict(tick=t,cycle=s.cycle,command=cmd,**r,**{'cpu':readstate(c,w)}))
        cmd=judge(w)
        # The front panel BUSY lamp can still be winding down at the CPU sample.
        assert r['diff']==r['busy'] and r['bridge']==last
    assert len(events)==steps
    Path('qa',name+'.json').write_text(json.dumps(events,indent=1))
def finish(h):
    c=pinmap();s=sim4.Sim(WORDS)
    cmds=prepare(c,WORDS)+cleanbridge(h)+seed(h)+['@wait 120']+observe(c,1)+points(h,True)
    cmds+=['setworldspawn 2277 150 -756 90 -1','gamerule block_drops true','tick rate 20','save-all flush']
    w=list(parse(batch(['tick rate 3000','@sync 5000',*cmds],'checkout5')).values())[-1]
    assert not compare(c,s,w,1)
    r=describe(h,w,Screen(),True)
    assert not r['diff'] and not r['bridge']
    print('V5 PASSED',flush=True)
def main():
    checkworld();h=get()
    for arg in sys.argv[1:]:
        print('TEST',arg,time.strftime('%H:%M:%S'),flush=True)
        if arg=='cold':sample(h,'cold5',[],Screen(),True)
        elif arg=='reset':sample(h,'reset5',seed(h),Screen(),True)
        elif arg=='buttons':pad(h,['left','right','up','down','turn','home','stamp','clear'])
        elif arg=='vanilla':pad(h,['right'],'full',True,'@wait')
        elif arg=='demo':cpu(h,WORDS,12,'cpu_demo5')
        elif arg=='pair':
            words=[ri(1,0,-247),ri(2,0,0x70b),store(1,40),store(2,40),branch(0,0,4),store(0,40),store(0,40),store(0,40),branch(0,0,0)]+[0x13]*7
            cpu(h,words,9,'cpu_pair5')
        elif arg=='checkout':finish(h)
        else:raise ValueError(arg)
if __name__=='__main__':main()
