"""Commission the clock, program port, ROB and CDB against the physical latch bits."""
from fabric4 import *
import sim4,reference
from panel import segments
def shiftx(p,x):
    return p[0]+x,p[1],p[2]
def lamps(h,w):
    def dig(j):
        s=[''.join(c for c in 'abcdefg' if blockval(w[h['lamps'][j,c,k]])) for k in [-1,0,1]]
        return format(segments.index(s[0]),'X') if len(set(s))==1 and s[0] in segments else '?'
    return dig(1)+dig(0)
def probes(h,detail=0):
    c=h['c'];pins={}
    for n,ps in h['ff'].items():
        pins[n]=ps[1]
        if detail:pins['MA/'+n]=ps[0]
    for n,(i,r,z) in c.ports.items():
        pins[n]=(256 if r=='L' else CX+W+48,Y(i),z)
    for loc,n in c.scope.items():
        pins['lamp/'+n]=h['scope']['lamps'][loc]
    for j,p in enumerate(h['kbd']):pins['key/'+str(j)]=p
    for l,g in enumerate(h['a']):
        for n,ps in g.ffmap.items():
            pins['bit%d:'%l+n]=shiftx(ps[1],DX)
            if detail:pins['MA/bit%d:'%l+n]=shiftx(ps[0],DX)
        if detail>=2:
            for n,p in g.pins.items():
                pins['bit%d:'%l+n]=shiftx(p,DX)
    if detail:
        for i,g in h['g'].items():
            for n,p in g.pins.items():pins[f'F{i}/'+n]=shiftx(p,CX)
    return pins
def observe(h,detail=0):
    return [read(p) for p in sorted(set([*probes(h,detail).values(),*h['lamps'].values()]))]
def compare(h,s,w,detail=0):
    c=h['c'];sig=s.signals()
    for n in c.ports:
        if n not in sig:sig[n]=sig[c.key(n)]
    ids=s._id
    def exp(n):
        if n.startswith('lamp/'):return sig[n[5:]]
        if n.startswith('key/'):return (s.key>>int(n[4:]))&1
        if n.startswith('F') or n.startswith('MA/'):n=n.split('/',1)[1]
        return s._v[ids[n]]
    delta={}
    for n,p in probes(h,detail).items():
        if p not in w:raise KeyError((n,p))
        have=blockval(w[p])
        if n.startswith('bit') and n not in ids:continue
        if exp(n)!=have:delta[n]=(have,exp(n))
    screen=lamps(h,w)
    if screen!='%02X'%s.mem[8]:delta['screen']=(screen,'%02X'%s.mem[8])
    return delta
def readstate(h,w):
    v={n:blockval(w[pt]) for n,pt in probes(h).items()}
    def b(n):return sum(v[n+str(i)]<<i for i in range(4))
    def word(n):return sum(v[f'bit{i}:'+n]<<i for i in range(8 if n=='m8' else 32))
    def bits(ls):return ''.join(str(v['lamp/'+n]) for n in ls)
    status=[bits([h['c'].scope[k,i] for i in range(8)]) for k in range(8)]
    return dict(pc=b('pc'),slots=[b(U(i,'pc')) if v[U(i,'v')] else None for i in range(8)],
        ready=[v[U(i,'done')] for i in range(8)],busy=[v[U(i,'busy')] for i in range(8)],
        regs=[word('x'+str(i)) for i in range(1,4)],mem=[word('m'+str(i)) for i in range(9)],
        q=[word('q'+str(i)) for i in range(8)],display=lamps(h,w),panel=status,
        bht=[v['hi'+str(j)]*2+v['lo'+str(j)] for j in range(4)])
def fmt(r):
    return '%X '%r['pc']+''.join('-' if x is None else '%X'%x for x in r['slots'])+' D'+r['panel'][6]+' A'+r['panel'][5]+' B'+r['panel'][4]+' C'+r['panel'][0]+' R'+'/'.join('%X'%x for x in r['regs'])+' '+r['display']+' P'+''.join(map(str,r['bht']))
def inspect(h,s,raw,name,detail=0,advance=True):
    states=[]
    for tick,w in parse(raw).items():
        if h['ff']['pc0'][1] not in w:continue
        if advance:s.step()
        delta=compare(h,s,w,detail)
        row=readstate(h,w)
        print(name,s.cycle,tick,fmt(row),'diff',len(delta),list(delta.items())[:6],flush=True)
        states.append(dict(tick=tick,**row,delta=delta))
        if delta:
            Path(f'qa/{name}_bad.json').write_text(json.dumps(delta,indent=2))
            break
    Path(f'qa/{name}.json').write_text(json.dumps(states,indent=1))
    assert states
    return states
def auto(h,n,wait='@fast',detail=0):
    switch=use(h['panel']['auto'])
    obs=observe(h,detail)
    cmds=[switch]
    for j in range(n):
        if j==n-1:
            cmds += [wait+' '+str(PERIOD-120),switch,wait+' 1240']
        else:cmds.append(wait+' '+str(PERIOD))
        cmds+=obs
    return cmds+['@stats']
def step(h,detail=1,measure=False,wait='@fast'):
    c=[use(h['panel']['step'])]
    if measure:
        for k in range(840):
            c.extend([wait+' 1',read(h['panel']['pulse']),*[read(x) for x in roots]])
        c+=[wait+' '+str(PERIOD+360)]
    else:c+=[wait+' '+str(PERIOD+1200)]
    return c+observe(h,detail)+['@stats']
def run(h,cmds,name):
    checkworld()
    print('START',name,time.strftime('%H:%M:%S'),flush=True)
    out=batch(['tick rate 3000','@sync 5000',*cmds],name)
    print(time.strftime('%H:%M:%S'),out[-206:],flush=True)
    return out
def pulses(h,raw):
    data=parse(raw)
    for p in [h['panel']['pulse'],*roots]:
        vals=[t for t,r in data.items() if p in r and blockval(r[p])]
        print(p,'pulse',len(vals),vals[:1],vals[-1:])
def exercise(h,words,n,name,detail=0,wait='@fast',init=True,protect=False):
    s=sim4.Sim(words)
    s.protect=protect
    raw=run(h,(prepare(h,s.words) if init else [])+auto(h,n,wait,detail),name)
    states=inspect(h,s,raw,name,detail)
    return len(states)==n and not any(r['delta'] for r in states)
if __name__=='__main__':
    h=pinmap()
    for op in sys.argv[1:]:
        s=sim4.Sim(WORDS)
        if op=='init':
            initialize(h)
        if op in ['reset','cold']:
            out=run(h,([] if op=='cold' else prepare(h))+observe(h,2)+['@stats'],'reset4')
            sts=inspect(h,s,out,'reset4',2,False)
            if sts[-1]['delta']:break
        if op=='step':
            raw=run(h,step(h,2,True),'step4')
            pulses(h,raw)
            sts=inspect(h,s,raw,'step4',2)
            if sts[-1]['delta']:break
        if op=='demo':
            if not exercise(h,WORDS,12,'demo4',0):break
        if op in reference.cases and op!='demo':
            words,n=reference.cases[op]
            if not exercise(h,words,n,'v4_'+op,0):break

