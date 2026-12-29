"""Starport Crystals. Physical coprocessor built exclusively from NANDs and FFs.
One-hot X and Y are inverted on the default position so an all-zero
register file is a playable empty board. Rows and shape bits go bottom up.
"""
from net4 import Logic
from graphlib import TopologicalSorter
import json
from pathlib import Path
from program import ri,store,branch,load

KEYS=('left','right','turn','down','reset')
# The high bit of the numeric display is also the optional game heartbeat.
# Pause with zero input, count gravity commands modulo 128, strobe bit 7.
HEART=[load(1,32),branch(1,0,-1),ri(2,2,1),ri(2,2,127,7),ri(3,2,128,6),store(3,36),store(2,36),branch(0,0,-7)]+[0x13]*8
W,H=6,8
def board():
    c=Logic()
    for j,name in enumerate(KEYS):c.input(name,0,'L',-88+12*j)
    def port(n,i,z):
        l=c.layer(i)
        c.port(l.buffer(n),i,'R',z)
    def define(l,n,v):
        l.name(n,v)
        return n
    def reg(l,n,v):
        l.FF(n,l.buffer(v))
    l=c.layer(1)
    good=l.inv('reset')
    run=define(l,'run',l.And(l.inv('settle'),l.inv('over')))
    free=define(l,'free',l.And(good,run))
    for a,m,init in [('x',5,2),('y',7,6),('p',4,7)]:
        l=c.layer(dict(x=2,y=3,p=4)[a])
        q=[a+str(j) for j in range(m)]
        for j,n in enumerate(q):
            initial=(init>>j&1) if a=='p' else (j==init)
            define(l,n,l.inv('r'+n) if initial else 'r'+n)
            if a=='x':
                terms=[(n,l.inv('left'),l.inv('right'))]
                if j>0:terms.append((q[j-1],'right'))
                if j<m-1:terms.append((q[j+1],'left'))
                cand=l.dot(*terms)
            elif a=='y':
                cand=l.Mux('down',q[j+1],n) if j<m-1 else l.And(n,l.inv('down'))
            else:
                cand=l.Mux('turn',q[[1,3,0,2][j]],n)
            define(l,'next'+n,cand)
            # On lock, positions are reset. The next pattern is diagonal if
            # the piece that just locked was triangular, and vice versa.
            go=l.inv(cand) if initial else cand
            args=[('keep','r'+n),('move',go)]
            if a=='p' and j>0:args.append(('lock',l.inv('kind')))
            reg(l,'r'+n,l.dot(*args))
    l=c.layer(5)
    boundary=l.Or(l.And('left','x0'),l.And('right','x4'),l.And('down','y0'))
    collision=l.Or(boundary,*['bump'+str(i) for i in range(H)])
    define(l,'move',l.And(free,l.inv(collision)))
    define(l,'lock',l.And(free,'down',collision))
    define(l,'keep',l.And(good,l.inv('lock'),l.inv('move')))
    reg(l,'kind',l.And(good,l.X('kind','lock')))
    l=c.layer(6)
    full=l.Or(*['full'+str(j) for j in range(H)])
    clearing=define(l,'clear',l.And(good,'settle',full))
    obstruct=l.Or('spawn6','spawn7')
    reg(l,'over',l.And(good,l.Or('over',l.And('settle',l.inv(full),obstruct))))
    reg(l,'settle',l.Or('lock',clearing))
    # Carry toward higher rows only when the lowest completed row is removed.
    for j in range(4):
        q='score'+str(j)
        inc=l.And(clearing,*['score'+str(i) for i in range(j)])
        reg(l,q,l.And(good,l.X(q,inc)))
        port(q,7+j,40)
    port('settle',11,40);port('over',12,40)
    port(l.X('kind',run),13,40)
    for j in range(H):
        i=7+j;l=c.layer(i)
        below=l.Or(*['full'+str(k) for k in range(j+1)])
        shift=l.And('settle',below)
        stay=l.And(good,l.inv(shift))
        define(l,'full'+str(j),l.And(*[f'b{j}_{x}' for x in range(W)]))
        tests=[]
        atspawn=[]
        def layer(prefix):
            # Generate the two translated pattern rows once per screen row.
            bits=[]
            for dx in range(2):
                terms=[]
                for dy in range(2):
                    if not (0<=j-dy<7):continue
                    terms.append((prefix+'y'+str(j-dy),prefix+'p'+str(dx+2*dy)))
                bits.append(l.dot(*terms))
            def bit(x):
                return l.dot(*[(bits[dx],prefix+'x'+str(x-dx)) for dx in range(2) if 0<=x-dx<5])
            return bit
        mask,trymask=layer(''),layer('next')
        for x in range(W):
            q=f'b{j}_{x}'
            pix=mask(x)
            tests.append((trymask(x),q))
            if j>=6 and x in (2,3):atspawn.append((pix,q))
            terms=[(q,stay),(pix,'lock')]
            if j<7:terms.append((f'b{j+1}_{x}',shift,good))
            reg(l,q,l.dot(*terms))
            port(l.Or(q,l.And(pix,run)),i,20-8*x)
        define(l,'bump'+str(j),l.dot(*tests))
        if atspawn:define(l,'spawn'+str(j),l.dot(*atspawn))
    c.finalize()
    c.planes=list(range(15))
    assert len(set(c.ff.values()))==len(c.ff)
    return c

def placement():
    import floor4
    c=board()
    floor4.ZLO,floor4.ZHI=-724,752
    floor4.RANGE=set(range(-724,752,4))-floor4.ban
    row,side=floor4.place(c)
    stations=floor4.cols(c,row,side)
    assert max(stations.values())<=436
    return c,row,side,stations

def plan():
    return board(),*json.loads(Path('qa/game-layout.json').read_text())
class Game:
    def __init__(self):
        self.c=board()
        self.order=[n for n in TopologicalSorter(self.c.gates).static_order() if n in self.c.gates]
        self.q=dict.fromkeys(self.c.ff,0)
    def signals(self,op=''):
        v=self.q.copy()
        v.update({k:int(k==op) for k in KEYS})
        for n in self.order:v[n]=int(not all(v[a] for a in self.c.gates[n]))
        v.update({n:v[self.c.key(n)] for n in self.c.alias})
        return v
    def state(self):
        v=self.signals()
        bits=lambda base,width:sum(v[base+str(i)]<<i for i in range(width))
        return dict(rows=[bits('b'+str(i)+'_',6) for i in range(8)],x=bits('x',5).bit_length()-1,
           y=bits('y',7).bit_length()-1,p=bits('p',4),score=bits('score',4),kind=v['kind'],
           phase='settle' if v['settle'] else 'over' if v['over'] else 'play')
    def step(self,k):
        assert k in KEYS
        v=self.signals(k)
        self.q={n:v[gate] for n,gate in self.c.ff.items()}

if __name__=='__main__':
    g=Game()
    g.c.stats()
    print(g.state())
    for a in ['left','left']+['down']*8:
        g.step(a);print(g.state())
    c,*spec=placement()
    print('extents',min(spec[0].values()),max(spec[0].values()),max(spec[-1].values()))
    Path('qa/game-layout.json').write_text(json.dumps(spec))
