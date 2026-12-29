"""A bench test of the GPU command port alone. Test fixtures drive the locked bus;
the independent CPU integration tests live in accept5.py.
"""
from accept5 import checkworld,batch,seed,get,Screen,cleanbridge,sample,xyz,read,parse

def drive(h,word):
    cmds=[]
    for j,p in enumerate(h['bridge']['bits']):
        cmds.append('@put '+xyz(p)+' repeater[facing=west,locked=true,powered='+('true' if word>>j&1 else 'false')+']')
        cmds.append('@update '+xyz(p))
    # Temporary source one block above the request dust, away from the CPU.
    x,y,z=h['bridge']['pulse']
    src=xyz((x,y+1,z))
    return cmds+['@fast 38','@put '+src+' redstone_block','@fast 22','@put '+src+' air','@fast 3300']

def main():
    checkworld()
    h=get();d=Screen()
    x,y,z=h['bridge']['pulse']
    point=x,y+1,z
    test=batch([read(point)],'check_bench5')
    assert next(iter(parse(test).values()))[point]=='air'
    cmds=seed(h)
    for label,w in [('erase',0),('topline',0xa126<<8|23<<3|1),('pixel',1<<12|7<<8|12<<3|2),
                    ('pattern',0x137f<<3|4),('hide',6),('bottom',3),('stamp',5),('home',7),
                    ('unpixel',7<<8|12<<3|2)]:
        d.send(w)
        sample(h,'bus_'+label,cmds+drive(h,w),d,True)
        cmds=[]
    sample(h,'bench_reset5',cleanbridge(h)+seed(h),Screen(),True)
if __name__=='__main__':main()
