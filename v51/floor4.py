"""Place one row per net and one vertical riser per inter-floor connection."""
import json, random
from collections import defaultdict,Counter
from net4 import *
from pathlib import Path
import statistics as stats

CM=-708;CS=-700
ban=set(range(CM-8,CS+16,4))
ZLO=-896;ZHI=1164
RANGE=set(range(ZLO,ZHI,4))-ban
HEIGHT=8
def Y(i):return -36+8*i
def span(g,n):
    t=g.span[n]
    return range(min(t),max(t)+1)
def refresh(c):
    c.span={n:{c.floor[n]}|{c.floor[t] for t in c.users[n]} for n in c.floor}
    for n,(i,r,z) in c.ports.items():c.span[c.key(n)].add(i)
    c.bus={n:layers for n,layers in c.span.items() if len(layers)>1}
def hardware():
    c=board()
    # Logical groups -> physical planes, in units of eight blocks above the base.
    # Relocate LSQ comparators and ROB payload banks near their consumers.
    led={c.key(n) for n in c.ports if n.startswith('led')}
    led.update(c.gates[n][0] for n in list(led))
    order=[0,1,2,3,4,5,6,7,8,None,9,36,18,34,35,10,19,11,20,21,27,29,12,22,23,28,30,26,14,15,24,25,38,33,13,16,17,31,32]
    for n,i in c.floor.items():
        if n not in led:c.floor[n]=order.index(i)
    c.planes=list(range(max(c.floor.values())+1))
    refresh(c)
    return c

def order_nets(c,nodes):
    def key(n):
        layers=c.span[n]
        return (-len(layers),-len(span(c,n)),n)
    return sorted(nodes,key=key)

def place(c,quiet=False):
    rng=random.Random(114)
    occ={i:{} for i in c.planes}
    used=defaultdict(set)
    row={};side={}
    fixed={c.key(n):(i,r,z) for n,(i,r,z) in c.ports.items()}
    dreg={v:k for k,v in c.ff.items()}
    cls=lambda n:dreg.get(n,n)
    def mark(n,z,sign):
        assert z not in ban,(n,z)
        for i in c.span[n]:
            assert z not in occ[i],(n,i,z,occ[i].get(z))
            occ[i][z]=n
        row[n]=z
        if n in c.ff:
            d=c.ff[n]
            mark(d,z-4,None)
        if sign:
            side[n]=sign
            for i in span(c,n):
                assert z not in used[sign,i],(n,i,sign,z)
                used[sign,i].add(z)
    for n,(i,r,z) in fixed.items():mark(n,z,r)
    # Per-floor preferred locations for new wires. Neighbour weighting is
    # local: an inverter which is adjacent to a latch prefers the latch row.
    targets={}
    for i in c.planes:
        ids=[n for n,val in c.floor.items() if val==i and n not in dreg]
        for k,n in enumerate(ids):
            targets[n]=int((-660+1650*(k+.5)/max(1,len(ids)))//4)*4
    targets.update(row)
    neigh=defaultdict(set)
    for n,aa in c.gates.items():
        for a in aa:
            neigh[cls(n)].add(cls(a))
            neigh[cls(a)].add(cls(n))
    # Pull local groups towards predetermined ports.
    initial=targets.copy()
    for _ in range(9):
        for n,ns in neigh.items():
            if n in fixed:continue
            targets[n]=round((0.8*stats.median([targets[k] for k in ns])+0.2*initial[n])/4)*4
    def places(n,bus):
        local=RANGE.copy()
        for i in c.span[n]:
            local.difference_update(occ[i])
        if n in c.ff:
            k=c.floor[n]
            local={z for z in local if z-4 in RANGE and z-4 not in occ[k]}
        z0=targets[n]
        if not bus:
            near=[row[k] for k in neigh[n] if k in row]
            if near:z0=round((targets[n]+stats.median(near))/8)*4
            assert local,(n,c.floor[n])
            return min(local,key=lambda z:(abs(z-z0),z)),None
        poss=[]
        for s in ('L','R'):
            if s=='R' and n in c.ff:continue
            available=local.copy()
            for i in span(c,n):available.difference_update(used[s,i])
            if not available:continue
            z=min(available,key=lambda z:(abs(z-z0),z))
            score=abs(z-z0)+sum(len(used[s,i]) for i in span(c,n))/len(span(c,n))
            poss.append((score,z,s))
        if not poss:
            raise ValueError((n,c.span[n],targets[n],len(local)))
        return min(poss)[1:]
    # Inter-floor tracks first; a register occupies two adjacent rows on its own plane.
    todo=set(c.bus)-set(row)
    seq=order_nets(c,todo)
    for n in seq:
        z,s=places(n,True);mark(n,z,s)
    for n in sorted(c.ff):
        if n not in row:mark(n,*places(n,False))
    for n in c.floor:
        if n not in row:mark(n,*places(n,False))
    allkeys=[n for n in c.floor if n not in dreg and n not in fixed]
    arcs=defaultdict(list)
    for n,aa in c.gates.items():
        members=[n,*aa]
        for x in members:arcs[cls(x)].append(([t for t in members if t!=x],(4 if x in dreg else 0)))
    for it in range(12):
        rng.shuffle(allkeys)
        for n in allkeys:
            bounds=[]
            for peers,off in arcs[n]:
                pp=[row[k]+off for k in peers]
                if pp:bounds.extend([min(pp),max(pp)])
            if not bounds:continue
            bounds.sort()
            a,b=bounds[len(bounds)//2-1:len(bounds)//2+1]
            old=row[n];s=side.get(n)
            if a<=old<=b and it%3:continue
            med=max(a,min(b,int(stats.mean(bounds)//4)*4))
            if it%4==0:med=(a+b)//8*4
            def available(z):
                if z not in RANGE:return False
                for j in c.span[n]:
                    if z in occ[j] and cls(occ[j][z])!=n:return False
                if n in c.ff:
                    if z-4 not in RANGE:return False
                    j=c.floor[n]
                    if z-4 in occ[j] and cls(occ[j][z-4])!=n:return False
                if s:
                    for j in span(c,n):
                        if z in used[s,j] and z!=old:return False
                return True
            pos=old;cost=sum(abs(old-v) for v in bounds)
            for d in [-4,4]:
                q=med
                while q!=old and not available(q) and ZLO<=q<ZHI:q+=d
                if q==old or q<ZLO or q>=ZHI:continue
                v=sum(abs(q-t) for t in bounds)
                if (v,abs(med-q))<(cost,abs(med-pos)):pos=q;cost=v
            if pos==old:continue
            if s:
                for j in span(c,n):used[s,j].remove(old)
            for j in c.span[n]:del occ[j][old]
            if n in c.ff:del occ[c.floor[n]][old-4]
            mark(n,pos,s)
    if not hasattr(c,"scope"):return row,side
    # Keep the flush-to-valid path for retiring slot 1 on the same side
    # of plane 12 as the register. Exchange with unused local inverters.
    for a,b in [('g2025','g1888'),('g2026','g1943'),('g2027','g1929'),
                ('g2006','g1943'),('g2007','g1929')]:
        assert a not in side and b not in side and not c.users[b]
        assert c.floor[a]==c.floor[b]==12
        row[a],row[b]=row[b],row[a]
    if not quiet:print('rows',len(row),'tracks',len(side),'peak',max(map(len,used.values())))
    return row,side

def cols(c,row,side,quiet=False):
    from heapq import heappush,heappop
    bands=defaultdict(list);stations={}
    for n,aa in c.gates.items():
        r=[row[n]+3]+[row[a]+2 for a in aa]
        bands[c.floor[n]].append((min(r),max(r),n))
    worst=0;linecount=0;last=[]
    for i,items in sorted(bands.items()):
        room=[];end=[];count=0
        for a,b,n in sorted(items):
            while end and end[0][0]+1<a:heappush(room,heappop(end)[1])
            if not room:
                heappush(room,count)
                count+=1
            q=heappop(room);heappush(end,(b,q))
            stations[n]=8+4*q
            linecount+=b-a
        worst=max(count,worst)
        last.append((count,i))
    if not quiet:print('maxcolumns',worst,'zlength',linecount,'peak',sorted(last,reverse=True)[:10])
    return stations
if __name__=='__main__':
    c=hardware()
    row,side=place(c)
    st=cols(c,row,side)
    Path('qa/layout.json').write_text(json.dumps([row,side,st]))
