"""Readback wall, eight physical 7-segment decoders. Faces -Z.
Bits enter (8+4*i,0,0) from -Z, externally driven. Positive logic.
Output digit 0 = least significant nibble is at (57,9,5).
"""
from fab import Fab,Grid,dust,rep
from panel import line
GLYPHS=('abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg','abcefg','cdefg','adef','bcdeg','adefg','aefg')
def viewer(f):
    lamps={}
    entries=[(8+4*i,0,0) for i in range(32)]
    taps={}
    emit='yellow_concrete'
    origin=456
    right=122
    ff=Fab()
    def route(x,y,z,v):
        # Local grid x maps to +Z. Input pins remain at the far edge.
        depth=x+origin
        v=v.replace('west','@w').replace('east','@e').replace('north','west').replace('south','east').replace('@w','north').replace('@e','south')
        f.put(z,y,depth,v)
    for i in range(8):
        h=16+8*i
        side=1 if i<4 else -1
        rank=min(i,7-i)
        outz=(-60 if side==1 else 200)+side*28*rank
        letters='cebfagd' if side==1 else 'ecfbagd'
        xx=[8+16*i+4*k for k in range(4)]
        zz=[outz+side*4*k for k in range(7)]
        free=set(range(-60,201,4))-set(xx+zz)
        def alloc(z):
            u=min(free,key=lambda n:(abs(n-z),n));free.remove(u);return u
        g=Grid(ff,h,right=right,material=emit if i%2 else 'cyan_concrete')
        for j,x in enumerate(xx):
            ff.rise(right,0,x,h,d=-1)
            g.inp('q'+str(j),x,True)
            g.nand('n'+str(j),'q'+str(j),z=alloc(x))
        for j in range(16):
            g.nand('e'+str(j),*[('q' if j>>k&1 else 'n')+str(k) for k in range(4)],z=alloc((xx[2]+zz[3])//2))
        for ch,x in zip(letters,zz):
            g.nand(ch,*['e'+str(j) for j,s in enumerate(GLYPHS) if ch in s],z=x)
            g.out(ch)
            taps[i,ch]=(x,h,origin-6)
        g.draw()
        center=57+i*8
        for ch,x in zip(letters,zz):
            level={'a':13,'b':11,'c':7,'d':5,'e':7,'f':11,'g':9}[ch]
            dest=center+(2 if ch in 'fe' else -2 if ch in 'bc' else 0)
            second=int((dest-center)*side>0)
            bend=10+4*(rank*2+second)
            # Independent Y ramp, then order-preserving X fan-in by segment plane.
            pts=[(x,h,origin-7),(x,h,origin-10)]
            while pts[-1][1]>level:
                _,y,z=pts[-1]
                down=min(8,y-level)
                pts.extend([(x,y-down,z-down),(x,y-down,z-down-4)])
            pts.extend([(x,level,bend),(dest,level,bend),(dest,level,7)])
            line(f,pts,emit,12,[1])
            f.wire(dest,level,6,rep('n'),'smooth_quartz')
            for j in (-1,0,1):
                p=(dest+(j if ch in 'agd' else 0),level+(0 if ch in 'agd' else j),5)
                lamps[i,ch,j]=f.put(*p,'redstone_lamp')
    for (x,y,z),v in ff.b.items():route(x,y,z,v)
    for x,y,z in entries:
        line(f,[(x,0,1),(x,0,right+origin-1)],'light_blue_concrete',12,extra=[1])
        f.b[x,0,right+origin-1]=rep('s')
    return dict(lamps=lamps,inputs=entries,taps=taps)


