"""Physical two-phase pipeline. Every ff uses two locked repeaters."""
from studio import *
import cla
MA,SL=360,368
class Pipe(Grid):
    def __init__(self,f,y,mat='light_blue_concrete',right=194):
        super().__init__(f,y,right=right,material=mat)
        self.ffmap={};self.bus={};self.forbid=set(range(352,380,4))
        self.pre={}
    def pos(self,t,pair=False):
        ban=self.forbid|set(self.rows.values())|set(self.pre.values())
        for i in range(800):
            a=t+4*((i+1)//2)*(1 if i%2 else -1)
            if self.y==-36 and a<64:continue
            if a in ban or pair and a+4 in ban:continue
            return a
        raise ValueError(t)
    def N(self,n,*args,t=200,x=None):
        return self.nand(n,*args,z=self.pre.pop(n) if n in self.pre else self.pos(t),x=x)
    def inv(self,n,t=200):
        if '~'+n not in self.rows:self.N('~'+n,n,t=t)
        return '~'+n
    def A(self,n,*args,t=200):
        return self.N(n,self.N('!'+n,*args,t=t),t=t)
    def X(self,n,a,b,t=200):
        c=self.N(n+'c',a,b,t=t)
        return self.N(n,self.N(n+'a',a,c,t=t),self.N(n+'b',b,c,t=t),t=t)
    def ff(self,n,*args,t=200,c='blue_concrete'):
        # D = NAND(args); direct wire from source across two independently clocked gates.
        z=self.pos(t,True);y=self.y;f=self.f
        self.nand('d:'+n,*args,z=z);self.loads['d:'+n].append(8)
        self.row(n,z+4);self.src[n]=4;self.colors[n]=c
        for x in range(8):
            s=rep('w') if x in (1,5) else dust
            f.wire(x,y,z,s,'gold_block' if x in (1,5) else c)
        for i in (1,2,3,4):f.wire(0,y,z+i,dust,c)
        for x in (1,2,3):f.wire(x,y,z+4,rep('e') if x==3 else dust,c)
        for x in (1,5):
            f.wire(x,y,z-1,rep('s'),'orange_concrete')
            f.put(x,y,z-2,'smooth_quartz')
            f.put(x,y-1,z-2,torch)
            f.put(x,y-2,z-2,'smooth_quartz')
            f.wire(x-1,y-2,z-2,rep('e'),'orange_concrete')
        self.ffmap[n]=(5,y,z),(1,y,z)
        self.pins[n]=(1,y,z)
        return n
    def copy(self,n,src,t=200,**kw):return self.ff(n,self.inv(src,t),t=t,**kw)
    def muxff(self,n,src,en,t=200,**kw):
        return self.ff(n,self.N(n+'Put',src,en,t=t),self.N(n+'Keep',n,self.inv(en,t),t=t),t=t,**kw)
    def buses(self):
        f=self.f;y=self.y-2
        taps={p[0][2]-2 for p in self.ffmap.values()}
        for x,z in [(3,MA),(-1,SL)]:
            mat='orange_concrete' if x==3 else 'yellow_concrete'
            for d in [-1,1]:
                a=d*z;b=max([a]+[v*d for v in taps])
                rs={a+1}|boosts(a+1,b+1,{v*d for v in taps},13)
                for v in range(a,b+1):
                    f.wire(x,y,d*v,rep('s' if d==1 else 'n') if v in rs else dust,mat)
        line(f,[(-16,y+2,MA),(0,y+2,MA),(2,y,MA),(3,y,MA)],'orange_concrete',12,[1])
        line(f,[(-22,y,SL),(-1,y,SL)],'yellow_concrete',12,[1])
    def plan(self):
        if self.y>=20:return super().plan()
        def entry(x):
            ns,args,_,_=x
            rows=[self.rows[n]+2 for n in args]+[self.rows[n]+3 for n in ns]
            port=any(n in self.src and self.src[n]==192 or 192 in self.loads[n] for n in (*args,*ns))
            return min(rows),max(rows),port
        for gate in sorted(self.gates,key=lambda z:(not entry(z)[2],entry(z)[0])):
            ns,args,_,_=gate
            a,b,port=entry(gate)
            cand=range(8,192,4) if port else [*range(8,192,4),*range(208,552,4)]
            if self.y==4 and a<90:cand=range(8,192,4)
            x=next((v for v in cand if not any(lo<=b+1 and hi>=a-1 for lo,hi in self.cols[v])),None)
            assert x,(self.y,gate,a,b,len(self.cols))
            self.cols[x].append((a,b))
            for n in ns:self.src[n]=x+2;self.stations[n]=x
            for n in args:self.loads[n].append(x)
    def finish(self):
        import layout;layout.arrange(self)
        self.buses()
        self.draw()
        assert not self.pre,self.pre
        return self
def two_clocks(f):
    f.rise(-18,-36,MA,304,-1,'orange_stained_glass')
    f.rise(-24,-38,SL,304,-1,'yellow_stained_glass')
    for x,y,z in [(-18,-36,MA),(-24,-38,SL)]:
        f.wire(x+1,y,z)
        for t in range(y+16,269,16):f.b[x+2,t-1,z]='orange_stained_glass'
def slice32(f,i):
    g=Pipe(f,20+i*8);N=g.N;A=g.A
    g.forbid.update(range(396,548,4));g.forbid.update([384,400,0,4,8,12,16,20,24,28,32,36,40,44,48,52,56,60])
    g.forbid.update(range(-212,4,24));g.forbid.update(range(64,136,8));g.forbid.update(range(144,216,24));g.forbid.update(range(224,284,4))
    def C(n,z):
        g.bus[n]=z;g.inp(n,z)
    if i<8:
        g.inp('key',32+4*i,True)
        g.nand('video','m8',z=i*4)
        g.out('video',True)
    # MEM and WB. A simultaneous ID read of the WB destination uses the new value.
    for j in range(9):
        t=-212+24*j
        if j<8 or i<8:
            C('wr'+str(j),t)
            g.muxff('m'+str(j),'M','wr'+str(j),t+12,c='green_concrete' if j<4 else 'purple_concrete')
    for j in range(9):
        if j<8 or i<8:C('rd'+str(j),64+j*8)
    # Allocate ports before placing unrelated terms
    for j in range(1,4):
        C('w'+str(j),144+24*(j-1))
        g.muxff('x'+str(j),'W','w'+str(j),152+24*(j-1),c='cyan_concrete')
    for j in range(12):C('i'+str(j),640+4*j)
    for k,n in enumerate(['opadd','opand','opor','opxor','opsw','useI','useB']):C(n,548+k*4)
    C('useM',224)
    for j in range(1,4):
        for k in 'AB':C('id'+k+str(j),228+8*(j-1)+4*(k=='B'))
    for j,n in enumerate(('idAW','idBW','aQ','aM','aW','bQ','bM','bW')):C(n,252+4*j)
    for j in range(9):
        if j<8 or i<8:N('ng'+str(j),'m'+str(j) if j<8 else 'key','rd'+str(j),t=68+8*j)
    g.ff('W',N('ngM','M','useM',t=292),*keys('ng',9 if i<8 else 8),t=300,c='pink_concrete')
    for k,s in [('A','a'),('B','b')]:
        ts=[N('sel'+k+str(j),'id'+k+str(j),'x'+str(j),t=220) for j in range(1,4)]
        ts.append(N('sel'+k+'W','id'+k+'W','W',t=224))
        g.ff('Q'+k,*ts,t=292,c='light_blue_concrete')
        for h,src in [('Q','Q'+k),('M','M'),('W','W')]:
            N('mux'+s+h,src,s+h,t=332)
    g.nand('A','muxaQ','muxaM','muxaW',z=396,x=52)
    g.nand('B','muxbQ','muxbM','muxbW',z=384)
    N('ii','useI','i'+str(min(11,i)),t=388)
    N('bb','useB','B',t=392)
    g.nand('T','ii','bb',z=400,x=56)
    g.nand('gen','A','T',z=408,x=44)
    g.nand('a1','A','gen',z=412)
    g.nand('b1','T','gen',z=416)
    g.nand('prop','a1','b1',z=432,x=52)
    g.out('prop',True)
    cla.adder(g,i)
    g.nand('and','gen',z=420)
    g.nand('na','A',z=424)
    g.nand('nt','T',z=428)
    g.nand('or','na','nt',z=436)
    terms=[N('al'+op,'op'+op,arg,t=580) for op,arg in [('add','sum'),('or','or'),('xor','prop'),('and','and'),('sw','B')]]
    g.ff('M',*terms,t=612,c='red_concrete')
    return g.finish()
if __name__=='__main__':
    f=Fab()
    for i in [0,1,3,9,31]:
        g=slice32(f,i);print(i,len(g.rows),max(g.cols),min(g.rows.values()),max(g.rows.values()),g.ffmap)
    f.info()




