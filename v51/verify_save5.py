"""Compare saved chunks directly to the checkout5 server readback, including after reloading a preview world."""
import argparse, json, zlib, re
from pathlib import Path
from collections import defaultdict
from runtime import mc

def field(b):
    name = (b if isinstance(b,str) else b.get('id',b.get(''))).split(':')[-1]
    pairs = sorted(b.get('properties',{}).items()) if isinstance(b,dict) else []
    # Java stores the default unlit lamp as an id without a properties compound.
    if name == 'redstone_lamp' and not pairs:pairs=[('lit','false')]
    return (name, pairs)

def expected(path):
    rows={}
    for line in path.read_text(encoding='utf8').splitlines():
        if not line.startswith('BLOCK '):continue
        _, t,x,y,z,block=line.split()
        rows[(int(x),int(y),int(z))]=(block.split('[')[0], sorted(re.findall(r'([a-z_]+)=([a-z0-9_]+)',block)))
    assert len(rows)>18000
    return rows

def export(path, rows):
    # Only sampled coordinates and their expected vanilla block states.
    palette=[]
    points=[]
    for p,(name,props) in sorted(rows.items()):
        state=[name, dict(props)]
        if state not in palette:
            palette.append(state)
        points.append([*p,palette.index(state)])
    data=dict(states=palette,points=points)
    path.write_text(json.dumps(data,separators=(',',':'))+'\n',encoding='utf8')
    assert snapshot(path)==rows

def snapshot(path):
    data=json.loads(path.read_text(encoding='utf8'))
    pal=[(name,sorted(props.items())) for name,props in data['states']]
    ref={(x,y,z):pal[i] for x,y,z,i in data['points']}
    assert len(ref)==len(data['points']) and len(ref)>18000
    return ref

def actual(world,ref):
    regions=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    for x,y,z in ref:
        regions[x//512,z//512][x//16,z//16][y//16].append((x,y,z))
    for (rx,rz),chunks in regions.items():
        contents=(world/'dimensions/minecraft/overworld/region'/f'r.{rx}.{rz}.mca').read_bytes()
        for (cx,cz),points in chunks.items():
            off=4*(cx%32+32*(cz%32))
            pos=int.from_bytes(contents[off:off+3],'big')*4096
            assert pos and contents[pos+4]==2
            length=int.from_bytes(contents[pos:pos+4],'big')
            chunk=mc.nbt_read.parse(zlib.decompress(contents[pos+5:pos+4+length]))
            assert chunk['xPos']==cx and chunk['zPos']==cz
            sections={s['Y']:s['block_states'] for s in chunk['sections'] if 'block_states' in s}
            for sy,ps in points.items():
                sec=sections[sy]
                pal=[field(b) for b in sec['palette']]
                width=max(4,(len(pal)-1).bit_length())
                n=64//width
                for x,y,z in ps:
                    i=(x%16)+16*(z%16)+256*(y%16)
                    j=(sec['data'][i//n]>>(i%n*width))&((1<<width)-1) if len(pal)>1 else 0
                    yield (x,y,z),pal[j]

if __name__=='__main__':
    if not __debug__:raise SystemExit('Run without -O to enable verification.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('world',type=Path,nargs='+')
    source=parser.add_mutually_exclusive_group()
    source.add_argument('--snapshot',type=Path,help='Use the public cold-state reference')
    source.add_argument('--log',type=Path,default=Path('qa/checkout5.log'))
    parser.add_argument('--export',type=Path,help='Export only coordinates and states to JSON')
    a=parser.parse_args()
    ref=snapshot(a.snapshot) if a.snapshot else expected(a.log)
    if a.export:export(a.export,ref)
    for w in a.world:
        saved=dict(actual(w,ref))
        diffs=[(p,ref[p],saved.get(p)) for p in ref if ref[p]!=saved.get(p)]
        print(w,len(ref),'blocks,',len(diffs),'mismatches',flush=True)
        assert not diffs,diffs[:4]
