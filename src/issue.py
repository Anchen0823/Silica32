from logic import *
def execute(f,outputs,outs):
    # ID comparisons, EX operand selection, and MEM/WB write strobes.
    u=Pipe(f,12,'cyan_concrete')
    N,A,V=u.N,u.A,u.inv
    d=lambda j:'D'+str(j)
    for n,z in valids.items():u.inp(n,z)
    for j,z in outs.items():u.inp(d(j),z,True)
    u.inp('protect',-24,True)
    u.pre.update(outputs)
    u.pre['stall']=STALL
    def match(src,val,t):
        return [x if val>>k&1 else V(x,t) for k,x in enumerate(src)]
    def OR(n,terms,t):
        return N(n,*[N(n+str(j),*v,t=t) for j,v in enumerate(terms)],t=t)
    # Decode to one-hot source and destination bits before latching them in ID/EX.
    A('dld',V(d(6),316),V(d(5),316),V(d(4),316),t=316)
    A('dsw',V(d(6)),d(5),V(d(4)),t=288)
    A('dim',d(4),V(d(5)),t=344)
    N('usesB',V(d(5)),V(d(6)),t=348)
    N('writes',d(5),V(d(4)),t=308)
    for j in range(1,4):
        k=str(j);t=240+16*j
        A('dd'+k,'writes',*match([d(7),d(8)],j,304),t=t)
        u.copy('ed'+k,'dd'+k,t)
        u.copy('md'+k,'ed'+k,t)
        u.copy('wd'+k,'md'+k,t)
        A('w'+k,'wd'+k,'vw',t=184)
        A('fw'+k,'md'+k,'vm',V('mld',224),t=248)
        for name,bits in [('A',[d(15),d(16)]),('B',[d(20),d(21)])]:
            n=name+k
            A('d'+n,*match(bits,j,300),*(['usesB'] if name=='B' else []),t=t)
            u.copy('e'+n,'d'+n,t)
            A('id'+n,'d'+n,V('w'+k,244),t=248)
    u.copy('eld','dld',t=300)
    for name in ['A','B']:
        q=name.lower()
        def eq(n,x,y,t):
            OR(n,[(x+str(j),y+str(j)) for j in range(1,4)],t)
        eq('id'+name+'W','d'+name,'w',248)
        eq(q+'load','d'+name,'ed',320)
        eq(q+'near','e'+name,'fw',292)
        eq(q+'far','e'+name,'w',292)
        A(q+'M',q+'near','ve',t=288)
        A(q+'W',q+'far',V(q+'near',264),'ve',t=264)
        A(q+'Q',V(q+'near'),V(q+'far',264),t=264)
    A('stall','ve','vd','eld',N('dep',V('aload',320),V('bload',320),t=320),t=320)
    u.out('stall',True)
    # Only I instructions see the immediate. Branch, register ALU and store see forwarded rs2.
    u.copy('eim','dim',464)
    A('useI','eim','ve',t=560)
    A('useB',V('eim',520),'ve',t=560)
    for j in range(12):
        u.copy('imm'+str(j),d(j+20),t=640+8*j)
        N('i'+str(j),V('imm'+str(j),640+8*j))
    for n,v in [('add',0),('or',6),('and',7),('xor',4)]:
        u.ff('ex'+n,N('fun'+n,d(4),*match([d(k) for k in [12,13,14]],v,508),t=520),t=536)
        A('op'+n,'ex'+n,'ve',t=552)
    u.copy('esw','dsw',420)
    A('opsw','esw','ve',t=552)
    u.copy('mld','eld',128)
    u.copy('msw','esw',140)
    A('useM',V('mld'),'vm',t=140)
    # Aligned x0-relative word addresses. Stage the low four bits of the word index.
    for mode,bits in [('read',[22,23,24,25]),('store',[9,10,11,25])]:
        for j,idx in enumerate(bits):
            k=mode+str(j)
            u.copy('E'+k,d(idx),t=64)
            u.copy('M'+k,'E'+k,t=32)
    for j in range(9):
        A('rd'+str(j),'vm','mld',*match(keys('Mread',4),j,72),t=84)
        A('wr'+str(j),'vm','msw',*match(keys('Mstore',4),9 if j==8 else j,-64),*([V('protect',-64)] if 4<=j<=7 else []),t=-80)
    for n,z in outputs.items():
        assert u.rows[n]==z,(n,z)
        u.out(n)
    return u.finish()
def core3(f,count=32):
    a=[slice32(f,i) for i in range(count)]
    cla.link(f,a)
    p=fetch(f)
    d,outs=interstage(f,a[0].bus)
    u=execute(f,a[0].bus,outs)
    for n,z in a[0].bus.items():
        top=max(g.y for g in a if n in g.bus)
        f.rise(-6,12,z,top-12)
    for n,z in valids.items():f.rise(-6,PC,z,48)
    # Reduction of A XOR B to one mismatch signal and interlock feedback.
    spiral(f,R+4,a[-1].y,DIFF,PC,'magenta_concrete')
    for g in a:
        for j in [1,2,3]:f.wire(R+j,g.y,DIFF,rep('e') if j==2 else dust)
    for j in [1,2,3]:f.wire(R+j,PC,DIFF,rep('w') if j==2 else dust)
    spiral(f,R+4,12,STALL,PC,'orange_concrete')
    for y in [12,4,PC]:
        for j in [1,2,3]:f.wire(R+j,y,STALL,rep('e' if y==12 else 'w') if j==2 else dust)
    r=rom(f,demo)
    locks,out=make(f,r)
    two_clocks(f)
    return dict(a=a,p=p,u=u,d=d,r=r,locks=locks,out=out)
if __name__=='__main__':
    f=Fab()
    h=core3(f,4)
    for k in ['p','u','d','r']:
        g=h[k];print(k,len(g.rows),min(g.rows.values()),max(g.rows.values()),max(g.cols),len(getattr(g,'ffmap',{})))
    f.info()

