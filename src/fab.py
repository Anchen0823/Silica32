"""Redstone standard cells. x = local nets, z = wired NAND columns, y = bit lanes."""
from collections import defaultdict,Counter
from pathlib import Path
import re,sys,math
from runtime import mc
dust='redstone_wire'
torch='redstone_torch[lit=false]'
def rep(d,t=1):return 'repeater[facing='+dict(e='west',w='east',s='north',n='south')[d]+',delay='+str(t)+']'
def xyz(p):return ' '.join(map(str,p))
def blockval(b):
    return int(any(i in b for i in ('lit=true','powered=true')) or (b.startswith(dust) and 'power=0,' not in b))
def batch(cmds,name='work'):
    tmp=Path('qa');tmp.mkdir(exist_ok=True)
    out=mc.run(cmds,timeout=3000)
    (tmp/(name+'.log')).write_text(out,encoding='utf8')
    if not out.strip().endswith('errors=0'):
        print('\n'.join([l for l in out.splitlines() if 'ERROR' in l][:8]));raise RuntimeError(out[-300:])
    return out
def parse(out):
    ans=defaultdict(dict)
    for l in out.splitlines():
        if l.startswith('BLOCK '):
            _,t,x,y,z,b=l.split()
            ans[int(t)][int(x),int(y),int(z)]=b
    return ans
def read(p):return '@read '+xyz(p)
def use(p):return '@use '+xyz(p)
def ext(b):
    a=list(zip(*b));return tuple(map(min,a)),tuple(map(max,a))
class Fab:
    def __init__(self):
        self.b={};self.extra=[];self.points={};self.init=set()
    def put(self,x,y,z,s):
        p=x,y,z
        if p in self.b and self.b[p]!=s:raise AssertionError((p,self.b[p],s))
        self.b[p]=s
        return p
    def wire(self,x,y,z,s=dust,m='smooth_stone'):
        if (x,y-1,z) not in self.b:self.put(x,y-1,z,m)
        elif 'glass' in m and self.b[x,y-1,z]=='smooth_stone':self.b[x,y-1,z]=m
        return self.put(x,y,z,s)
    def rise(self,x,y,z,height,d=1,mat='light_blue_stained_glass'):
        # Taps at x, x+d repeater. Boost every 8m by alternating sides.
        assert height%8==0
        self.wire(x,y,z)
        a=x
        for i in range(0,height,8):
            for j in range(1,9):self.wire(a,y+i+j,z-j%2,dust,mat)
            b=x-2*d if a==x else x
            self.wire(x-d,y+i+8,z,rep('e' if b>a else 'w'),'polished_andesite')
            self.wire(b,y+i+8,z,dust,'polished_andesite')
            a=b
    def commands(self,update=True):
        c=['@quiet '+xyz(p)+' '+v for p,v in self.b.items()]
        c+=['@refresh '+xyz(p) for p,b in self.b.items() if b==dust]
        c+=['@update '+xyz(p) for p,b in self.b.items() if b==torch or p in self.init or b.startswith(('redstone_block','lever','redstone_wall_torch'))]
        c+=['@update '+xyz((x,y-1,z)) for (x,y,z),b in self.b.items() if b==torch]
        c+=self.extra
        return c
    def info(self):
        print(ext(self.b),len(self.b),Counter(v.split('[')[0] for v in self.b.values()).most_common(12))
    def build(self,wait=300,clear=False,name='build',chunks=True):
        self.info()
        (x,y,z),(X,Y,Z)=ext(self.b)
        c=['tick rate 500']
        if chunks:
            for j in range(z-2,Z+3,96):
                for i in range(x-2,X+3,256):
                    c+=['@load %d %d %d %d'%(i,j,min(i+255,X+2),min(j+95,Z+2))]
            c+=['@wait 70']
        if clear:
            area=ext(self.b) if clear==True else clear
            c+=wipe(*area)
        c+=self.commands()+['@wait '+str(wait)]
        print('Commands',len(c),flush=True)
        print(batch(c,name)[-170:])
def wipe(p,q):
    (x,y,z),(X,Y,Z)=p,q
    lines=['gamerule block_drops false']
    for i in range(x,X+1,30):
        for j in range(y,Y+1,36):
            for k in range(z,Z+1,30):
                lines+=['@quiet %d %d %d stone'%(i,j,k),'fill %d %d %d %d %d %d air'%(i,j,k,min(i+29,X),min(j+35,Y),min(k+29,Z))]
    return lines+['@wait 20']
def boosts(start,end,forced=(),span=13):
    # first and last are dust, mandatory junctions can't be repeaters
    f=set(forced)
    q=set();x=start
    while end-x>=span:
        y=x+span-1
        while y in f:y-=1
        if y<=x:raise AssertionError((start,end,f,q))
        q.add(y);x=y+1
    return q
class Grid:
    def __init__(self,f,y,left=-6,right=94,material='light_blue_concrete'):
        self.f=f;self.y=y;self.left=left;self.right=right
        self.rows={};self.gates=[];self.src={};self.loads=defaultdict(list);self.cols=defaultdict(list)
        self.pins={};self.material=material;self.colors={};self.stations={}
    def row(self,n,z=None):
        if z==None:z=max(self.rows.values(),default=-4)+4
        assert n not in self.rows and z not in self.rows.values(),(n,z)
        self.rows[n]=z
        return n
    def inp(self,n,z=None,right=False,x=None):
        self.row(n,z)
        x=x if x!=None else self.right if right else self.left
        d=-1 if right else 1
        self.f.wire(x,self.y,self.rows[n])
        self.f.wire(x+d,self.y,self.rows[n],rep('w' if right else 'e'),self.material)
        self.src[n]=x+2*d
        return n
    def out(self,n,right=False,x=None):
        x=x if x!=None else self.right if right else self.left
        d=-1 if right else 1
        self.loads[n].append(x+2*d)
        z=self.rows[n]
        self.f.wire(x+d,self.y,z,rep('e' if right else 'w'),self.material)
        self.f.wire(x,self.y,z)
        return x,self.y,z
    def nand(self,n,*args,z=None,x=None):
        self.row(n,z)
        self.gates.append(([n],args,x,False))
        return n
    def bank(self,ns,neg,x=0):
        self.gates.append((ns,[neg],x,True))
    def lock(self,n,x=0,l=None):
        z=self.rows[n];y=self.y;f=self.f
        l=self.left if l==None else l
        f.wire(l,y,z)
        f.wire(l+1,y,z,rep('e'),'orange_concrete')
        for j in range(3):f.wire(l+2,y,z-j,dust,'orange_concrete')
        for i in range(l+3,x+4):f.wire(i,y,z-2,dust,'orange_concrete')
        f.wire(x+3,y,z-1,rep('s'),'orange_concrete')
    def plan(self):
        def interval(g):
            ns,args,x,lock=g
            pts=[self.rows[n]+3 for n in ns]+[self.rows[n]+2 for n in args]
            return min(pts),max(pts)
        def order(g):
            a,b=interval(g)
            return g[2]==None,a,-b
        for g in sorted(self.gates,key=order):
            ns,args,x,lock=g
            a,b=interval(g)
            if x==None:x=8
            while any(lo<=b+1 and hi>=a-1 for lo,hi in self.cols[x]):x+=4
            if g[2]!=None:assert g[2]==x,g
            self.cols[x].append((a,b))
            for n in ns:
                self.src[n]=x+(4 if lock else 2)
                self.stations[n]=x
            for n in args:self.loads[n].append(x)
        assert max(self.cols,default=0)<self.right-4,(self.y,max(self.cols),self.right)
    def draw(self):
        self.plan()
        f=self.f;y=self.y
        for ns,args,_,lock in self.gates:
            x=self.stations[ns[0]]
            taps={self.rows[n]+2 for n in args}
            ports={self.rows[n]+3 for n in ns}
            a=min(taps|ports);b=max(taps|ports)
            for n in args:
                z=self.rows[n]
                f.wire(x,y,z+1,rep('s'),self.colors.get(n,self.material))
                f.put(x,y,z+2,'smooth_quartz')
                f.put(x,y+1,z+2,torch)
                f.put(x,y+2,z+2,'calcite')
            for n in ns:
                z=self.rows[n]
                f.wire(x+1,y+3,z+3,dust,'polished_diorite')
                for k in range(4):f.wire(x+2,y+k,z+k,dust,'polished_diorite')
                if lock:
                    self.pins[n]=f.wire(x+3,y,z,rep('e'),'gold_block')
                    self.lock(n,x)
            # Usually the ports are all on one side of the taps. Multiple outputs only for shared D.
            assert len(ns)==1 or max(taps)<min(ports) or min(taps)>max(ports)
            mids=set()
            for d in [-1,1]:
                origin=min(d*v for v in taps)
                goal=max(d*v for v in ports)
                if goal<=origin: continue
                pts=boosts(origin,goal+1,[v*d for v in taps|ports],9)
                mids.update((v*d,d) for v in pts)
            for j in range(a,b+1):
                s=rep('s') if (j,1) in mids else rep('n') if (j,-1) in mids else dust
                f.wire(x,y+3,j,s,'deepslate_tiles')
        for n,z in self.rows.items():
            if n not in self.src:
                assert not self.loads[n],n
                continue
            x=self.src[n];tips=self.loads[n]
            a,b=min([x]+tips),max([x]+tips)
            self.pins.setdefault(n,(x,y,z))
            if n in self.stations and n not in self.pins: raise AssertionError()
            if x%4==2:
                r={x+1}|boosts(x+2,b,tips);l={-x+1}|boosts(-x+2,-a,[-t for t in tips])
            else:
                r=boosts(x,b,tips);l=boosts(-x,-a,[-t for t in tips])
            for i in range(a,b+1):
                f.wire(i,y,z,rep('e') if i in r else rep('w') if -i in l else dust,self.colors.get(n,self.material))
        return self




