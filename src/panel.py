from control import *
def line(f,pts,color='yellow_concrete',interval=12,extra=(),delay=1):
    # 1-block staircases and bends with automatic repeaters, including the last mile.
    cells=[pts[0]];dir=['']
    for v in pts[1:]:
        a=tuple(i-j for i,j in zip(v,cells[-1]))
        n=max(map(abs,a))
        if not n:continue
        assert all(abs(k) in (0,n) for k in a),a
        dx,dy,dz=[k//n for k in a]
        d={(1,0):'e',(-1,0):'w',(0,1):'s',(0,-1):'n'}[dx,dz]
        for j in range(n):
            x,y,z=cells[-1];cells.append((x+dx,y+dy,z+dz));dir.append(d)
    can=set(j for j in range(1,len(cells)-1) if dir[j]==dir[j+1] and cells[j-1][1]==cells[j][1]==cells[j+1][1])
    assert set(extra)<=can, (set(extra)-can,pts)
    ex=set(extra);k=0
    while k<len(cells)-1:
        vv=sorted(v for v in ex if v>k)
        nxt=vv[0] if vv else len(cells)-1
        if nxt-k>interval:
            new=max((v for v in can if k<v<=k+interval),default=0)
            assert new,(pts,k,interval)
            ex.add(new);k=new
        else:k=nxt
    for j,v in enumerate(cells):f.wire(*v,rep(dir[j],delay) if j in ex else dust,color)
    return len(ex)*delay
def transform(f,part,dx,dz,mirror=False):
    for (x,y,z),s in part.b.items():
        if mirror:s=s.replace('north','TEMP').replace('south','north').replace('TEMP','south')
        if s!='smooth_stone' or (x+dx,y,dz-z if mirror else dz+z) not in f.b:f.put(x+dx,y,dz-z if mirror else dz+z,s)
segments=['abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg','abcefg','cdefg','adef','bcdeg','adefg','aefg']
def display(f,a):
    for i,g in enumerate(a[:8]):
        z=g.rows['video'];top=g.y
        spiral(f,R+4,top,z,4)
        for j in [1,2,3]:f.wire(R+j,top,z,rep('e') if j==2 else dust)
        line(f,[(R+6,4,z),(210,4,z)],extra=[2])
    lamps={}
    for high in (0,1):
        ff=Fab();g=Grid(ff,4,right=118,material='yellow_concrete')
        sign=1 if high else -1
        dz=16 if high else 12
        center=18 if high else 10
        for i in range(4):
            g.inp('n'+str(i if high else 3-i),4*i)
        seg='cfbedga' if high else 'becfdga'
        # Nearby side segments have their final bend nearest the screen.
        seg='cebfdag' if high else 'ecfbdag'
        for j in range(4):g.nand('t'+str(j),'n'+str(j),z=44+4*j)
        for j in range(16):g.nand('neq'+str(j),*[('t' if (j>>k)&1 else 'n')+str(k) for k in range(4)],z=60+4*j)
        for k,ch in enumerate(seg):
            n=g.nand(ch,*['neq'+str(j) for j,s in enumerate(segments) if ch in s],z=16+4*k)
            g.out(n,True)
        g.draw()
        transform(f,ff,216,dz,not high)
        for k,ch in enumerate(seg):
            z=dz+sign*(16+4*k)
            h={'a':18,'b':16,'c':12,'d':10,'e':12,'f':16,'g':14}[ch]
            dest=center+(2 if ch in 'fe' else -2 if ch in 'bc' else 0)
            bend=366 if (dest-center)*sign>0 else 361
            line(f,[(334,4,z),(336,4,z),(338+min(6,h-4)-2,min(10,h),z),(346,10,z),(336+h,h,z),(bend,h,z),(bend,h,dest),(370,h,dest)],extra=[1])
            f.wire(371,h,dest,rep('e'),'pearlescent_froglight')
            for j in [-1,0,1]:
                v=(372,h+(0 if ch in 'agd' else j),dest+(j if ch in 'agd' else 0))
                lamps[high,ch,j]=f.put(*v,'redstone_lamp')
    return lamps
def keyboard(f,a,val=5):
    switches=[]
    for i,g in enumerate(a[:8]):
        z=32+4*i;j=7+2*i
        f.rise(R,-4,z,g.y+4,d=-1,mat='cyan_stained_glass')
        # The least significant switch is on the right.
        x=225+6*i
        line(f,[(380,7,j),(378,7,j),(367,-4,j),(x,-4,j),(x,-4,z),(R,-4,z)],'cyan_concrete',interval=14,extra=[1])
        f.b[R+1,-4,z]=rep('w')
        f.put(381,7,j,'redstone_lamp')
        switches.append(f.put(381,8,j,'lever[face=floor,facing=east,powered='+str(bool(val>>i&1)).lower()+']'))
        f.init.add((381,7,j))
    return switches
if __name__=='__main__':
    from program import demo
    f,a,d,r,p=core(demo,8);display(f,a);keyboard(f,a);f.info()




