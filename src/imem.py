"""32 x 16 dual-port program store. Each bit has one locked repeater.
Fetch port drives the v1 decoder with no additional delay. Readback taps Q.
All coordinates in this file are absolute."""
from oscillator import *
from program import demo
Y=ROM
def axis(f,x,z,y,d,n,spacing=12,first=1,material='lime_concrete',last=False):
    for t in range(n):
        u=x+t*((d=='e')-(d=='w'));v=z+t*((d=='s')-(d=='n'))
        s=rep(d) if (t-first)%spacing==0 and t>=first and t<n-1 or (last and t==n-2) else dust
        f.wire(u,y,v,s,material)
def make(f,g,count=32,rows=16):
    locks={};out={}
    # Original apertures are now fed from the latch instead of a mechanical switch.
    for i in range(count):
        x=8+4*i
        for j in range(rows):
            z=wordrow(j)
            del f.b[g.levers[j,i]]
            # Data tap. Four inverters raise data through the clock layer.
            f.wire(x+3,Y-10,z,rep('w'),'blue_concrete')
            for t in (-10,-8,-6,-4,-2):
                f.put(x+2,Y+t,z,'smooth_quartz')
                if t<-2:f.put(x+2,Y+t+1,z,torch)
            f.wire(x,Y-4,z,rep('s'),'orange_concrete')
            f.put(x,Y-4,z+1,'orange_concrete');f.put(x,Y-3,z+1,torch)
            f.put(x,Y-2,z+1,'orange_concrete')
            f.wire(x+1,Y-2,z+1,rep('e'),'orange_concrete')
            locks[j,i]=f.wire(x+2,Y-2,z+1,rep('s'),'gold_block')
            # Q and two independent output enables.
            for t in (-2,0,2,4,6,8):
                f.put(x+2,Y+t,z+2,'smooth_quartz')
                if t<8:f.put(x+2,Y+t+1,z+2,torch)
            f.wire(x+1,Y,z+2,rep('w'),'waxed_cut_copper')
            f.wire(x+1,Y+8,z+2,rep('w'),'polished_andesite')
            f.wire(x,Y+8,z+1,rep('s'),'polished_andesite')
            f.put(x,Y+8,z+2,'smooth_quartz');f.put(x,Y+9,z+2,torch)
            f.put(x,Y+10,z+2,'calcite')
        out[i]=(x,Y+11,62)
        axis(f,x,wordrow(rows-1)+2,Y+11,'n',wordrow(rows-1)+2-62+1,12,3,'cyan_concrete',True)
        axis(f,x+4,62,Y-10,'s',wordrow(rows-1)-62+1,12,1,'light_blue_concrete')
    for j in range(rows):
        z=wordrow(j)
        # Write strobes approach the gate plane offset by one.
        line(f,[(-32,Y-4,z),(-27,Y-4,z),(-27,Y-4,z+1),(1,Y-4,z+1),(1,Y-4,z-1),(6,Y-4,z-1)],'orange_concrete',12,[1,16,28,35])
        for i in (-8,-7,-6):f.b[i,Y-4,z+1]=rep('e')
        for x in range(7,8+count*4):
            f.wire(x,Y-4,z-1,rep('e') if x%4==2 else dust,'orange_concrete')
        # Programmer read-select is active high at the header, low in the matrix.
        axis(f,-32,z,Y+8,'e',24,11,1,'purple_concrete',True)
        f.wire(-8,Y+8,z,rep('e'),'purple_concrete')
        f.put(-7,Y+8,z,'purple_concrete')
        f.put(-6,Y+8,z,'redstone_wall_torch[facing=east]')
        axis(f,-5,z,Y+8,'e',5+8+4*count,12,2,'purple_concrete')
    return locks,out
def preset(locks,words):
    cmds=[]
    for (j,i),pt in locks.items():
        v=rep('s')[:-1]+',locked=true,powered='+str(bool(words[j]>>i&1)).lower()+']'
        cmds.extend(['@put '+xyz(pt)+' '+v,'@update '+xyz(pt)])
    return cmds
def raw():
    f=Fab();r=rom(f,demo);locks,out=make(f,r)
    return f,r,locks,out
if __name__=='__main__':
    f,r,locks,out=raw();f.info()


