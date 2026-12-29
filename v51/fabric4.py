from world4 import *
from fab import wipe
from itertools import chain
import pickle
def compact(f,h):
    # Persist only pin maps, never the millions of placed blocks.
    for g in list(h['g'].values())+h['a']:
        g.f=None
        if 'pos' in g.__dict__:del g.pos
    h.pop('imem4',None)
    with Path('qa/pins.pkl').open('wb') as stream:pickle.dump(h,stream)
def pinmap():
    with Path('qa/pins.pkl').open('rb') as stream:return pickle.load(stream)
def zeros(h):
    for ps in [*h['ff'].values(),*[tuple((DX+x,y,z) for x,y,z in pts) for g in h['a'] for pts in g.ffmap.values()]]:
        for p in ps:
            yield '@put '+xyz(p)+' '+rep('w')[:-1]+',locked=true,powered=false]'
            yield '@update '+xyz(p)
def clockcheck(h):
    return [read(pt) for pt in [*roots,*h['panel'].values()]]
def prepare(h,words=WORDS):
    return preset(h['locks'],words)+list(zeros(h))+['@fast 5300']
def checkworld():
    assert mc.running() and 'SilicaV51' in mc.state.read_text()
def stripe(f):
    d=defaultdict(set)
    for x,y,z in f.b:d[x//16].add(z//16)
    for a in sorted(d):
        b=None
        for z in sorted(d[a]):
            if b is None:b=z
            if z+1 not in d[a]:
                yield '@load %d %d %d %d'%(16*a,16*b,16*a,16*z);b=None
def say(c,n):
    print(time.strftime('%H:%M:%S'),n,'begin',flush=True)
    result=batch(c,n)
    print(time.strftime('%H:%M:%S'),n,result[-260:],flush=True)
def manufacture(f,h):
    checkworld()
    assert 'air' in mc.run('@read 381 8 28') and 'air' in mc.run('@read -79 -13 -150')
    say(['tick rate 3000','gamerule block_drops false','gamerule random_tick_speed 0']+list(stripe(f))+['@sync 5000','@stats gc'],'chunks4')
    say(wipe((-22,-54,-179),(139,-45,-59)),'trench4')
    say(chain(('@quiet '+xyz(p)+' '+v for p,v in f.b.items()),['@stats']),'pose4')
    say(chain(('@refresh '+xyz(p) for p,v in f.b.items() if v==dust),['@stats']),'wire4')
    def updates():
        for p,v in f.b.items():
            if v==torch or p in f.init or v.startswith(('redstone_block','lever','redstone_wall_torch')):
                yield '@update '+xyz(p)
        for (x,y,z),v in f.b.items():
            if v==torch:yield '@update '+xyz((x,y-1,z))
    say(chain(updates(),f.extra,['@fast 5800','@stats gc']),'power4')
    f.b.clear();gc.collect()
    initialize(h)
def initialize(h):
    checkworld()
    say(['tick rate 3000',use(h['ctrl']['home']),use(h['k']['clear']),'@fast 520']+prepare(h)+clockcheck(h)+['setworldspawn -85 -11 -147 -90 4','@stats gc','save-all flush'],'boot4')
if __name__=='__main__':
    if 'init' in sys.argv:initialize(pinmap())
    else:
        f,h=build_all();compact(f,h)
        print('blocks',len(f.b),len(h['ff']),len(h['a']),flush=True)
        if 'build' in sys.argv:manufacture(f,h)
