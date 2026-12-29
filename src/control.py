from machine import *
# Supported formats use opcode[6:4], f3 and the low two register index bits.
# Exact standard 32-bit encodings are kept in full on the switch matrix.
wordrow=lambda j:72+4*j
rawrow={20+j:260+4*j for j in range(12)}
rawrow.update({4:136,5:144,6:152,7:160,8:168,9:176,10:180,11:184,12:188,13:208,14:216,15:224,16:232})
rawrow.update(dict(zip([0,1,2,3,17,18,19],[4,8,12,16,20,24,28])))
b=lambda j:('i'+str(j-20)) if j>=20 else 'b'+str(j)
def spiral(f,x,top,z,bottom,material='yellow_concrete'):
    # Pairs of 2x2 spiral staircases separated by repeaters. Port on the left.
    assert (top-bottom)%8==0
    for k,y in enumerate(range(top,bottom-1,-8)):
        f.wire(x,y,z,dust,material);f.wire(x,y,z+1,dust,material)
        f.wire(x+1,y,z+1,rep('w' if k%2 else 'e'),material)
        f.wire(x+2,y,z+1,dust,material)
        if y==bottom:break
        d=1 if k%2==0 else -1
        a=x+1+d
        for j in range(1,8):
            f.wire(a+d*int(j%4 in (2,3)),y-j,z+1+int(j%4 in (1,2)),dust,material)
def fall(f,z,top,bottom):
    spiral(f,R+4,top,z,bottom)
    for y,d in [(top,'e'),(bottom,'w')]:
        for j in [1,2,3]:f.wire(R+j,y,z,rep(d) if j==2 else dust)
def rom(f,words):
    g=Grid(f,ROM,right=R,material='orange_concrete')
    rows=[]
    for i in range(16):
        s=g.inp('pc'+str(i),wordrow(i));rows.append(s)
        f.rise(-6,PC,wordrow(i),ROM-PC)
    levers={}
    for i in range(32):
        x=8+4*i;z=rawrow[i]
        n=g.nand(b(i),*rows,z=z,x=x)
        g.out(n,True)
        f.rise(R,ROM,z,DEC-ROM,d=-1)
        if i in (6,9,10,11,12,25,31):fall(f,z,ROM,PC)
        for j in range(16):
            v='false' if (words[j]>>i)&1 else 'true'
            levers[j,i]=f.put(x+1,ROM,wordrow(j)+2,'lever[face=wall,facing=east,powered='+v+']')
            f.init.add((x,ROM,wordrow(j)+2))
    g.levers=levers
    return g.draw()
# Secondary row allocator lets any NAND term choose any free output row.
def alloc(used,lo=0,hi=440):
    free=set(range(lo,hi,4))-set(used)
    def pos(target):
        k=min(free,key=lambda a:(abs(a-target),a))
        free.remove(k);return k
    return pos
C_B=64
C_A=428
def decoder(f,ctrl):
    g=Grid(f,DEC,right=R,material='lime_concrete')
    pos=alloc([*rawrow.values(),*ctrl.values(),C_A,C_B],-48,448)
    def N(n,*args,t=200):
        return g.nand(n,*args,z=ctrl[n] if n in ctrl else pos(t))
    def A(n,*args,t=200):
        return N(n,N('~'+n,*args,t=ctrl.get(n,t)),t=t)
    for i,z in rawrow.items():g.inp(b(i),z,True)
    g.inp('COMMIT',C_B,True)
    g.inp('CAP',C_A,True)
    def nb(j):
        if 'n'+str(j) not in g.rows:N('n'+str(j),b(j),t=rawrow[j])
        return 'n'+str(j)
    def match(j,v):return b(j) if v else nb(j)
    def addr(j,inds):return [match(i,(j>>k)&1) for k,i in enumerate(inds)]
    for j in range(9):
        N('m'+str(j),'COMMIT',nb(6),nb(4),b(5),*addr(9 if j==8 else j,[9,10,11,25]))
        A('rd'+str(j),*addr(j,[22,23,24,25]))
    N('we',nb(4),b(5))
    for j in range(1,4):
        N('x'+str(j),'COMMIT','we',nb(6),*addr(j,[7,8]))
        A('A'+str(j),*addr(j,[15,16]))
        A('B'+str(j),*addr(j,[20,21]))
    N('useI',b(5));N('useB','useI')
    for op,v in [('sum',0),('and',7),('or',6),('prop',4)]:
        A('op'+op,b(4),*addr(v,[12,13,14]))
    A('opload',nb(4),nb(5),nb(6))
    N('W','CAP')
    for n in ctrl:
        assert g.rows[n]==ctrl[n]
        g.out(n)
    return g.draw()
def programcounter(f):
    g=Grid(f,PC,right=R,material='pink_concrete')
    for i in [6,9,10,11,12,25]:g.inp(b(i),rawrow[i],True)
    g.inp('different',340,True)
    for i in range(16):
        n=g.nand('pc'+str(i),*[('p' if (i>>j)&1 else 'np')+str(j) for j in range(4)],z=wordrow(i))
        g.out(n)
    g.inp('runpc',48)
    # PC and shadow PC are level-sensitive latches with non-overlap clocks.
    for j in range(4):
        t=str(j);z=200+24*j+(4 if j==3 else 0)
        g.nand('nd'+t,'next'+t,'runpc',z=z)
        g.row('tmp'+t,z+8);g.bank(['tmp'+t],'nd'+t)
        g.nand('nt'+t,'tmp'+t,z=z+12)
        g.row('p'+t,z+20);g.bank(['p'+t],'nt'+t)
    pos=alloc(g.rows.values(),-4,448)
    def N(n,*args,t=160):return g.nand(n,*args,z=pos(t))
    def A(n,*args,t=160):return N(n,N('n_'+n,*args,t=t),t=t)
    def xor(n,a,c,t):
        nc=N(n+'nc',a,c,t=t)
        return N(n,N(n+'a',a,nc,t=t),N(n+'c',c,nc,t=t),t=t)
    xn=xor('cond','different',b(12),330)
    A('take',b(6),N('eq',xn,t=320),t=320)
    N('inc','take',t=320)
    carry=None
    for j in range(4):
        t=str(j);z=160+j*68
        p='p'+t;N('np'+t,p,t=100)
        if j==0:step=N('step0','take',N('br0',b(9),t=z),t=z)
        else:step=A('step'+t,'take',b([9,10,11,25][j]),t=z)
        ab=xor('ab'+t,p,step,z)
        if j==0:
            N('next0',N('n0',ab,t=z),t=z);carry=N('cy0','ab0nc',t=z)
        else:
            xor('next'+t,ab,carry,z)
            if j<3:carry=N('cy'+t,'ab'+t+'nc','next'+t+'nc',t=z)
    return g.draw()
def compare(f,lanes):
    z=340
    spiral(f,R+4,lanes[-1].y,z,PC,'magenta_concrete')
    for g in lanes:
        for j in [1,2,3]:f.wire(R+j,g.y,z,rep('e') if j==2 else dust)
    for j in [1,2,3]:f.wire(R+j,PC,z,rep('w') if j==2 else dust)
def core(words,num=32):
    f=Fab()
    lanes=alubank(f,num)
    d=decoder(f,lanes[0].ctrl);r=rom(f,words);p=programcounter(f)
    compare(f,lanes)
    return f,lanes,d,r,p
if __name__=='__main__':
    f,a,d,r,p=core([0]*16,8);f.info()
    for g in (p,d,r):print(g.rows,max(g.cols))





