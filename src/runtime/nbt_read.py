"""Small read-only NBT reader for the world and structure audits. Never serializes."""
import gzip,io,struct,json
from pathlib import Path
class Reader:
    def __init__(self,data):
        if data.startswith(b'\x1f\x8b'):data=gzip.decompress(data)
        self.f=io.BytesIO(data)
    def scalar(self,fmt):
        return struct.unpack('>'+fmt,self.f.read(struct.calcsize('>'+fmt)))[0]
    def string(self):
        return self.f.read(self.scalar('H')).replace(b'\xc0\x80',b'\0').decode('utf-8','surrogatepass')
    def val(self,t):
        if 1<=t<=6:return self.scalar('bhiqfd'[t-1])
        if t==7:return self.f.read(self.scalar('i'))
        if t==8:return self.string()
        if t==9:
            sub=self.scalar('B')
            return [self.val(sub) for i in range(self.scalar('i'))]
        if t==10:
            x={}
            while sub:=self.scalar('B'):
                k=self.string()
                x[k]=self.val(sub)
            return x
        if t in (11,12):
            n=self.scalar('i')
            return struct.unpack('>'+str(n)+('i' if t==11 else 'q'),self.f.read(n*(4 if t==11 else 8)))
        raise ValueError((t,self.f.tell()))
    def run(self):
        t=self.scalar('B');name=self.string();value=self.val(t)
        assert not self.f.read()
        return value
def parse(data):return Reader(data).run()
def read(p):return parse(Path(p).read_bytes())
def locate(d,key):
    if isinstance(d,dict):
        if key in d:yield d[key]
        for v in d.values():yield from locate(v,key)
    elif isinstance(d,list):
        for v in d:yield from locate(v,key)
def world(w):
    w=Path(w)
    data=read(w/'level.dat')['Data']
    gen=read(w/'data/minecraft/world_gen_settings.dat') if (w/'data/minecraft/world_gen_settings.dat').exists() else data
    info={k:data[k] for k in ('DataVersion','Version','hardcore','difficulty_settings','GameType','Difficulty','allowCommands','enabled_features','DataPacks','LevelName','Time','SpawnX','SpawnY','SpawnZ','spawn') if k in data}
    info.update({k:next(locate(gen,k),None) for k in ('seed','bonus_chest','generate_structures')})
    return info
if __name__=='__main__':
    import sys
    for path in sys.argv[1:]:
        p=Path(path)
        print(json.dumps(world(p) if p.is_dir() else read(p),ensure_ascii=True,indent=1,default=str)[:4000])
