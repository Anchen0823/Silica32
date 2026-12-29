"""Silica 5.1: remove repeated horizontal crossings in the V5 controller.

Run from RV32v51. Ports, clock networks, FF pairs, gate inputs and rows are
fixed. Scale the objective toward single-sink gates and critical waypoints.
All positions remain on the original four-block grid and retain the original
gap separating adjacent NAND stacks. The static timing check is separate.
"""
from collections import defaultdict, Counter
import json, random, sys
from pathlib import Path
import routes4
from floor4 import hardware

origin = Path('../src/qa/layout.json')
output = Path('qa/layout.json')
c = hardware()
row,side,seed = json.loads(origin.read_text())
comb = c.gates
reg = set(c.ff.values())
hot = {c.key(name) for name in """
g3001 g3004 g3005 g3006 g3033 u4.bypass1 g3035 u4.lswait
g3432 g3435 u4.ready g3444 u4.req0 g3538 g3539 u5.issue0 g3611 0a8
g4536 g4537 g4539 g4540 g4541 taken g4552 g4554 flush g4610 u0.miss
g1921 g1936 u2.alive g2040 g2041 g2042 g2043
""".split()}
def interval(n):
    taps=[row[k]+2 for k in comb[n]]+[row[n]+3]
    return min(taps),max(taps)
def mask(z,z1):
    return ((1<<(z1-z+1))-1)<<(z+1100)
def cover(n,extra=0):
    a,b=interval(n)
    return mask(a-extra,b+extra)
bands={n:cover(n) for n in comb}
avoid={n:cover(n,1) for n in comb}
groups=defaultdict(list)
for n in comb:groups[c.floor[n]].append(n)
# Local segments / fanout on each floor.
nets=defaultdict(list)
for n in c.floor:
    for i in sorted(c.span[n]):
        users=[k for k in c.users[n] if c.floor[k]==i and k in comb]
        if i==c.floor[n] and n not in c.inputs:
            source=n if n in comb else 4
            extra=[]
            if n in side and not(n in c.ff and side[n]=='L'):
                extra.append(-4 if side[n]=='L' else routes4.W-2)
            if n in reg:extra.append(8)
        elif users:
            source=-4 if side[n]=='L' else routes4.W-2
            extra=[]
        else:continue
        nets[i].append((n,source,users+extra))
def check(st):
    assert set(st)==set(seed)
    for i,plane in sorted(groups.items()):
        columns=defaultdict(int)
        for n in plane:
            x=st[n]
            assert 8<=x<=routes4.W-8 and x%4==0
            assert not (columns[x]&avoid[n]),(i,n)
            columns[x]|=bands[n]

def veil(st,ignore):
    projection=defaultdict(int)
    wires=defaultdict(int)
    for n,x in st.items():
        if c.floor[n]!=ignore:projection[x]|=bands[n]
    for i in nets:
        if i==ignore:continue
        for n,source,taps in nets[i]:
            a=source if type(source)==int else st[source]+2
            ps=[x if type(x)==int else st[x] for x in taps]
            if not ps:continue
            ps.append(a)
            lo,hi=min(ps),max(ps)
            wires[row[n]]|=mask(lo,hi)
    return projection,wires

def stats(st):
    projection=defaultdict(int)
    horizontal=paircost=0
    for i,plane in sorted(groups.items()):
        for n in plane:
            x=st[n]
            projection[x]|=bands[n]|(bands[n]>>1)
            projection[x+1]|=mask(row[n]+3,row[n]+3)
            projection[x+2]|=mask(row[n],row[n]+3)
        for n,source,taps in nets[i]:
            a=source if type(source)==int else st[source]+2
            ps=[x if type(x)==int else st[x] for x in taps]
            paircost+=sum(abs(a-x) for x in ps)
            ps.append(a)
            lo,hi=min(ps),max(ps)
            horizontal+=hi-lo
            bit=mask(row[n],row[n])
            for x in range(lo,hi+1):projection[x]|=bit
    return horizontal,paircost,sum(m.bit_count() for m in projection.values()),sum(seed[k]!=v for k,v in st.items())

def relax(st,i,rng,passes):
    # The store/load and commit planes have stricter delay constraints.
    projection_weight={30:2,27:12,12:2}.get(i,35)
    others,rows=veil(st,i)
    columns=defaultdict(int)
    for n in groups[i]:columns[st[n]]|=bands[n]
    touched=defaultdict(list)
    for net in nets[i]:
        n,src,ps=net
        for k in [src]+ps:
            if type(k)==str:touched[k].append(net)
    order=list(groups[i])
    for iteration in range(passes):
        rng.shuffle(order)
        for n in order:
            old=st[n]
            columns[old]^=bands[n]
            # Weighted absolute distances and the exact wire span variation.
            terms=Counter()
            edges=[]
            for name,src,ps in touched[n]:
                main=src==n
                peers=ps if main else [src]+[k for k in ps if k!=n]
                coords=[]
                for j,k in enumerate(peers):
                    pos=k if type(k)==int else st[k]+(2 if not main and j==0 else 0)
                    if main:pos-=2
                    coords.append(pos)
                    if main or j==0:
                        w=2
                        if name in hot and (k in hot or n in hot or type(k)==int):w+=8
                        terms[pos]+=w
                if coords:
                    terms[min(coords)]+=3
                    terms[max(coords)]+=3
                    outside=~(rows[row[name]]>>2 if main else rows[row[name]])
                    edges.append((min(coords),max(coords),outside))
            pts=sorted(terms.items())
            if pts:
                # Piecewise-linear cost allows testing only the two nearest
                # unoccupied legal columns on either side of the median.
                w=sum(terms.values())
                acc=0
                for median,weight in pts:
                    acc+=weight
                    if acc*2>=w:break
                def cost(x):
                    extra=(bands[n]&~others[x]).bit_count()
                    for a,b,flags in edges:
                        if x<a:extra+=(mask(x,a)&flags).bit_count()
                        if x>b:extra+=(mask(b,x)&flags).bit_count()
                    return sum(abs(x-k)*v for k,v in pts)+projection_weight*extra
                best=(cost(old),0,old)
                for sign in (-1,1):
                    base=median//4*4 if sign<0 else (median+3)//4*4
                    for q in range(base,7 if sign<0 else routes4.W-7,4*sign):
                        if not 8<=q<=routes4.W-8:continue
                        if not columns[q]&avoid[n]:
                            best=min(best,(cost(q),1,q))
                            if abs(q-median)>16:break
                st[n]=best[-1]
            columns[st[n]]|=bands[n]
def plan(planes,passes=5):
    st=seed.copy()
    rng=random.Random(510)
    check(seed)
    print('old hwire,point-to-point,projected,changes',stats(seed))
    for i in planes:relax(st,i,rng,passes)
    check(st)
    print('new hwire,point-to-point,projected,changes',stats(st))
    return st
if __name__=='__main__':
    st=plan([int(v) for v in sys.argv[1:]] if sys.argv[1:] else list(groups))
    output.write_text(json.dumps([row,side,st]))
