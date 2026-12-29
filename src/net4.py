"""Silica V5. Symbolic netlist is also the input to the physical compiler.
A cycle advances four pairs of ROB positions if the head pair can retire.
Names u0..u7 are age tags, oldest first. Distributed, one-hot rename maps
are recomputed for each queue prefix. No physical register is overwritten
until every older reader has finished. Q is a result buffer, not a register file.
"""
from collections import defaultdict,Counter
from datapath4 import BUS
import sys
def U(j,n):return f'u{j}.{n}'
def I(j,n):return f'i{j}.{n}'
def port(j,k):return f'f{j}.{k}'
ops=['add','and','or','xor']
def board():
    c=Logic()
    def layer(lev):
        nonlocal l
        l=c.layer(lev)
        return l
    l=None
    def inv(n):return l.inv(n)
    def And(*args):return l.And(*args)
    def Or(*args):return l.Or(*args)
    def X(a,b):return l.X(a,b)
    def Mux(s,x,y):return l.Mux(s,x,y)
    def D(*args):return l.dot(*args)
    def name(n,x):return l.name(n,x)
    def FF(n,x):return l.FF(n,x)
    def EQ(bits,d):return And(*[n if d>>k&1 else inv(n) for k,n in enumerate(bits)])
    def add(a,b):
        cy=None;res=[]
        for v,w in zip(a,b):
            x=X(v,w)
            res.append(X(x,cy) if cy else x)
            cy=D((v,w),(cy,x)) if cy else And(v,w)
        return res
    def inc(bits):
        return [X(n,And(*bits[:k])) if k else inv(n) for k,n in enumerate(bits)]
    def bits(n,m=4):return [n+str(j) for j in range(m)]
    layer(0)
    pc=bits('pc')
    pc1=[name('pc1.'+str(k),n) for k,n in enumerate(inc(pc))]
    pc2=[pc[0]]+inc(pc[1:])
    for p in range(2):
        for j in range(16):
            n=f'sel{p}.{j}'
            name(n,l.buffer(inv(EQ(pc,(j-p)%16))))
            c.port(n,0,'L',72+p*64+4*j)
    for j,n in enumerate(pc):
        FF(n,And(inv('clear'),D(('flush','fix'+str(j)),('go','target'+str(j)),('seq',Mux('shortpair',pc1[j],pc2[j])),('hold',n))))
        c.port(name('pcled'+str(j),l.buffer(n)),0,'R',24+j*4)
    for k in range(2):
        for j in [4,5,6,7,8,9,10,11,12,13,14,15,16,*range(20,32)]:
            c.input(port(k,j),5,'L',240+128*k+4*j)
    c.input('clear',2,'R',-140);c.input('protect',2,'R',-144)
    c.input('different',4,'R',432)
    # Predictor update: 4 independent two-bit saturating counters, reset to 00.
    layer(1)
    for j in range(4):
        a='hi'+str(j);b='lo'+str(j)
        wr=And('resolve',EQ(bits('train',2),j));t='taken'
        FF(a,And(inv('clear'),Mux(wr,D((a,b),(a,t),(b,t)),a)))
        FF(b,And(inv('clear'),Mux(wr,D((a,t),(inv(b),t),(a,inv(b))),b)))
    # next state low bit: 00 -> T, 01 -> 0, 10 -> 1, 11 -> T.
    for p,addr in enumerate((pc,pc1)):
        guess=D(*[(EQ(addr[:2],j),'hi'+str(j)) for j in range(4)])
        name(I(p,'pred'),And(I(p,'br'),guess))
    layer(2)
    # MMIO transactions cannot be merged. Two adjacent SW 40 are split
    # into separate pairs before allocation, regardless of branch alignment.
    name('shortpair',Or(I(0,'br'),And(I(0,'gpu'),I(1,'gpu'))))
    forward=Or(I(0,'pred'),And(inv(I(0,'br')),I(1,'pred')))
    name('go',And('move',inv('flush'),forward))
    name('seq',And('move',inv('flush'),inv(forward)))
    name('hold',And(inv('move'),inv('flush')))
    for p,addr in enumerate((pc,pc1)):
        layer(3+p)
        target=add(addr,[port(p,b) for b in (9,10,11,25)])
        for j,n in enumerate(target):
            name(I(p,'t'+str(j)),n)
            name(I(p,'pc'+str(j)),addr[j])
            name(I(p,'alt'+str(j)),Mux(I(p,'pred'),(pc1 if not p else pc2)[j],n))
    layer(2)
    for j in range(4):
        name('target'+str(j),Mux(I(0,'br'),I(0,'t'+str(j)),I(1,'t'+str(j))))
    # Decode both instructions, with B suppressed if A is a branch.
    for p in [0,1]:
        layer(6+p)
        def b(j):return port(p,j)
        def put(k,n):return name(I(p,k),n)
        put('br',b(6))
        ld=put('ld',And(inv(b(4)),inv(b(5)),inv(b(6))))
        sw=put('sw',And(inv(b(4)),b(5),inv(b(6))))
        # The branch condition bit is otherwise unused on SW (funct3=010).
        # Reuse the ROB field as a store-only GPU tag. The ordinary address
        # match vector is zero for these stores, including on the LSQ path.
        gpu=put('gpu',And(sw,EQ([b(k) for k in (9,10,11,25)],10)))
        put('ne',Or(b(12),gpu))
        imm=And(b(4),inv(b(5)))
        for n,v in zip(ops,[0,7,6,4]):
            put(n,And(b(4),EQ([b(k) for k in (12,13,14)],v)))
        for j in range(3):
            put('d'+str(j),And(Or(b(4),ld),EQ([b(7),b(8)],j+1)))
            put('a'+str(j),EQ([b(15),b(16)],j+1))
            put('b'+str(j),And(b(5),EQ([b(20),b(21)],j+1)))
        for j in range(12):put('imm'+str(j),And(imm,b(20+j)))
        for j in range(9):
            wr=EQ([b(k) for k in (9,10,11,25)],9 if j==8 else j)
            rd=EQ([b(k) for k in (22,23,24,25)],j)
            put('adr'+str(j),D((wr,sw),(rd,ld)))
    # The eight entries contain their operands, a ROB result, and an LSQ address.
    # A shift by two also moves all physical tags by two.
    groups=[(8,bits('pc')+['pred','ne','br']),(9,bits('alt')),
        (10,bits('d',3)),(11,bits('a',3)),(12,bits('b',3)),
        (13,ops),(14,['ld','sw']+bits('adr',3)),
        (15,['adr'+str(j) for j in range(3,9)]),
        (16,bits('imm',6)),(17,['imm'+str(j) for j in range(6,12)])]
    for lev,fields in groups:
        layer(lev)
        for field in fields:
            for j in range(8):
                new=U(j+2,field) if j<6 else I(j-6,field)
                FF(U(j,field),Mux('move',new,U(j,field)))
    layer(18)
    v=[U(j,'v') for j in range(8)]
    done=[U(j,'done') for j in range(8)]
    busy=[U(j,'busy') for j in range(8)]
    name('move',And(*[Or(inv(v[j]),done[j]) for j in [0,1]]))
    for j in [0,1]:name('ret'+str(j),And(v[j],'move',inv('clear')))
    grant=lambda k,j:U(j,'issue'+str(k))
    for j in range(8):
        name(U(j,'fired'),Or(grant(0,j),grant(1,j)))
        name(U(j,'exec'),Or(done[j],busy[j],And(U(j,'fired'),inv(U(j,'ld')))))
        name(U(j,'pending'),And(U(j,'fired'),U(j,'ld')))
        name(U(j,'alive'),And(v[j],*[inv(U(k,'miss')) for k in range(j)]))
    for j in range(8):
        new=U(j+2,'alive') if j<6 else And(inv('flush'),*([inv('shortpair')] if j==7 else []))
        FF(v[j],And(inv('clear'),Mux('move',new,U(j,'alive'))))
        for k,f in [('done','exec'),('busy','pending')]:
            update=Mux('move',U(j+2,f),U(j,f)) if j<6 else And(inv('move'),U(j,f))
            FF(U(j,k),And(inv('clear'),update))
    # One-hot rename tables for each prefix; age is the physical tag.
    # For a younger reader, only the nearest older version of a name matters.
    layer(19)
    for j in range(8):
        for r in range(3):name(U(j,'dest'+str(r)),And(v[j],U(j,'d'+str(r))))
    for r in range(3):
        for j in range(8):
            name(f'rat{r}.{j}',And(U(j,'dest'+str(r)),*[inv(U(k,'dest'+str(r))) for k in range(j+1,8)]))
    for aix,s in enumerate('ab'):
        for j in range(8):
            layer(20+aix*2+int(j>=5))
            matches=[D(*[(U(k,'dest'+str(r)),U(j,s+str(r))) for r in range(3)]) for k in range(j)]
            wait=[]
            for k in range(j):
                tag=name(U(j,s+'q'+str(k)),And(matches[k],*[inv(t) for t in matches[k+1:]]))
                wait.append(And(tag,inv(done[k])))
            for k in range(3):
                name(U(j,s+'q'+str(8+k)),And(U(j,s+str(k)),*[inv(t) for t in matches]))
            if wait:name(U(j,s+'wait'),Or(*wait))
    # LSQ: associative comparison against older stores. Ordinary memory has
    # no observable read effect. The input switch is sampled at issue.
    for j in range(8):
        layer(24 if j<5 else 25 if j<7 else 38)
        memwrite=And(v[j],U(j,'sw'),inv(U(j,'adr8')),
                     inv(And('protect',Or(*[U(j,'adr'+str(k)) for k in range(4,8)]))))
        name(U(j,'memwriter'),memwrite)
        if not j:continue
        prior=[]
        for k in range(j):
            hit=D(*[(U(k,'adr'+str(b)),U(j,'adr'+str(b))) for b in range(8)])
            prior.append(And(hit,U(k,'memwriter')))
        wait=[]
        for k in range(j):
            q=name(U(j,'bypass'+str(k)),And(U(j,'ld'),prior[k],*[inv(t) for t in prior[k+1:]]))
            wait.append(And(q,inv(done[k])))
        name(U(j,'bypass'),And(U(j,'ld'),Or(*prior)))
        name(U(j,'lswait'),Or(*wait))
    layer(26)
    for j in range(8):
        deps=[inv(U(j,wait)) for wait in ('await','bwait','lswait')] if j else []
        ready=name(U(j,'ready'),And(v[j],inv(done[j]),inv(busy[j]),*deps))
        older=[And(v[k],U(k,'br'),inv(done[k])) for k in range(j)]
        name(U(j,'req0'),And(ready,inv(U(j,'ld')),inv(U(j,'sw')),
            *([inv(And(U(j,'br'),Or(*older)))] if j else [])))
    # Primary port picks oldest non-memory request. The second independently
    # selects the oldest non-branch request left over, including a load or store.
    for j in range(8):
        name(grant(0,j),And(U(j,'req0'),*[inv(U(k,'req0')) for k in range(j)]))
        name(U(j,'req1'),And(U(j,'ready'),inv(U(j,'br')),inv(grant(0,j))))
        name(grant(1,j),And(U(j,'req1'),*[inv(U(k,'req1')) for k in range(j)]))
    for k in range(2):
        for ai,s in enumerate('ab'):
            layer(27+2*k+ai)
            for q in range(11):
                pairs=[]
                for j in range(8):
                    if j<=q<8:continue
                    term=U(j,s+'q'+str(q))
                    if k and ai and q<8:term=Or(term,U(j,'bypass'+str(q)))
                    pairs.append((grant(k,j),term))
                n=str(k)+s+str(q)
                if pairs:name(n,D(*pairs))
                else:name(n,And('move',inv('move')))
        layer(31+k)
        for j in range(12):
            name(f'{k}i{j}',D(*[(grant(k,i),U(i,'imm'+str(j))) for i in range(8)]))
        for op in ops:name(str(k)+op,D(*[(grant(k,i),U(i,op)) for i in range(8)]))
    layer(33)
    for j in range(8):
        name(U(j,'read'),And(grant(1,j),U(j,'ld'),*([inv(U(j,'bypass'))] if j else [])))
    name('1pass',D(*[(grant(1,j),U(j,'sw')) for j in range(8)],*[(grant(1,j),U(j,'bypass')) for j in range(1,8)]))
    for n in range(9):
        name('rd'+str(n),D(*[(U(j,'read'),U(j,'adr'+str(n))) for j in range(8)]))
    layer(34)
    for j in range(8):
        for k,s in enumerate('AB'):
            name(f'q{j}'+s,Mux('move',grant(k,j+2),grant(k,j)) if j<6 else And(inv('move'),grant(k,j)))
        name(f'q{j}K',And(inv('move'),inv(U(j,'fired'))))
        if j<6:name(f'q{j}N',And('move',inv(U(j+2,'fired'))))
    layer(35)
    for idx in range(12):
        if idx<9:
            n='m'+str(idx)
            def writes(j):
                return And('ret'+str(j),U(j,'sw'),U(j,'adr'+str(idx)),*([inv('protect')] if 4<=idx<8 else []))
        else:
            n='x'+str(idx-8)
            def writes(j):return And('ret'+str(j),U(j,'d'+str(idx-9)))
        h,t=writes(0),writes(1)
        name(n+'T',t);name(n+'H',And(h,inv(t)));name(n+'K',And(inv(h),inv(t)))
    for j,tag in enumerate(('gpuH','gpuT')):
        name(tag,And('ret'+str(j),U(j,'sw'),U(j,'ne')))
    layer(36)
    for i in range(8):name(U(i,'branch'),And(grant(0,i),U(i,'br')))
    def select(s):return D(*[(U(i,'branch'),U(i,s)) for i in range(8)])
    name('resolve',Or(*[U(i,'branch') for i in range(8)]))
    name('taken',And('resolve',inv(X('different',select('ne')))))
    name('flush',X('taken',select('pred')))
    for j in range(2):name('train'+str(j),select('pc'+str(j)))
    for j in range(4):name('fix'+str(j),select('alt'+str(j)))
    for j in range(8):name(U(j,'miss'),And('flush',U(j,'branch')))
    for n,z in BUS.items():c.port(n,9,'R',z)
    c.scope={}
    layer(26)
    name('dual',And(Or(*[grant(0,i) for i in range(8)]),Or(*[grant(1,i) for i in range(8)])))
    name('stlf',D(*[(grant(1,i),U(i,'bypass')) for i in range(1,8)]))
    name('freeze',inv('move'))
    for row,names in enumerate([['ret0','ret1','dual','stlf','go','taken','flush','freeze'],
             *[[f'rat{r}.{j}' for j in range(8)] for r in [2,1,0]],
             *[[grant(k,j) for j in range(8)] for k in [1,0]],done,v]):
        layer(22+row)
        for j,s in enumerate(names):
            n=f'led{row}.{j}'
            c.scope[row,j]=s
            name(n,l.buffer(s))
            c.port(n,22+row,'L',-116+4*j)
    c.finalize()
    return c

class Plane:
    def __init__(self,net,i):
        self.net=net;self.i=i;self.cse={}
    def name(self,n,x):
        if n!=x:self.net.alias[n]=x
        return n
    def nand(self,*a):
        args=tuple(sorted(set(a)))
        assert args
        if args in self.cse:return self.cse[args]
        n='g'+str(len(self.net.gates));self.net.gates[n]=args;self.net.floor[n]=self.i
        self.cse[args]=n
        return n
    def buffer(self,x):
        n='g'+str(len(self.net.gates));self.net.gates[n]=(x,)
        self.net.floor[n]=self.i
        return self.nand(n)
    def inv(self,n):
        if n in self.net.gates and self.net.floor[n]==self.i and len(self.net.gates[n])==1:return self.net.gates[n][0]
        return self.nand(n)
    def And(self,*a):return a[0] if len(a)==1 else self.inv(self.nand(*a))
    def Or(self,*a):return a[0] if len(a)==1 else self.nand(*(self.inv(n) for n in a))
    def dot(self,*terms):return self.nand(*(self.nand(*t) for t in terms))
    def X(self,a,b):
        t=self.nand(a,b);return self.nand(self.nand(a,t),self.nand(b,t))
    def Mux(self,s,x,y):return self.dot((s,x),(self.inv(s),y))
    def FF(self,n,x):
        self.net.ff[n]=x;self.net.floor[n]=self.i
        return n

class Logic:
    def __init__(self):
        self.alias={};self.ff={};self.gates={};self.floor={};self.ports={};self.inputs=set();self.layers={}
    def layer(self,lev):
        if lev not in self.layers:self.layers[lev]=Plane(self,lev)
        return self.layers[lev]
    def port(self,n,i,side,z):self.ports[n]=(i,side,z)
    def input(self,n,i,side,z):
        self.inputs.add(n);self.floor[n]=i;self.port(n,i,side,z)
    def key(self,n):
        while n in self.alias:n=self.alias[n]
        return n
    def finalize(self):
        self.ff={n:self.key(x) for n,x in self.ff.items()}
        self.gates={n:tuple(dict.fromkeys(self.key(k) for k in args)) for n,args in self.gates.items()}
        names=set(self.floor)
        assert not set(self.ff)&set(self.gates)
        assert not set(self.alias)&names
        assert not {k for a in self.gates.values() for k in a}-names
        assert not set(self.ff.values())-names
        self.users=defaultdict(set)
        for n,args in self.gates.items():
            for k in args:self.users[k].add(n)
        for n,k in self.ff.items():self.users[k].add(n)
        self.span={n:{self.floor[n]}|{self.floor[t] for t in self.users[n]} for n in self.floor}
        for n,(i,r,z) in self.ports.items():self.span[self.key(n)].add(i)
        self.bus={n:layers for n,layers in self.span.items() if len(layers)>1}
    def stats(self):
        print('net',len(self.gates),len(self.ff),len(self.bus))
        for i in sorted(self.layers):
            here={n for n,t in self.floor.items() if t==i}
            cut=sum(min(fs)<=i<=max(fs) for fs in self.bus.values())
            print(i,len(here),len(here & self.ff.keys()),sum(i in fs and n not in here for n,fs in self.bus.items()),cut)
if __name__=='__main__':board().stats()

