from oscillator import *
from program import *
def tickets(f):
    chunks={(x//16,z//16) for (x,y,z),s in f.b.items()}
    return ['@load %d %d %d %d'%(i*16,j*16,i*16,j*16) for i,j in sorted(chunks)]
def cold(a,p):
    # Set the initial state once during fabrication, with clocks inactive.
    c=[]
    for g,ns in [(p,keys('tmp',4)+keys('p',4))]+[(g,REG+MEM+['W']) for g in a]:
        for n in ns:
            if n not in g.pins:continue
            pt=xyz(g.pins[n]);v=rep('e')[:-1]+',locked=true,powered=false]'
            c+=['@put '+pt+' '+v,'@update '+pt]
    return c+['@wait 1600']
if __name__=='__main__':
    assert 'Silica32' in mc.state.read_text()
    f,a,d,r,p,lamps,kbd,panel=whole(demo)
    f.info()
    c=tickets(f);print(len(c),'chunks',flush=True)
    if 'create' in sys.argv:
        assert 'grass_block' in mc.run('@read 0 -45 0') and 'air' in mc.run('@read 381 8 28')
        print(batch(['tick rate 3000','gamerule block_drops false','gamerule random_tick_speed 0']+c+['@wait 80'],'chunks')[-300:],flush=True)
        f.build(1000,False,'create',False)
    if 'cold' in sys.argv:print(batch(['tick rate 3000']+cold(a,p),'cold'))

