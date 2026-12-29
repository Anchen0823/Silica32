"""Starport: physical 6x8 display, scoreboard and five-key flight console.

Local coordinates. Only the incoming display pins and BUSY source are
supplied by the host. Run python -B crystal_cabinet.py for a dry check.
"""
from fab import Fab,rep,dust,xyz
from panel import line
from control import spiral
from scope4 import FONT, BLACK, SLATE, RIM, GRAY, SILVER, TEAL, OXIDE, COPPER, ICE, GOLD, MINT
from raster5 import _surface
import json

FACE=838
KEYS=('left','right','turn','down','reset')
Z=(11,9,7,5,1)
LABELS=('< 左移','右移 >','顺时针','下落','重新开始')
COLORS=('light_blue','light_blue','yellow','lime','pink')
MATS=(TEAL,TEAL,COPPER,OXIDE,'magenta_concrete')
FLAGS=('score0','score1','score2','score3','settle','over','next')
SOURCE=(880,-56,-20)
SPAWN=(902.5,46,8.5,90,-1)
TRAVEL=[
    ('CPU 主控','1328.5 7 28 90 10'),
    ('图形控制台','2277.5 150 -755.5 90 -1'),
    ('编程键盘','-85 -11 -147 -90 4'),
]
SIGN='dark_oak_wall_sign[facing=east]'
SWITCH='oak_button[face=wall,facing=east]'
LAMP='redstone_lamp'


def _wall(f):
    """Live lamp bank on the left, pixels on the right, Z decreases rightward."""
    lamps={(x,y):_surface(f,x,y,832,20+8*y,20-8*x) for y in range(8) for x in range(6)}
    flags={n:_surface(f,0,j,832,20+8*j,40) for j,n in enumerate(FLAGS)}
    # Light a thin registration tick at panel edges. Keep the gaps between
    # the 5x5 groups dark so that neighbouring pixels stay visibly distinct.
    cells={}
    for z in range(-30,63):
        for y in range(9,93):
            if 16<=y<80 and -24<=z<24:continue
            if 16<=y<72 and 36<=z<44:continue
            side=min(z+30,62-z);end=min(y-9,92-y)
            d=min(side,end,side+end-5)
            if d<0:continue
            mat=BLACK
            if not d:
                mat=RIM
                for dx in (1,2):
                    f.put(FACE+dx,y,z,OXIDE if dx==1 else RIM)
            elif d==1:mat=ICE if (z+y)%19 in (0,1) else TEAL
            elif d==2:mat=SLATE
            elif 16<=y<80:
                if z in (-25,24):mat=OXIDE
                elif z in (-26,25) and (y-20)%8==0:mat=GOLD if y in (20,76) else ICE
                elif z in (27,28,29,30,31,32):mat=RIM
                elif z in (33,34):mat=COPPER if 48<=y<72 else OXIDE
                elif z>=35:mat=SLATE if y<48 else RIM
                if 48<=y<72 and z in (35,44):mat=TEAL if y>=64 else COPPER
                if 16<=y<48 and z in (35,44):mat=TEAL
                if 35<=z<=57 and (y==72 or y==79):mat=OXIDE
                if z==30 and (y-16)%16==0:mat=GOLD
            elif 81<=y<=89:
                mat=TEAL if z>=33 else SLATE
                if 29<=z<=31:mat=COPPER
            elif y==14:mat=OXIDE if z<26 else COPPER
            cells[z,y]=mat

    def label(z,top,text,ink):
        for j,ch in enumerate(text):
            for i,num in enumerate(FONT[ch]):
                for bit in range(3):
                    if int(num)&(4>>bit):
                        p=(z-4*j-bit,top-i)
                        assert p in cells,p
                        cells[p]=ink
    def jewel(z,y):
        for j in range(-3,4):
            for i in range(-3,4):
                d=abs(i)+abs(j)
                if d<=3:cells[z+i,y+j]=GOLD if d==3 else ICE if d==0 else COPPER

    label(58,87,'06X08',MINT)
    jewel(20,85)
    label(13,87,'STARPORT',ICE)
    jewel(-22,85)
    label(56,78,'LINK',MINT)
    for j in range(4):
        label(53,22+8*j,str(1<<j),GOLD)
        for dz in range(4):cells[47+dz,20+8*j]=COPPER
    label(59,54,'SCAN',GOLD)
    label(59,62,'OVER','pink_concrete')
    label(59,70,'PAIR',MINT)
    for z in range(20,-21,-8):
        cells[z,13]=GOLD if z in (20,-20) else ICE
    for (z,y),mat in cells.items():
        f.put(FACE,y,z,mat)
    return lamps,flags


def _key(f,j):
    """Fan out under the sight line, then descend on independent spirals."""
    z=Z[j];end=-88+12*j;turn=873+2*j;mat=MATS[j]
    route=[(898,45,z),(897,45,z),(892,40,z),(889,40,z),
           (881,32,z),(turn,32,z),(turn,32,end),(894,32,end)]
    length=898-turn+z-end+894-turn
    line(f,route,mat,12,[length-1])
    head=(898,45,z)
    f.b[head]=rep('w')
    spiral(f,894,32,end,-56,mat)
    line(f,[(894,-56,end),(880,-56,end)],mat,12,[1,13])
    return head,(880,-56,end),[(turn,32,k) for k in range(z-2,end+1,-1)]


def _controls(f):
    from console4 import _walk
    keys={}
    traces=[]
    for j,n in enumerate(KEYS):
        keys[n]=f.put(900,45,Z[j],SWITCH)
        traces.append(_key(f,j))
    # Delay-match the five buttons at the host interface. Use only existing
    # repeaters in the straight northbound segments, away from the turns.
    delays=[_walk(f,src)[dest] for src,dest,_ in traces]
    for (src,dest,line_z),dt in zip(traces,delays):
        rest=(max(delays)-dt)//2
        for p in line_z:
            if not rest:break
            if f.b[p]==rep('n'):
                add=min(3,rest)
                f.b[p]=rep('n',1+add)
                rest-=add
        assert rest==0,rest
    return keys


def _busy(f):
    # BUSY enters from the west and crosses under the five independent
    # button bundles. The lamp is one block in front of the gold operator tile.
    line(f,[(881,-56,-20),(883,-56,-20),(891,-64,-20),(907,-64,-20),(907,-64,8),(916,-64,8)],COPPER,12,[62])
    f.b[881,-56,-20]=rep('e')
    f.rise(916,-64,8,104,-1,'orange_stained_glass')
    line(f,[(916,40,8),(907,40,8),(903,44,8),(902,44,8)],COPPER,11,[1])
    f.b[902,44,8]=rep('w')
    return f.put(901,44,8,LAMP)


def _deck(f):
    """A gold play mark and a short gallery with lit instructions."""
    for x in range(899,911):
        y=min(45,43+max(0,x-900))
        for z in range(-9,26):
            if (x,z)==(901,8):continue
            d=min(z+9,25-z,910-x,z+9+910-x-3,25-z+910-x-3)
            if d<0:continue
            mat=GRAY
            if d==0:mat=RIM
            elif d==1:mat=OXIDE if x%4 else ICE
            elif x==902 and z==8:mat='gold_block'
            elif x in (902,904) and z in (6,10):mat=COPPER
            elif x==903 and z in (7,8,9):mat=ICE if z==8 else TEAL
            elif x in (900,901) and z in Z:mat=MATS[Z.index(z)]
            elif z in (3,13):mat=OXIDE if x%3 else MINT
            elif x==906:mat=SLATE
            f.put(x,y,z,mat)
            if d==0 and x>=902:f.put(x,y+1,z,ICE if (x+z)%6==0 else 'cyan_stained_glass')
    for z in range(-9,26):
        f.put(899,44,z,SLATE)
        tile=MATS[Z.index(z)] if z in Z else RIM
        if z in (-8,-2,3,13,19,24):tile=ICE
        if z==8:tile=GOLD
        f.put(899,45,z,tile)

    def sign(y,z,lines,ink='white',dest=None):
        assert len(lines)<=4
        content=lines+['']*(4-len(lines))
        if dest:
            content=[dict(text=s,click_event=dict(action='run_command',command='/tp @s '+dest)) for s in content]
        attrs=dict(is_waxed=True,front_text=dict(messages=content,color=ink,has_glowing_text=True))
        f.extra.append('setblock '+xyz((900,y,z))+' '+SIGN+json.dumps(attrs,ensure_ascii=False,separators=(',',':')))

    for j,n in enumerate(KEYS):
        sign(44,Z[j],['',LABELS[j],n.upper()],COLORS[j])
    sign(44,8,['忙灯在脚边','等亮后熄灭','再按下一键','BUSY ↓'],'yellow')
    sign(45,15,['星港落晶','请先关 CPU','站到金块上','右键木按钮'],'light_blue')
    sign(45,17,['玩法','下落受阻','晶体会锁定','进入结算'],'yellow')
    sign(45,21,['结算 SCAN','按任一动作','每次消除','最低一满行'],'yellow')
    sign(45,23,['没满行时','再按一次','生成新晶体','重叠则结束'],'lime')
    sign(44,15,['计分灯','由下向上','1、2、4、8','亮灯值相加'],'yellow')
    sign(44,17,['下块 PAIR','亮是双晶','灭是三晶'],'lime')
    sign(44,21,['OVER 结束','按右侧粉色','重新开始'],'pink')
    sign(44,23,['复位会清除','棋盘和分数','请勿连按'],'pink')
    for j,(name,pos) in enumerate(TRAVEL):
        z=-3-2*j
        sign(45,z,['右键传送',name,'','> GO'],'light_blue',pos)
        a,b,c,*_=pos.split()
        sign(44,z,[name,'X '+a,'Y '+b,'Z '+c],'white')


def build(f):
    lamps,flags=_wall(f)
    _deck(f)
    keys=_controls(f)
    busy=_busy(f)
    return dict(lamps=lamps,buttons=keys,busy=busy,flags=flags,spawn=SPAWN)


def check():
    from console4 import _walk
    from timing3 import trace_wire
    f=Fab(); h=build(f)
    assert all(833<=x<1050 and -80<=y<=190 for x,y,z in f.b)
    positions=[*h['lamps'].values(),*h['flags'].values()]
    assert len(positions)==55
    assert sum(s==LAMP for s in f.b.values())==55*25+1
    assert all(f.b[x,y-1,z] not in (dust,LAMP) and not f.b[x,y-1,z].startswith('repeater')
               for (x,y,z),s in f.b.items() if s==dust or s.startswith('repeater'))
    covered=set()
    def path(src):
        a=_walk(f,src)
        b=trace_wire(f.b,src,lambda x:True)
        assert a==b,(src,set(b)-set(a))
        assert not covered.intersection(a),src
        covered.update(a)
        return a
    for x,y,z in positions:
        p=(x-6,y,z)
        f.wire(*p)
        a=path(p)
        for dy in (-1,1):
            for dz in range(-2,3):
                assert a[x-1,y+dy,z+dz]==4
        for dy in range(-2,3):
            for dz in range(-2,3):
                assert f.b[x,y+dy,z+dz]==LAMP
    timings=[]
    for j,key in enumerate(KEYS):
        x,y,z=h['buttons'][key]
        assert f.b[x,y,z]==SWITCH
        src=(x-2,y,z)
        a=path(src)
        timings.append(a[880,-56,-88+12*j]+2)
        assert f.b[881,-56,-88+12*j]==rep('w')
    assert len(set(timings))==1
    f.wire(*SOURCE)
    a=path(SOURCE)
    busy=a[902,44,8]
    for p,s in f.b.items():
        if s==dust or s.startswith('repeater'):assert p in covered,p
    signs=set()
    for cmd in f.extra:
        _,x,y,z,tag=cmd.split(' ',4)
        p=int(x),int(y),int(z)
        assert p not in signs and p not in f.b
        assert f.b[int(x)-1,int(y),int(z)] in (RIM,SLATE,ICE,TEAL,GOLD,OXIDE)
        assert tag.startswith(SIGN)
        signs.add(p)
    for n in KEYS[:-1]:
        x,y,z=h['buttons'][n]
        distance=((SPAWN[0]-x-.125)**2+(SPAWN[1]+1.62-y-.5)**2+(SPAWN[2]-z-.5)**2)**.5
        assert distance<5,(n,distance)
    print('Cabinet',len(f.b)-112,'blocks',len(f.extra),'signs. Isolated wire locations',len(covered))
    print('Delays in game ticks',dict(zip(KEYS,timings)),'busy',busy,'each pixel tap to driver',4)
    print(h['spawn'],h['buttons'],h['busy'],h['flags'])


if __name__=='__main__':check()
