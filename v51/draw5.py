"""State and command decoder for the display. All state is in paired locked repeaters."""
from pipeline import Pipe
from fab import Grid,Fab
from game5 import KEYS,P,X,Y
from sprite5 import BUS as SP
from graphlib import TopologicalSorter
from timing3 import Timing,delay
import sys
EVENTS=KEYS+('clear','cpu')
KEYPORT={n:-208+12*j for j,n in enumerate(EVENTS)}
CMD=208
OUT={f'data{j}':24+4*j for j in range(16)}
OUT.update({f'row{j}':4*j for j in range(5)})
OUT.update({f'sy{j}':112+4*j for j in range(5)})
OUT.update(write=92,clear=96,dot=100,stamp=104)
RIGHT=318
class Draw(Pipe):
    plan=Grid.plan

def control(f):
    g=Draw(f,20,'cyan_concrete',RIGHT)
    g.pre.update(SP);g.pre.update(OUT)
    for n,z in KEYPORT.items():g.inp('key.'+n,z)
    for j in range(24):g.inp('b%d'%j,CMD+j*4)
    N,A,I=g.N,g.A,g.inv
    def OR(n,*a,t=140):return N(n,*(I(s,t) for s in a),t=t)
    def simple(n,u,t):return N(n,I(u,t))
    def op(j):return 'op%d'%j
    for j in range(8):
        A(op(j),'key.cpu',*['b%d'%k if j>>k&1 else I('b%d'%k,204) for k in range(3)],t=160+j*4)
    OR('clear','key.clear',op(0))
    OR('stamp','key.stamp',op(5))
    simple('write',op(1),152);simple('dot',op(2),148)
    for j in range(5):simple('row%d'%j,'b%d'%(3+j),132+j*4)
    for j in range(16):simple('data%d'%j,'b%d'%(8+j),184+j*4)
    home=OR('home','key.home',op(7),t=-88)
    pose=op(3);pattern=op(4);rotate='key.turn'
    show=OR('show',pose,pattern,home,t=-140)
    g.ff('vis',I(show,-132),N('was','vis',I(op(6),-144),t=-160),t=-236)
    simple('en','vis',-256)
    for axis,n,inc,dec,pos,start in [('x',4,'right','left',X,3),('y',5,'up','down',Y,7)]:
        t=-288 if axis=='x' else 600
        q=['q'+axis+str(j) for j in range(n)]
        hi=A('edge'+axis,q[3],q[2],t=t) if n==4 else A('edge'+axis,q[4],OR('endY',q[3],q[2],t=t),t=t)
        plus=A('inc'+axis,'key.'+inc,I(hi,t),t=t)
        minus=A('dec'+axis,'key.'+dec,OR('nz'+axis,*q,t=t),t=t)
        hold=N('dis'+axis,I(home,t),I(pose,t),t=t)
        for j,v in enumerate(q):
            u=axis+str(j);center=t+(36 if axis=="x" else -40)*j
            flip=N('tog'+u,N('up'+u,plus,*q[:j],t=center),N('dn'+u,minus,*(I(s,center) for s in q[:j]),t=center),t=center)
            tick=g.X('next'+u,v,flip,t=center)
            args=[N('go'+u,tick,I(hold,t),t=center),N('init'+u,pose,'b%d'%(start+j),t=center)]
            if pos>>j&1:args.append(I(home,t))
            g.ff(v,*args,t=center)
            simple('s'+u,v,center)
    keep=A('same',I(home,-152),I(rotate,-164),I(pattern,-168),t=-180)
    for j in range(16):
        a='pic%d'%j;center=-592+24*j
        prev=(3-j//4)+4*(j%4)
        args=[N('same%d'%j,a,keep,t=center),N('clockwise%d'%j,'pic%d'%prev,rotate,t=center),N('new%d'%j,pattern,'b%d'%(3+j),t=center)]
        if P>>j&1:args.append(I(home,-184))
        g.ff(a,*args,t=center)
        simple('p%d'%j,a,center)
    assert not g.pre
    h={n:g.out(n,True) for n in {**SP,**OUT}}
    g.buses();g.draw()
    return g,h

def budget(f,g,h):
    tm=Timing.__new__(Timing);tm.f=f
    graph={ns[0]:args for ns,args,x,k in g.gates}
    arr={}
    for n in TopologicalSorter(graph).static_order():
        arr[n]=max((arr[a]+tm.nand(g,n,a) for a in graph.get(n,())),default=4)
    for lst in [h.keys()&SP.keys(),h.keys()&OUT.keys(),['d:'+n for n in g.ffmap]]:
        print('worst',max((arr[n]+tm.row(g,n,8 if n.startswith('d:') else RIGHT),n) for n in lst))
if __name__=='__main__':
    f=Fab();g,h=control(f)
    print('gates',len(g.gates),'right',max(g.cols),min(g.rows.values()),max(g.rows.values()))
    f.info();budget(f,g,h)
