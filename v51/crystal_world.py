"""Separate plug-in board. The compact host does not contain the game hardware."""
import crystal,crystal_cabinet,crystal_clock
from fabric4 import *
from studio import shift,blend
from fab import Fab,dust,torch,rep,xyz,blockval
from console4 import _walk
import routes4,json
from world5 import get
ORIGIN=(1100,64,900)
TAP=(1139,116,28)  # active-low upper bit of m8 after the register, before display
def strobe(f):
    # Isolated receiver: supporting power to a standing torch decodes m8 bit 7.
    f.wire(1139,116,29,rep('s'),'purple_concrete')
    f.put(1139,116,30,'smooth_quartz')
    f.put(1139,117,30,torch)
    line(f,[(1139,117,31),(1139,117,36),(1139,120,39),(1139,120,44),(1154,120,44),(1154,120,95)],'purple_concrete',12,[1,4,10])
    spiral(f,1154,120,95,8,'purple_concrete')
    line(f,[(1156,8,96),(1156,8,848),(1160,8,848)],'purple_concrete',12,[1])
    # Rising edge pulse. The comparator subtracts a copy delayed by 22 ticks.
    def w(i,j=0,b=dust):f.wire(1164+i,8,848+j,b,'purple_concrete')
    w(-3,0,rep('e'));w(-2);w(-1)
    w(0,0,'comparator[facing=west,mode=subtract]')
    w(-4,1,rep('s',4));w(-4,2)
    for x in range(-4,1):w(x,3,rep('e',4) if x==-2 else dust)
    w(0,2);w(0,1,rep('n',4))
    line(f,[(1165,8,848),shift(crystal_clock.CPU,ORIGIN)],'purple_concrete',12,[1,14])
    trace=_walk(f,(1139,117,31))
    assert trace[1164,8,849]-trace[1163,8,848]==22
    return trace[1163,8,848]+2+_walk(f,(1165,8,848))[1180,8,848]+4
def build():
    f=Fab()
    h=routes4.control(f,crystal.plan())
    clocks(f,ctrlroots,Y(max(h['g']))+36)
    held={p:f.b[p] for p in f.b if p in ctrlroots}
    assert len(held)==2
    # The board already supplies the supports under the shared dust pads.
    fixture=Fab()
    clock=crystal_clock.build(fixture)
    desk=crystal_cabinet.build(fixture)
    for p in [*ctrlroots,*clock['inputs'].values()]:
        assert f.b[p]==fixture.b[p]==dust
        x,y,z=p
        fixture.b.pop((x,y-1,z),None)
    blend(f,fixture,(0,0,0))
    ff={k:list(v) for k,v in h['ff'].items()}
    data=shift(dict(desk=desk,clock=clock,ff=ff),ORIGIN)
    x,y,z,yaw,pitch=desk['spawn']
    # Floating point coordinates are not transformed by studio.shift.
    data['desk']['spawn']=(x+ORIGIN[0],y+ORIGIN[1],z+ORIGIN[2],yaw,pitch)
    sf=Fab()
    blend(sf,f,ORIGIN)
    del f,h
    data['lead']=strobe(sf)
    print('game geometry',len(sf.b),ext(sf.b),'strobe',data['lead'],'spawn',data['desk']['spawn'],flush=True)
    print('clock',data['clock']['timing'],flush=True)
    return sf,data
def pins():return pickle.loads(Path('qa/arcade.pkl').read_bytes())
def checkarcade():
    assert mc.running() and json.loads(mc.state.read_text())['name']=='SilicaV51Arcade'
def install():
    checkarcade()
    f,h=build()
    Path('qa/arcade.pkl').write_bytes(pickle.dumps(h))
    say(['tick rate 3000','gamerule block_drops false',*stripe(f),'@sync 5000','@stats gc'],'load_game')
    # Inspect every block where the new device could approach existing wiring.
    narrow={p for p in f.b if p[0]<1348 and p[2]<232}
    around=set(narrow)
    for x,y,z in narrow:
        for dx,dz in ((1,0),(-1,0),(0,1),(0,-1)):
            for dy in (-1,0,1):around.add((x+dx,y+dy,z+dz))
    check=batch([read(p) for p in sorted(around)],'tap_survey')
    actual=next(iter(parse(check).values()))
    overlaps=[(p,actual[p]) for p in narrow if actual[p]!='air']
    print('at tap',actual[TAP],len(narrow),'extension overlap',len(overlaps),overlaps[:3],flush=True)
    assert not overlaps and actual[TAP].startswith(dust)
    say(chain(('@quiet '+xyz(p)+' '+v for p,v in f.b.items()),['@stats']),'pose_game')
    say(chain(('@refresh '+xyz(p) for p,v in f.b.items() if v==dust),['@refresh '+xyz(TAP),'@stats']),'wire_game')
    def wake():
        for p,v in f.b.items():
            if v==torch or p in f.init or v.startswith(('redstone_block','lever','redstone_wall_torch','comparator')):
                yield '@update '+xyz(p)
        for (x,y,z),v in f.b.items():
            if v==torch:yield '@update '+xyz((x,y-1,z))
    say(chain(wake(),f.extra,['@update '+xyz(TAP),'@fast 6200','@stats gc']),'power_game')
    say([use(h['desk']['buttons']['reset']),'@fast 3400','save-all flush'],'init_game')
if __name__=='__main__':
    if sys.argv[1:]==['install']:install()
    else:build()
