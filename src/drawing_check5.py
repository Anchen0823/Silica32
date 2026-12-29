"""Test actual gate inputs and state transitions of draw5 against the drawing ISA."""
from fab import Fab
from graphlib import TopologicalSorter
from game5 import Screen,KEYS
from draw5 import control,OUT,SP,EVENTS
import random
def inputs(s):
    return {'vis':s.en,**{k+str(j):(v>>j)&1 for k,v,b in (('qx',s.x,4),('qy',s.y,5),('pic',s.p,16)) for j in range(b)}}
def main(count=8192):
    rng=random.Random(563)
    g,h=control(Fab())
    G={ns[0]:args for ns,args,x,l in g.gates}
    order=[n for n in TopologicalSorter(G).static_order() if n in G]
    s=Screen()
    for i in range(count):
        key=EVENTS[i%len(EVENTS)] if i%10 else 'cpu'
        word=rng.randrange(1<<24)
        if i%4==0:s.x,s.y,s.p,s.en=i//4%16,i//64%32,rng.randrange(65536),rng.randrange(2)
        vals=inputs(s)
        vals.update({'key.'+k:int(k==key) for k in EVENTS})
        vals.update({'b'+str(j):word>>j&1 for j in range(24)})
        for n in order:vals[n]=1-int(all(vals[a] for a in G[n]))
        expected_op=word&7 if key=='cpu' else {'stamp':5,'clear':0}.get(key,None)
        for n,k in dict(clear=0,write=1,dot=2,stamp=5).items():assert vals[n]==(expected_op==k)
        for n,k,nb in [('row',word>>3,5),('data',word>>8,16),('p',s.p,16),('sx',s.x,4),('sy',s.y,5)]:
            assert sum(vals[n+str(j)]<<j for j in range(nb))==k&((1<<nb)-1)
        assert vals['en']==s.en
        s.send(word if key=='cpu' else 0 if key=='clear' else key)
        for n,b in inputs(s).items():assert vals['d:'+n]==b,(i,key,n,b,word)
    print('PASS',count,'event decoder and sprite updates,',len(g.gates),'gates')
if __name__=='__main__':main()
