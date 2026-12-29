from build import *
violet='magenta_concrete'
def upgrades(f,p):
    f2=Fab()
    for i in range(4):
        n='p'+str(i);start=max(p.loads[n]);z=p.rows[n]
        dz=26+4*i
        x=218+12*i
        line(f2,[(start,-36,z),(x,-36,z),(x,-36,dz),(370,-36,dz)],'cyan_concrete',extra=[1,x-start+z-dz+370-x-1])
        for k in [(start,-36,z),(start,-37,z)]:del f2.b[k]
        f2.rise(370,-36,dz,48)
        for y in [-2,-1]:f2.b[371,y,dz]=f2.b.pop((370,y,dz-1))

        f2.wire(371,12,dz,rep('e'),'cyan_concrete')
        for q in [-1,0,1]:f2.put(372,12+q,dz,'redstone_lamp')
    # Drive inhibits writes independently from normal RAM write strobes.
    f2.put(381,7,40,'redstone_lamp');f2.put(381,8,40,'lever[face=floor,facing=east]')
    pts=[(380,7,40),(378,7,40),(369,-2,40),(365,-2,40),(356,-11,40),(352,-11,40),(343,-20,40),(339,-20,40),(331,-28,40),(42,-28,40),(42,-28,68),(-12,-28,68)]
    line(f2,pts,violet,14,[1,419])
    f2.rise(-12,-28,68,32,1,'purple_stained_glass')
    for z in range(69,101):f2.wire(-12,4,z,rep('s') if z in [69,80,85,94] else dust,violet)
    for z in range(88,101,4):
        for x in range(-11,-6):f2.wire(x,4,z,rep('e') if x in (-11,-7) else dust,violet)
    for pos,s in f2.b.items():assert pos not in f.b,(pos,s,f.b[pos])
    return f2
pcled=[(372,12,26+4*i) for i in range(4)]
protect=(381,8,40)
if __name__=='__main__':
    f,a,d,r,p,lamps,kbd,panel=whole(demo)
    v=upgrades(f,p);v.info()
    if 'build' in sys.argv:
        print(batch(tickets(v)+['@wait 60'],'morechunks')[-200:])
        v.build(220,False,'more',False)
        print(batch(['tick rate 2500','save-all flush'],'save'))





