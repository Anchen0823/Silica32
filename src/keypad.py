"""Hex front end with a pulsed four-lane shift register. Ports at x=8+4i."""
from fab import *
import json
_b='cyan_concrete';_o='orange_concrete';_d='polished_deepslate';_g='light_blue_stained_glass'
def _spine(f,x):
    # One-way descent, with direct taps per row.
    for k,y in enumerate(range(34,1,-8)):
        f.wire(x,y,-75,dust,_o)
        f.wire(x+1,y,-75,dust,_o)
        f.wire(x+1,y,-74,rep('n' if k%2 else 's'),_o)
        f.wire(x+1,y,-73,dust,_o)
        if y==2:break
        d=1 if k%2==0 else -1
        a=-74+d
        for j in range(1,8):f.wire(x+1+int(j%4 in (1,2)),y-j,a+d*int(j%4 in (2,3)),dust,_o)
    f.wire(x,1,-74,dust,_o);f.wire(x,0,-73,dust,_o)
    f.wire(x,0,-72,rep('s'),_o)
def _matrix(f,k):
    keys=[]
    for row in range(4):
        y=7+8*row;low=7+2*row
        for col in range(4):
            key=4*row+col
            z=-94+2*col;zz=-100+4*col
            f.put(-82,low,z,'waxed_cut_copper' if (row+col)%2 else 'polished_blackstone')
            keys.append(f.put(-83,low,z,'stone_button[face=wall,facing=west]'))
            f.wire(-81,low,z,rep('e'),_b)
            start=-80+2*(3-row)
            j=0
            for i in range(-80,-56):
                ascend=max(0,i-start)
                if ascend>=10:ascend-=min(3,ascend-9)
                h=low+min(6*row,ascend)
                q=rep('e') if i==start+11 or (row==1 and i==-78) or (row==0 and i==-72) or i==-58 else dust
                f.wire(i,h,z,q,_g if q==dust else _b)
            corner=-56+2*col
            for i in range(-56,corner+1):f.wire(i,y,z,dust,_b)
            for v in range(zz,z):f.wire(corner,y,v,dust,_b)
            for i in range(corner+1,-44):f.wire(i,y,zz,rep('e') if i in (-49,) else dust,_b)
            f.wire(-44,y,zz,rep('e'),_b)
            f.put(-43,y,zz,'smooth_quartz')
            f.put(-42,y,zz,'redstone_wall_torch[facing=east]')
            for i in range(-41,-15):f.wire(i,y,zz,rep('e') if i in (-31,-21) else dust,_b)
            for bit in range(5):
                x=-40+6*bit
                if bit==4 or key&(1<<bit):
                    f.wire(x,y,zz+1,rep('s'),_b)
                    f.put(x,y,zz+2,'smooth_quartz');f.put(x,y+1,zz+2,torch)
                    f.put(x,y+2,zz+2,'smooth_quartz')
        for bit in range(5):
            x=-40+6*bit
            for j in range(-98,-75):
                f.wire(x,y+3,j,rep('s') if j in (-89,-80,-76) else dust,_d)
    for x in range(-40,-15,6):_spine(f,x)
    k['keys']=keys
    k['encoded']=[(x,0,-72) for x in range(-40,-15,6)]
def _shift(f,k):
    memory=[];locks=[];outs=[]
    for bit in range(4):
        x=8+4*bit;z=-16-10*bit;col=-40+6*bit
        for j in range(-71,z+1):f.wire(col,0,j,rep('s') if (j+72)%12==0 and j<z else dust,_b)
        for i in range(col+1,x-1):
            f.wire(i,0,z,rep('e') if (i-col)%10==1 else dust,_b)
        for l in range(8):
            a=x+16*l
            memory.append(f.wire(a-1,0,z,rep('e'),'gold_block'))
            f.wire(a,0,z,dust,_b)
            locks.append(f.wire(a-1,0,z-1,rep('s'),_o))
            if l<7:
                for i in range(1,15):
                    f.wire(a+i,0,z,rep('e',4) if i==1 else rep('e',2) if i==3 else dust,_b)
            # upward bridge on independent z channels
            f.wire(a,0,z+1,rep('s'),_b)
            for j in range(z+2,1):
                y=min(j-z-2,3,max(0,-j-2))
                q=rep('s') if j in (-1,-8,-20,-30,-40) else dust
                f.wire(a,y,j,q,_g if q==dust and y==1 and j<-3 else _b)
            outs.append((a,0,0))
        for i in range(1,x+112):
            q=rep('e') if (i-x)%8==4 else dust
            f.wire(i,0,z-2,q,_o)
    k['bits']=sorted(memory,key=lambda q:q[0]);k['locks']=sorted(locks,key=lambda q:q[0]);k['outs']=sorted(outs)
def keypad(f):
    k={}
    _matrix(f,k);_shift(f,k);_clock(f,k);_clear(f,k);_display(f,k);_face(f,k)
    return k


def _clock(f,k):
    for z in range(-71,-17):
        y=max(-4,min(0,-66-z))
        q=rep('s') if z in (-69,-57,-47,-37,-27) else 'comparator[facing=north,mode=subtract]' if z==-67 else dust
        f.wire(-16,y,z,q,_o)
    f.wire(-17,0,-71,rep('w',2),_o)
    f.wire(-17,0,-67,rep('e',2),_o)
    for z in range(-71,-66):f.wire(-18,0,z,dust,_o)
    for j in range(4):
        z=-18-10*j
        for x in range(-15,-1):
            y=max(-4,min(0,x+10))
            q=rep('e') if x in [-15,-2] else dust
            f.wire(x,y,z,q,_o)
        f.put(-1,0,z,'smooth_quartz')
        f.put(0,0,z,'redstone_wall_torch[facing=east]')
    k['pulse']=(-16,0,-66)


def _clear(f,k):
    mat='magenta_concrete';z=-83
    f.put(-82,9,z,mat)
    k['clear']=f.put(-83,9,z,'oak_button[face=wall,facing=west]')
    for x in range(-81,-58):
        y=9-min(8,max(0,x+80))-min(5,max(0,x+69))
        f.wire(x,y,z,rep('e') if x in (-81,-70) else dust,mat)
    for zz in range(-95,-83):f.wire(-59,-4,zz,rep('n') if zz==-84 else dust,mat)
    for x in range(-58,-2):f.wire(x,-4,-95,rep('e') if x in (-58,-46,-34,-22,-10) else dust,mat)
    for zz in range(-94,-91):f.wire(-3,-4,zz,rep('s') if zz==-93 else dust,mat)
    for zz in range(-91,-65):
        d=zz+91
        f.wire(-3,-4,zz,dust if d%4==0 else rep('s',4),mat)
        if d%4==0:
            f.wire(-4,-4,zz,rep('w'),mat);f.wire(-5,-4,zz,dust,mat)
        f.wire(-6,-4,zz,rep('s') if d in (5,15,23) else dust,mat)
    for x in range(-7,-16,-1):
        y=-4+min(4,max(0,-x-10))
        f.wire(x,y,-66,rep('w') if x in (-9,-15) else dust,mat)


def _display(f,k):
    # Tap actual Q outputs. Glass on the rising side keeps the four levels separate.
    lamps=[]
    for i in range(32):
        x=8+4*i;col=i//4;bit=i%4
        z=-104-2*col;low=-32+bit*8;target=7+bit*2
        f.wire(x+1,3,-6,rep('e'),_d)
        t=x+2;h=3;j=-6
        f.wire(t,h,j,dust,_d)
        while h>low:
            for u in range(min(8,h-low)):
                j-=1;h-=1;f.wire(t,h,j,dust,_d)
            if h==low:break
            for u in range(3):
                j-=1;f.wire(t,h,j,rep('n') if u==1 else dust,_d)
        for zz in range(j-1,z-1,-1):f.wire(t,h,zz,rep('n') if (j-zz)%11==1 and zz!=z else dust,_d)
        for a in range(t-1,-15,-1):f.wire(a,h,z,rep('w') if ((t-a)%10==1 and a>-12) or a==-13 else dust,_d)
        a=-14
        while h<target:
            for u in range(min(8,target-h)):
                a-=1;h+=1;f.wire(a,h,z,dust,_g)
            if h==target:break
            for u in range(3):
                a-=1;f.wire(a,h,z,rep('w') if u==1 else dust,_g)
        for b in range(a-1,-82,-1):f.wire(b,h,z,rep('w') if (a-b)%11==1 or b==-81 else dust,_g)
        lamps.append(f.put(-82,h,z,'redstone_lamp'))
    k['lamps']=lamps


def _face(f,k):
    white='smooth_quartz';navy='gray_concrete';lamp='sea_lantern';copper='waxed_cut_copper';gold='ochre_froglight'
    def sign(z,y,lines,t='light_blue'):
        nbt=json.dumps((lines+['']*4)[:4],ensure_ascii=False)
        f.extra.append('setblock -83 '+str(y)+' '+str(z)+' dark_oak_wall_sign[facing=west]{is_waxed:1b,front_text:{has_glowing_text:1b,color:"'+t+'",messages:'+nbt+'}} replace')
    for z in range(-122,-68):
        for x in range(-97,-84):
            m='polished_andesite'
            if x in (-94,-85):m=_b if z%6 else lamp
            if x==-90:m=white
            if z in (-122,-69):m=_d
            if x==-85 and z==-91:m='gold_block'
            f.put(x,8,z,m)
        for x in [-84,-83]:f.put(x,6,z,_d if z%4 else lamp)
        for y in range(6,17):
            if (-82,y,z) in f.b:continue
            m=navy
            if -119<=z<=-103 and 7<=y<=14:m='black_concrete'
            if -95<=z<=-87 and 7<=y<=14:m=_b if z%2 else 'polished_deepslate'
            if y in (6,15):m=copper if z%4 else gold
            if y==16:m=white
            if z in (-122,-100,-96,-86,-80,-69):m=_d if y in (6,7,14,15) else lamp
            f.put(-82,y,z,m)
    f.put(-84,7,-91,'yellow_concrete')
    for pos in range(16):
        x,y,z=k['keys'][pos]
        sign(z,y+1,['', '◆  '+format(pos,'X')+'  ◆',str(pos) if pos>=10 else 'HEX'],'yellow' if pos>=10 else 'white')
    for pos in range(8):
        sign(-104-2*pos,14,['','第 '+str(8-pos)+' 位',str(4*pos+3)+' … '+str(4*pos)],'yellow')
    for b in range(4):
        for z in [-120,-102]:sign(z,7+b*2,['','+ '+str(1<<b),'权值'],'white')
    sign(-83,10,['清空','CLEAR','按后等 12 秒'],'pink')
    sign(-83,12,['清空输入','只影响缓冲区','已写入的指令','保持不变'],'white')
    sign(-98,10,['左边是缓冲区','每列一位','从上到下','8 4 2 1'],'yellow')
    sign(-98,12,['十六进制','亮灯权值相加','最右是最低位','输入向左移'],'white')
    sign(-78,11,['编程器','输入八位','十六进制数','从高位到低位'],'yellow')
    sign(-76,11,['输入示例','0 2 0 0','2 0 8 3','LW x1,32(x0)'],'white')
    sign(-74,11,['默认刻速','每键间隔','至少 3 秒','逐个按下'],'yellow')
    sign(-72,11,['最后一键后','等待 12 秒','再按写入','确认地址无误'],'lime')
    sign(-91,15,['键盘站位','脚下找金块','右键输入','0 至 F'],'yellow')
    k['stand']=(-84.5,9,-90.5)


