"""Silica V5 raster planes. 16 columns, 24 rows. Positive logic. Row zero
is the bottom, and bit zero is leftmost from the front (looking west).

A lower adapter places each of 16 columns' inputs in a single bank. Each
bank has a write selector and data line, four vertically shifted sprite
terms, a pair of physical latches, a compositor and a collision comparator.
"""
from fab import Fab, Grid, dust, rep
from pipeline import Pipe
from control import spiral
from panel import line

BUS={f's{i}_{k}':-576+32*k+4*i for i in range(4) for k in range(16)}
BUS.update({f'row{j}':4*j for j in range(5)})
BUS.update({f'data{k}':24+4*k for k in range(16)})
BUS.update(write=92,clear=96,dot=100,stamp=104)
BUS.update({f'sy{j}':112+4*j for j in range(5)})
def base(n):
    return 28+8*int(n[1]) if n.startswith('s') and n[1].isdigit() else 20
FOLD=156
def offset(y):return FOLD if y>20 else 0
PORTS={n:(offset(base(n))-6,base(n),z) for n,z in BUS.items()}
ROOTS=((-18,20,360),(-24,18,368))
Y0=60
Z0=264
CZ=324
BANK=(864,768,672,576,480,384,256,160,-96,-192,-288,-384,-480,-576,-672,-768)
OUTPUT=960
SHARED=[f'{prefix}{i}' for prefix in ('row','sy') for i in range(5)]+['clear','stamp']
VBUS={n:BUS[n] for n in SHARED}
for k,z in enumerate(BANK):
    VBUS[f'en{k}']=z
    VBUS[f'val{k}']=z+4
    for i in range(4): VBUS[f's{i}_{k}']=z+16+4*i
STRIP=244
ORIGIN=STRIP+40
RIGHT=96
TAIL=RIGHT+60
FACE=ORIGIN+TAIL+6
GATHER=ORIGIN+TAIL+4

class Matrix(Pipe):
    def plan(self):
        Grid.plan(self)
        # The upper four decks share their X range with the shifter to the west.
        if 20<self.y<60:
            for n,x in self.stations.items():
                self.stations[n]=x+FOLD
                self.src[n]+=FOLD
            for n,points in self.loads.items():
                self.loads[n]=[x if x==self.right-2 else x+FOLD for x in points]
            self.cols={x+FOLD:c for x,c in self.cols.items()}
            assert max(self.cols)<self.right-4

def adapter(f,y):
    g=Matrix(f,y,'purple_concrete' if y>20 else 'green_concrete',STRIP)
    g.left+=offset(y)
    for n,z in BUS.items():
        if base(n)==y:g.inp(n,z)
    targets={n:z for n,z in VBUS.items() if base(n)==y}
    g.pre.update({n:z for n,z in targets.items() if n not in SHARED})
    N=g.N
    if y==20:
        # Decode point writes once for all 24 rows.
        no=g.inv('write',88)
        p=N('dot1','dot','data4',t=108)
        for k,z in enumerate(BANK):
            xy=[f'data{i}' if k>>i&1 else g.inv(f'data{i}',52) for i in range(4)]
            e=N(f'xy{k}',*xy,'dot',t=132 if k<8 else -4)
            N(f'en{k}',no,e)
            d=N(f'w{k}','write',f'data{k}',t=132 if k<8 else -4)
            N(f'val{k}',d,p)
    else:
        # Recode the same payload at its physical destination. The output
        # and input share the abstract name but use disjoint horizontal nets.
        g.pre={f'out_{n}':z for n,z in targets.items()}
        for n,z in targets.items():
            N(f'out_{n}',g.inv(n,z))
    g.output={n:('out_'+n if y>20 else n) for n in targets}
    for n in g.output.values():g.out(n,True)
    assert not g.pre
    g.draw()
    return g

def plane(f,row):
    y=Y0+8*row
    g=Matrix(f,y,'cyan_concrete' if row%2==0 else 'blue_concrete',RIGHT)
    for n,z in VBUS.items():g.inp(n,z)
    for k,z in enumerate(BANK):
        g.pre[f'led{k}']=z+48
        for j in range(4):g.pre[f'm{j}_{k}']=z+32+4*j
    g.pre['hit']=OUTPUT
    N=g.N
    def eq(prefix,num):
        return [prefix+str(j) if num>>j & 1 else g.inv(prefix+str(j),80) for j in range(5)]
    rowaddr=N('!selected',*eq('row',row),t=32)
    layer=[N(f'!select{i}',*eq('sy',row-i),t=64) for i in range(min(row+1,4))]
    ns=g.inv('stamp',88)
    # Each column of the decoder has one input, four independently tapped
    # outputs and repeaters along the run. Split at the centre for direction.
    for start in (0,8):
        for j,n in enumerate([*layer,ns,'clear',rowaddr]):
            names=[]
            for k in range(start,start+8,2):
                ts=[BANK[k+1]+v for v in (80,84,88,92)]+[BANK[k]+v for v in (12,88,8)]
                names.append(g.row(f'buf{k//2}_{n}',ts[j]))
            g.gates.append((names,[n],None,False))
    collisions=[]
    for k,z in enumerate(BANK):
        def buf(n):return f'buf{k//2}_{n}'
        q=f'q{k}'
        products=[N(f'm{i}_{k}',buf(s),f's{i}_{k}') for i,s in enumerate(layer)]
        sprite=N(f'spr{k}',*products,t=z+52)
        mask=N(f'freeze{k}',buf(rowaddr),f'en{k}',t=z+56)
        val=N(f'put{k}',buf(rowaddr),f'en{k}',f'val{k}',t=z+60)
        ink=N(f'stamp{k}',sprite,buf(ns),t=z+64)
        keep=N(f'keep{k}',q,mask,buf('clear'),t=z+68)
        g.ff(q,val,ink,keep,t=z+72,c='green_concrete')
        g.out(N(f'led{k}',*products,g.inv(q,z+8 if k%2 else z+84)),True)
        collisions.append(N(f'overlap{k}',sprite,q,t=z+12 if k%2 else z+80))
    g.out(N('hit',*collisions),True)
    g.buses();g.draw()
    return g

def _surface(f,k,row,x,y,z):
    # Two 5-wide banks of powered lamps also light the rows above and
    # below their drivers. No diagonally adjacent lamp is counted on.
    f.wire(x+1,y,z,rep('e'),'waxed_cut_copper')
    for dz in (-1,0,1):
        f.wire(x+2,y,z+dz,dust,'waxed_cut_copper')
    for dy in (-1,1):
        f.wire(x+3,y+dy,z-dy,dust,'polished_andesite')
        for dz in range(-2,3):
            f.wire(x+4,y+dy,z+dz,dust,'polished_andesite')
            f.wire(x+5,y+dy,z+dz,rep('e'),'waxed_oxidized_copper')
    for dy in range(-4,4):
        for dz in range(-4,4):
            d=max(abs(dy),abs(dz))
            mat='redstone_lamp' if d<=2 else 'black_concrete' if d==3 else 'polished_blackstone'
            f.put(x+6,y+dy,z+dz,mat)
    return (x+6,y,z)

def _layer(f,g,row):
    y=g.y
    centres={}
    for k in range(16):
        start=g.rows[f'led{k}']
        end=Z0-8*k
        bend=RIGHT+4*(8-k if k<8 else k-7)
        pins=[(RIGHT,y,start),(bend,y,start),(bend,y,end),(TAIL,y,end)]
        line(f,pins,'cyan_concrete',12,[1])
        centres[k,row]=_surface(f,k,row,TAIL,y,end)
    line(f,[(RIGHT,y,OUTPUT),(RIGHT+44,y,OUTPUT),(RIGHT+44,y,CZ),(TAIL,y,CZ)],
         'magenta_concrete',12,[1])
    for j in (1,2,3):
        f.wire(TAIL+j,y,CZ,rep('e') if j==2 else dust,'magenta_concrete')
    return centres

def build(f, *, inspect=None):
    """Draw in local coordinates. Pass an empty dict for timing analysis."""
    from routes4 import Shift
    front=[adapter(f,y) for y in (20,28,36,44,52)]
    back=Shift(f,ORIGIN)
    planes=[]
    lamps={}
    ff={}
    hits={}
    for row in range(24):
        g=plane(back,row)
        for key,(x,y,z) in _layer(back,g,row).items():
            lamps[key]=(ORIGIN+x,y,z)
            assert ORIGIN+x==FACE
        hits[row]=(ORIGIN+RIGHT,g.y,OUTPUT)
        planes.append(g)
        for k in range(16):
            ff[k,row]=tuple((ORIGIN+x,y,z) for x,y,z in g.ffmap[f'q{k}'])
    last=planes[-1].y
    spiral(f,GATHER,last,CZ,20,'magenta_concrete')
    for n,z in VBUS.items():
        y=base(n)
        end=ORIGIN-6
        line(f,[(STRIP,y,z),(end,y,z)],'purple_concrete',12,[1,end-STRIP-1])
        f.rise(end,y,z,last-y,1,'purple_stained_glass')
    for x,y,z in ROOTS:
        line(f,[(x,y,z),(x+ORIGIN,y,z)],'orange_concrete',12,[1,ORIGIN-1])
        back.rise(x,y,z,last-20,-1,'orange_stained_glass')
        back.wire(x+1,y,z)
        for t in range(y+16,y+last-20+1,16):
            f.b[ORIGIN+x+2,t-1,z]='orange_stained_glass'
    if inspect is not None:
        inspect.update(front=front,planes=planes)
    return dict(lamps=lamps,ff=ff,hit=(GATHER,20,CZ),face=FACE,z0=Z0,raw_hits=hits,
                ports=PORTS,roots=ROOTS)

def logic_test(state):
    # Evaluate every gate using bit-parallel test vectors. Check the
    # combinational outputs as well as the next locked VRAM contents.
    from random import Random
    from functools import reduce
    from operator import and_
    from graphlib import TopologicalSorter
    cases=[]
    rng=Random(5024)
    for row in range(32):
        for data in range(32):
            cases.append(('dot',row,data))
        for data in (0,65535,21845,43690,rng.randrange(65536)):
            cases.append(('write',row,data))
    for n in ('idle','clear','stamp','write','dot'):
        for i in range(192):cases.append((n,rng.randrange(32),rng.randrange(65536)))
    nbits=len(cases);ones=(1<<nbits)-1
    def sample():
        return rng.getrandbits(nbits)
    def pack(it):
        return sum(int(v)<<j for j,v in enumerate(it))
    def binary(vectors,width):
        return [pack((n>>i)&1 for n in vectors) for i in range(width)]
    command,row,data=zip(*cases)
    src={n:pack(s==n for s in command) for n in ('dot','clear','write','stamp')}
    sy=[i%32 for i in range(nbits)]
    for n,words,w in (('row',row,5),('data',data,16),('sy',sy,5)):
        src.update({f'{n}{j}':i for j,i in enumerate(binary(words,w))})
    for j in range(4):
        for k in range(16):src[f's{j}_{k}']=sample()
    def evaluate(g,values):
        pred={n:args for ns,args,_,_ in g.gates for n in ns}
        for n in TopologicalSorter(pred).static_order():
            if n in pred:values[n]=ones^reduce(and_,(values[a] for a in pred[n]))
    bus={}
    for g in state['front']:
        v={n:src[n] for n in BUS if base(n)==g.y}
        evaluate(g,v)
        bus.update({n:v[q] for n,q in g.output.items()})
    assert set(bus)==set(VBUS)
    for r,g in enumerate(state['planes']):
        v=bus.copy()
        for k in range(16):v[f'q{k}']=sample()
        evaluate(g,v)
        dy=[pack(y+j==r for y in sy) for j in range(4)]
        selected=pack(i==r for i in row)
        hit=0
        for k in range(16):
            sp=sum(dy[j]&src[f's{j}_{k}'] for j in range(4))
            q=v[f'q{k}']
            line=selected&src['write']
            dot=selected&src['dot']&pack((d&15)==k for d in data)
            stay=q&~(line|dot|src['clear'])
            expect=stay|(dot&src['data4'])|(line&src[f'data{k}'])|(sp&src['stamp'])
            assert v[f'd:q{k}']==expect,(r,k,'next')
            assert v[f'led{k}']==sp|q,(r,k,'led')
            hit|=q&sp
        assert v['hit']==hit,(r,'collision')
    return nbits

def timing(f,state):
    from check4time import Plane
    from timing3 import trace_wire,delay
    from graphlib import TopologicalSorter
    from collections import defaultdict
    d=f.b
    stats=defaultdict(list)
    def calc(pl,times):
        pred={n:args for ns,args,_,_ in pl.g.gates for n in ns}
        for n in TopologicalSorter(pred).static_order():
            if n not in times:
                cand=defaultdict(list)
                for arg in pred[n]:
                    delta=pl.nand(n,arg)
                    for kind,t in times[arg].items():
                        cand[kind].append(t+delta)
                times[n]={k:max(v) for k,v in cand.items()}
        return times
    h={}
    for g in state['front']:
        pl=Plane(d,g)
        inp={n:{'sprite' if n.startswith('s') and n!='stamp' else 'cmd':delay(d[g.left+1,g.y,g.rows[n]])}
            for n in BUS if base(n)==g.y}
        vals=calc(pl,inp)
        for n,a in g.output.items():
            t=pl.row(a,g.right)
            ext=trace_wire(d,(g.right,g.y,VBUS[n]),lambda x:STRIP<=x<=ORIGIN-6)
            for p in state['planes']:
                v=ext[ORIGIN-6,p.y,VBUS[n]]
                h[p.y,n]={k:w+t+v+2 for k,w in vals[a].items()}
    ma,sl=[trace_wire(d,p,lambda x:x<=ORIGIN+3) for p in ROOTS]
    for g in state['planes']:
        pl=Plane(d,g,ORIGIN)
        vals={n:h[g.y,n] for n in VBUS}
        capture={}
        for n,pair in g.ffmap.items():
            def offset(point,bus):
                x,y,z=point
                x+=ORIGIN
                return bus[x-2,y-2,z-2]+delay(d[x-1,y-2,z-2])+delay(d[x,y-1,z-2])+delay(d[x,y,z-1])
            mt=offset(pair[0],ma)
            st=offset(pair[1],sl)
            capture[n]=mt
            vals[n]={'SL':st+2}
            stats['ma'].append(mt);stats['sl'].append(st)
            stats['ma-sl'].append(mt-st)
        calc(pl,vals)
        for n in g.ffmap:
            for kind,v in vals['d:'+n].items():
                stats[kind+' to MA'].append(v+pl.row('d:'+n,6)-capture[n])
        for k in range(16):
            n=f'led{k}'
            px=ORIGIN+RIGHT
            ext=trace_wire(d,(px,g.y,g.rows[n]),lambda x:x>=px)
            ps={(FACE-1,g.y+dy,Z0-8*k+dz) for dy in (-1,1) for dz in range(-2,3)}
            assert {q for q in ext if q[0]==FACE-1}==ps
            assert (GATHER,20,CZ) not in ext
            t=pl.row(n,RIGHT)+max(ext[p] for p in ps)+4
            for kind,v in vals[n].items():stats[kind+' to LED'].append(v+t)
        ext=trace_wire(d,(ORIGIN+RIGHT,g.y,OUTPUT),lambda x:x>=ORIGIN+RIGHT)
        t=pl.row('hit',RIGHT)+ext[GATHER,20,CZ]
        for kind,v in vals['hit'].items():stats[kind+' to HIT'].append(v+t)
    return {k:(min(v),max(v)) for k,v in stats.items()}

def reachability(f,state):
    """Fan-out check with dust attenuation. Only run on an isolated rack."""
    from collections import defaultdict
    from console4 import _walk
    from types import SimpleNamespace
    blocks=f.b
    # Treat each master repeater as a sink to break sequential feedback.
    # Its input stub can never conduct through to the preceding FF stage.
    blocked={(ORIGIN+x,y,z) for g in state['planes'] for (x,y,z),_ in g.ffmap.values()}
    class StopAtMaster:
        def __getitem__(self,p):
            return 'stop' if p in blocked else blocks[p]
        def get(self,p,default=''):
            return blocks.get(p,default)
    rack=SimpleNamespace(b=StopAtMaster())
    sinks=defaultdict(set)
    tests=[]
    roots=[set(),set()]
    for dx,grids in ((0,state['front']),(ORIGIN,state['planes'])):
        for g in grids:
            for ns,args,_,_ in g.gates:
                x=g.stations[ns[0]]+dx
                for a in args:
                    sinks[g,a].add((x,g.y,g.rows[a]+1))
                    tests.append(((x,g.y+3,g.rows[a]+2),[(g,n) for n in ns]))
            for n,ps in g.ffmap.items():
                for i,(x,y,z) in enumerate(ps):
                    roots[i].add((dx+x-1,y-2,z-2))
                (x,y,z),(a,b,c)=ps
                sinks[g,'d:'+n].add((dx+x,y,z))
                tests.append(((dx+a,b,c),[(g,n)]))
    for g in state['planes']:
        for k in range(16):
            sinks[g,f'led{k}'].update((FACE-1,g.y+dy,Z0-8*k+dz) for dy in (-1,1) for dz in range(-2,3))
        sinks[g,'hit'].add((GATHER,20,CZ))
    for g in state['front']:
        for n,p in PORTS.items():
            if p[1]==g.y:tests.append((p,[(g,n)]))
        for n,a in g.output.items():
            for other in state['planes']:
                sinks[g,a].update(sinks[other,n])
    for p,expected in zip(ROOTS,roots):
        sinks[p].update(expected)
        tests.append((p,[p]))
    all_sinks=set().union(*sinks.values())
    for start,keys in tests:
        expected=set().union(*(sinks[k] for k in keys))
        actual=_walk(rack,start).keys()&all_sinks
        assert expected==actual,(start,keys,list(expected-actual)[:8],list(actual-expected)[:8])
    return len(tests),len(all_sinks)

if __name__=='__main__':
    import sys
    state={}
    f=Fab()
    h=build(f,inspect=state)
    print(len(f.b), h['face'], h['hit'], flush=True)
    print(timing(f,state),flush=True)
    print('PASS',logic_test(state),'gate cases, 384 pixel checks per case')
    if '--wires' in sys.argv:
        print('PASS source/sink probes with attenuation',reachability(f,state))
