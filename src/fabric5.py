"""Assemble the extension on the stopped CPU in the isolated V5 build server."""
from fabric4 import checkworld,say,stripe,chain
from fab import xyz,dust,torch
from world5 import make, get, HOME
from game5 import Screen
from pathlib import Path
import gc,sys
def statebits(h,s):
    for n,pair in h['ctrl'].items():
        if n=='vis':bit=s.en
        elif n.startswith('pic'):bit=(s.p>>int(n[3:]))&1
        elif n.startswith('qx'):bit=(s.x>>int(n[2:]))&1
        elif n.startswith('qy'):bit=(s.y>>int(n[2:]))&1
        else:raise ValueError(n)
        for p in pair:yield p,bit
    for (x,r),pair in h['tiles']['ff'].items():
        for p in pair:yield p,(s.bg[r]>>x)&1
def seed(h,s=None):
    if s is None:s=Screen()
    cmds=[]
    for p,b in statebits(h,s):
        cmds.append('@put '+xyz(p)+' repeater[facing=east,delay=1,locked=true,powered='+('true' if b else 'false')+']')
    # Both capture repeaters in Pipe.ff carry data to the west.
    for p,b in statebits(h,s):
        cmds.append('@update '+xyz(p))
    return cmds+['@fast 3200']
def install(f,h):
    checkworld()
    say(['tick rate 3000','gamerule block_drops false',*stripe(f),'@sync 5000','@stats gc'],'chunks5')
    say(chain(('@quiet '+xyz(p)+' '+v for p,v in f.b.items()),['@stats']),'pose5')
    say(chain(('@refresh '+xyz(p) for p,v in f.b.items() if v==dust),
              ('@refresh '+xyz(p) for p in h['bridge']['refresh']),['@stats']),'wire5')
    def updates():
        for p,v in f.b.items():
            if v==torch or p in f.init or v.startswith(('redstone_block','lever','redstone_wall_torch','comparator')):
                yield '@update '+xyz(p)
        for (x,y,z),v in f.b.items():
            if v==torch:yield '@update '+xyz((x,y-1,z))
    say(chain(updates(),f.extra,['@fast 6800','@stats gc']),'power5')
    f.b.clear();gc.collect()
def reset(h):
    checkworld()
    say(seed(h)+['@stats','save-all flush'],'seed5')
if __name__=='__main__':
    if sys.argv[1:] == ['install']:
        f,h=make()
        install(f,h)
        reset(h)
    elif sys.argv[1:] == ['reset']: reset(get())
    else: raise SystemExit("Specify install or reset on the dedicated build server.")

