from pipeline import *
# ID latch, control issue and branch engine each have their own physical plane.
valids={n:380+4*j for j,n in enumerate(['vd','ve','vm','vw'])}
STALL=336
CLEAR=48
DIFF=432
def fetch(f):
    g=Pipe(f,PC,'pink_concrete')
    N,A,X,V=g.N,g.A,g.X,g.inv
    for i in (6,9,10,11,12,25,31):g.inp(b(i),rawrow[i],True)
    g.inp('different',DIFF,True)
    g.inp('stall',STALL,True)
    g.inp('clear',CLEAR,True)
    g.pre.update(valids)
    g.pre.update({'pc'+str(i):wordrow(i) for i in range(16)})
    # Both possible next addresses are derived in IF. Carry the alternate through D and E.
    A('predict',b(6),b(31),t=172)
    free=V('stall',304);run=V('clear',256)
    # Branch type, BNE sense and prediction are carried beside the instruction.
    for j,(n,src) in enumerate([('branch',b(6)),('ne',b(12)),('guess','predict')]):
        g.muxff('d'+n,src,free,408+j*32)
        g.copy('e'+n,'d'+n,424+j*32)
    cond=X('unequal','different','ene',420)
    A('take','evalid','ebranch',V(cond,420),t=424)
    A('flush','evalid','ebranch',X('wrong','take','eguess',436),t=448)
    nf=V('flush',416)
    A('redirect','flush',run,t=308)
    A('normal',free,nf,run,t=312)
    A('freeze','stall',nf,run,t=316)
    # Clear suppresses even the in-flight stores and WB writes before the next clock.
    for n in 'demw':A('v'+n,n+'valid',run,t=392)
    g.ff('dvalid',N('liveD',nf,run,t=384),t=388)
    g.ff('evalid',N('liveE','vd',free,nf,t=404),t=404)
    g.copy('mvalid','ve',412)
    g.copy('wvalid','vm',420)
    for n in valids:g.out(n)
    for j in range(4):
        k=str(j);q='p'+k;V(q,148)
        if j==0:
            inc=V(q,148);cy=q
        else:
            inc=X('inc'+k,q,cy,120+40*j)
            if j<3:cy=A('ci'+k,q,cy,t=120+40*j)
        off=b([9,10,11,25][j]);t=152+40*j
        part=X('part'+k,q,off,t)
        if not j:target=part;carry=V(part+'c',t)
        else:
            target=X('target'+k,part,carry,t)
            if j<3:carry=N('cy'+k,part+'c',target+'c',t=t)
        norm=N('norm'+k,N('seq'+k,inc,V('predict',172),t=t),N('pred'+k,target,'predict',t=t),t=t)
        alt=N('alt'+k,N('mis1'+k,inc,'predict',t=t),N('mis0'+k,target,'~predict',t=t),t=t)
        g.muxff('back'+k,alt,free,t+12)
        g.copy('fix'+k,'back'+k,t+28)
        g.ff(q,N('freeze'+k,q,'freeze',t=t),N('go'+k,norm,'normal',t=t),N('recover'+k,'fix'+k,'redirect',t=t),t=t)
    for i in range(16):
        n=N('pc'+str(i),*[('p' if (i>>j)&1 else '~p')+str(j) for j in range(4)])
        g.out(n)
    # Row tags for the pipeline scope; these are observational, separate from control.
    for j in range(4):
        k=str(j);t=596+68*j
        g.muxff('d'+k,'p'+k,free,t)
        for i,(a,bn) in enumerate(zip('emw','dem')):
            g.copy(a+k,bn+k,t+16*(i+1))
    return g.finish()
rawindices=[4,5,6,7,8,9,10,11,12,13,14,15,16,*range(20,32)]
def interstage(f,ctrl):
    # ports chosen close to the relevant control terms
    g=Pipe(f,4,'lime_concrete')
    g.inp('stall',STALL,True)
    outs={}
    for j in rawindices:g.inp(b(j),rawrow[j],True)
    free=g.inv('stall',340)
    ban=set(ctrl.values())|set(rawrow.values())|set(valids.values())|set(g.rows.values())|{STALL,DIFF,-24,*range(352,380,4)}
    # Each IF/ID bit has a recirculation mux, allowing F/D to hold while EX drains.
    for j in [15,16,20,21,4,5,6,7,8,9,10,11,12,13,14,*range(22,32)]:
        z=min(set(range(64,660,4))-ban,key=lambda x:abs(x-(292 if j<22 else 532)))
        ban.add(z);outs[j]=z
    g.pre.update({'port'+str(j):z for j,z in outs.items()})
    for j,z in outs.items():
        s='D'+str(j)
        g.muxff(s,b(j),free,(z+rawrow[j])//8*4)
        g.N('port'+str(j),g.inv(s,z))
        g.out('port'+str(j),True)
        f.rise(R,4,z,8,-1)
    return g.finish(),outs
if __name__=='__main__':
    f=Fab()
    g=fetch(f);print('pc',len(g.rows),max(g.cols),min(g.rows.values()),max(g.rows.values()),{k:z for k,z in g.rows.items() if k in keys('p',4)})
    d,ports=interstage(f,slice32(f,0).bus);print('D',len(d.rows),max(d.cols),ports)



