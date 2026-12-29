"""West-facing V5 ROB diagnostic screen and observation deck.

scope(f, cpu=None) receives 64 positive-logic dust taps on x=256.
POSITION and GUIDE are local teleport destinations in x y z yaw pitch order.
Run python -B scope4.py for structural checks only. No running game needed.
"""
import json

POSITION = (176.5, 172, -101.5, -90, -1)
GUIDE = (171.5, 172, -101.5, 90, 0)
FACE = 244
Z0 = -116
Y0 = 140

BLACK = 'black_concrete'
SLATE = 'deepslate_tiles'
RIM = 'polished_blackstone'
GRAY = 'gray_concrete'
SILVER = 'smooth_quartz'
TEAL = 'cyan_concrete'
OXIDE = 'waxed_oxidized_cut_copper'
COPPER = 'waxed_cut_copper'
ICE = 'sea_lantern'
GOLD = 'ochre_froglight'
MINT = 'verdant_froglight'
VIOLET = 'pearlescent_froglight'
DUST = 'redstone_wire'
WEST = 'repeater[facing=east,delay=1]'

# Five rows of three pixels. All lettering on the far wall is built of blocks.
FONT = {
    '0':'75557','1':'26227','2':'71747','3':'71717','4':'55711',
    '5':'74717','6':'74757','7':'71122','8':'75757','9':'75717',
    'A':'25755','B':'65656','C':'74447','D':'65556','E':'74647',
    'F':'74644','G':'74557','H':'55755','I':'72227','K':'55655',
    'L':'44447','M':'57755','N':'57775','O':'25552','P':'65644',
    'R':'65655','S':'74717','T':'72222','V':'55552','W':'55575',
    'X':'55255','Y':'55222','>':'42124',' ':'00000',
}
# 乱序双发射. The five ideographs share a nine-block cap height.
TITLE = (
    ('...##.#..','###...#..','..#...#..','#####.#..','..#...#..',
     '#####.#..','#...#.#.#','#...#.#.#','#####..##'),
    ('....#....','.########','.#.......','.#.#####.','.#..#.#..',
     '.#...#...','.#.######','.#...#..#','#...##...'),
    ('.........','####.####','...#.#..#','#..#.#..#','.#.#..#.#',
     '..#...##.','.#.#..##.','.#...#..#','#...#....'),
    ('...#..#..','.#.#...#.','#..#.....','#########','..#......',
     '..#####..','.#.#.#...','.#..#....','#.##.####'),
    ('..#....#.','.####..#.','.#..#..#.','.####.###','.#..#..#.',
     '#####..#.','..#.#.##.','.#..#..#.','#..##.##.'),
)
ROWS = ('FLAGS','RAT X3','RAT X2','RAT X1','ISS B','ISS A','DONE','VALID')
FLAGS = ('commit0','commit1','dual','lsq','predict','taken','flush','hold')
CODES = '012LPTFH'
TONES = (VIOLET,MINT,MINT,MINT,GOLD,GOLD,ICE,ICE)
FLAG_COLORS = (ICE,ICE,GOLD,MINT,VIOLET,VIOLET,GOLD,GOLD)


def _screen(f):
    """Compose the printed face first, leaving exact holes for the live lamps."""
    face = {}
    def pixel(z,y,mat):
        face[z,y] = mat

    def word(z,top,text,mat):
        for i,ch in enumerate(text):
            for y,mask in enumerate(FONT[ch]):
                for c in range(3):
                    if int(mask) & (4 >> c):
                        pixel(z+4*i+c,top-y,mat)

    for z in range(-152,-51):
        for y in range(126,222):
            side = min(z+152,-52-z)
            end = min(y-126,221-y)
            depth = min(side,end,side+end-5)
            if depth<0:
                continue
            mat = BLACK
            if depth==0:
                mat = RIM
            elif depth==1:
                mat = ICE if (z+y)%12==0 else SILVER
            elif depth==2:
                mat = OXIDE
            elif y in (136,200,208):
                mat = COPPER if -119<=z<=-85 else OXIDE
            elif 130<=y<=207:
                if z in (-121,-83):
                    mat = TEAL
                elif z in (-120,-84):
                    mat = SLATE
                elif -119<=z<=-85:
                    if (z-Z0)%4==2 or (y-Y0)%8 in (3,4,5):
                        mat = RIM
                elif -82<=z<=-55:
                    mat = SLATE if z>=-73 else GRAY
                elif 137<=y<=199 and (y-Y0)%8==4:
                    mat = SLATE
            pixel(z,y,mat)
            if depth in (0,1):
                f.put(FACE-1,y,z,mat)
            if depth==0:
                for dx in range(1,7):
                    f.put(FACE+dx,y,z,OXIDE if dx in (2,5) else RIM)

    word(-146,215,'RV32',ICE)
    word(-67,215,'V5',GOLD)
    for i,bitmap in enumerate(TITLE):
        for v,row in enumerate(bitmap):
            for u,px in enumerate(row):
                if px=='#':
                    pixel(-128+11*i+u,217-v,ICE if i<2 else GOLD)
    word(-144,206,'ROB 8',SILVER)
    word(-81,206,'BIT WGT',ICE)
    word(-141,134,'KEY',VIOLET)
    word(-72,134,'MASK',MINT)
    for j in range(8):
        z = Z0+4*j
        word(z-1,206,str(j),GOLD if j<2 else ICE)
        word(z-1,134,CODES[j],FLAG_COLORS[j])
        for y in (201,135):
            pixel(z,y,COPPER if j<2 else TEAL)
    for r,row in enumerate(ROWS):
        y = Y0+8*r
        word(-123-(len(row)*4-2),y+2,row,TONES[r])
        pixel(-121,y,TONES[r])
        # Separate right-hand legend. Slot j contributes 2**j to a row mask.
        word(-80,y+2,str(r),ICE)
        word(-75,y+2,'>','yellow_concrete')
        word(-67,y+2,str(1<<r).rjust(3),SILVER)
        for j in range(8):
            z = Z0+4*j
            for h in (-1,0,1):
                for dz in (-1,0,1):
                    pixel(z+dz,y+h,'redstone_lamp')
            for dz in (-1,0,1):
                pixel(z+dz,y+2,COPPER if j<2 else GRAY)
                pixel(z+dz,y-2,RIM)
    for (z,y),mat in face.items():
        f.put(FACE,y,z,mat)


def _wires(f):
    inputs,lamps = {},{}
    for r in range(8):
        y = Y0+8*r
        mat = (COPPER,OXIDE,OXIDE,OXIDE,COPPER,COPPER,TEAL,TEAL)[r]
        for j in range(8):
            z = Z0+4*j
            inputs[r,j] = f.wire(256,y,z)
            lamps[r,j] = FACE,y,z
            # One isolator at the machine boundary and one driver per vertical
            # triplet. All 64 paths have two 1-rt repeaters; the longest dust
            # segment contains ten blocks, with a one-block gap between cells.
            f.wire(255,y,z,WEST,mat)
            for x in range(FACE+3,255):
                f.wire(x,y,z,DUST,mat)
            for dz in (-1,0,1):
                f.wire(FACE+2,y,z+dz,DUST,mat)
                f.wire(FACE+1,y,z+dz,WEST,mat)
        for x in range(FACE+1,254):
            for z in (-122,-82):
                for h in range(-3,5):
                    f.put(x,y+h,z,ICE if h==0 and x==250 else RIM if h!=4 else mat)
    return inputs,lamps


def _chassis(f):
    # Two fluted supports with footings and alternating bands of copper.
    for center in (-142,-62):
        for y in range(98,126):
            radius = 3 + min(4,max(0,106-y,y-117)//2)
            for z in range(center-radius,center+radius+1):
                for x in range(243,251):
                    if x not in (243,250) and abs(z-center)!=radius:
                        continue
                    mat = SLATE
                    if y in (98,99,120,124,125):
                        mat = COPPER
                    elif abs(z-center)==radius:
                        mat = OXIDE
                    elif z==center:
                        mat = ICE if y%6==0 else TEAL
                    f.put(x,y,z,mat)
    for y in (124,125):
        for z in range(-136,-67):
            mat = COPPER if z<=-135 or z>=-69 else ICE if z%12==0 else RIM
            f.put(243,y,z,mat)
    for z in (-151,-53):
        for y in range(135,213):
            if (y-135)%16 in (12,13,14,15):
                continue
            f.put(242,y,z,ICE if y%16==8 else COPPER if y%16==7 else SLATE)


def _deck(f):
    # Recess the centre of the guard rail. A full-width forward-projecting
    # deck would obscure the bottom status strip from the gold marker.
    for x in range(156,181):
        for z in range(-122,-81):
            dx,dz = x-176,z+102
            edge = min(x-156,180-x,z+122,-82-z)
            if min(x-156,180-x)+min(z+122,-82-z)<3:
                continue
            if x>=178 and abs(dz)<=6:
                continue
            if x>=177 and abs(dz)==7:
                edge = 0
            mat = GRAY
            if edge==0:
                mat = RIM
            elif edge==1:
                mat = ICE if (x+z)%8==0 else TEAL
            elif x in (163,169) or z in (-117,-87):
                mat = SLATE
            elif z in (-108,-96):
                mat = COPPER if x%5 else GOLD
            elif z in (-109,-95):
                mat = BLACK
            elif x%4==0 or (z+102)%4==0:
                mat = 'polished_andesite'
            if 8<=dx*dx+dz*dz<=14:
                mat = GOLD if dz==0 else SILVER
            if dx==dz==0:
                mat = 'gold_block'
            f.put(x,171,z,mat)
            if x==177 and abs(dz)<=6:
                f.put(x,172,z,'iron_trapdoor[facing=east,half=bottom,open=true]')
                f.put(x,170,z,OXIDE)
            elif edge==0 or min(x-156,180-x)+min(z+122,-82-z)==3:
                f.put(x,172,z,'light_blue_stained_glass' if (x+z)%6 else ICE)
                f.put(x,170,z,OXIDE)
    for x in (160,175):
        for z in (-118,-86):
            for y in range(151,171):
                f.put(x,y,z,ICE if y%8==0 else OXIDE if y%8==1 else SLATE)
            for h in range(4):
                for side in (-1,1):
                    if x+side*(h+1)>156:
                        f.put(x+side*(h+1),167+h,z,COPPER)
    # The index is behind the viewing position. Facing west reverses z order.
    for y in range(172,178):
        for z in range(-114,-89):
            mat = BLACK
            if z in (-114,-90) or y in (172,177):
                mat = OXIDE
            if y==177 and z%4==0:
                mat = ICE
            if y==174:
                mat = SLATE
            f.put(167,y,z,mat)


def _sign(f,x,y,z,lines,color='white',facing='east'):
    messages = json.dumps((list(lines)+['']*4)[:4],ensure_ascii=False,separators=(',',':'))
    f.extra.append(f'setblock {x} {y} {z} dark_oak_wall_sign[facing={facing}]'
                   +'{is_waxed:1b,front_text:{has_glowing_text:1b,color:"'+color+'",messages:'+messages+'}} replace')


def _guide(f,cpu):
    top = [
        ['ROB  0—7','左端最老','右端最新','按槽号读列'],
        ['VALID','有效指令','先看此行','忽略空槽'],
        ['DONE','已完成','待按序提交','结合有效位'],
        ['ISS A','发射口 A','整数运算','分支判断'],
        ['ISS B','发射口 B','整数运算','加载与存储'],
        ['RAT X1','寄存器 x1','亮灯指向','最新写入者'],
        ['RAT X2','寄存器 x2','每行最多','一灯亮起'],
        ['RAT X3','寄存器 x3','无灯则读','寄存器原值'],
        ['BIT   WGT','列号和权值','槽 j 的权值','为 2 的 j 次方'],
        ['MASK','同行亮灯','的权值相加','得到位掩码'],
        ['观察方法','单步完成后','等灯光稳定','再读各行'],
    ]
    bottom = [
        ['FLAGS','最底一行','八个独立信号','见灯下字母'],
        ['0   提交','队首槽 0','准备提交','按程序顺序'],
        ['1   提交','队首槽 1','准备提交','按程序顺序'],
        ['2   双发射','两个发射口','各选中一条','看 A 和 B 行'],
        ['L   存储转发','较早的存储','直接给加载','提供数据'],
        ['P   预测跳转','取指阶段','预测选择','分支目标'],
        ['T   实际跳转','执行阶段','分支条件','判断成立'],
        ['F   冲刷','分支预测错','丢弃错误路径','上的指令'],
        ['H   暂停移队','队首尚未完成','队列保持','仍可乱序发射'],
        ['注意 P 和 T','两灯可对应','不同指令','判错看 F'],
        ['回到观察点','转身向东','站上金块','正对大屏'],
    ]
    for i,(a,b) in enumerate(zip(top,bottom)):
        _sign(f,168,175,-92-2*i,a,'light_blue' if i<3 or i>=8 else 'yellow' if i<5 else 'lime')
        _sign(f,168,173,-92-2*i,b,'pink' if i in (0,7,8) else 'yellow')
    for z,lines,color in [
        (-112,['硅光 32 V5','乱序双发射','向右走到金块','朝东看灯墙'],'light_blue'),
        (-110,['读灯指南','身后有图例','右键翻书','查看全部说明'],'yellow'),
        (-94,['队列移位','每次左移两槽','0 和 1 最老','6 和 7 最新'],'lime'),
        (-92,['状态灯','最底行独立','从左向右读','0 1 2 L P T F H'],'pink'),
    ]:
        f.put(178,172,z,OXIDE)
        f.put(178,173,z,SLATE)
        f.put(178,174,z,ICE)
        _sign(f,177,173,z,lines,color,'west')
    pages = [
        '硅光 32 V5\n乱序双发射\n\n站在金块上朝东看。上七行按列读取，最底一行是独立状态灯。红石信号传播有延迟，单步结束后等灯光稳定再读。',
        '队列 ROB\n\n槽 0 在左，最早进入的指令优先提交。槽 7 在右。每次移队向左移动两槽。\n\n先看 VALID 有效位。空槽中的其他灯没有意义。DONE 表示已完成。',
        '乱序发射\n\nISS A 选择运算或分支。ISS B 选择运算或访存。\n\nA、B 各选中一槽，底部的 2 就亮起。留意右边的指令能否在左边仍等待数据时先发射。',
        '重命名表 RAT\n\nX1、X2、X3 各占一行。亮灯指向队列中最新的写入者。全灭表示从寄存器读数。\n\n右侧列出槽号和位权。例如槽 0 和 3 亮，掩码为 1 加 8，等于 9。',
        '底部状态灯\n\n0、1 对应两个提交槽。\n2 表示双发射。\nL 表示加载从先前的存储指令取得数据。\nH 表示暂停移队，此时仍可能有指令发射。',
        '分支灯\n\nP 表示取指预测跳转。\nT 表示执行中的分支实际跳转。\nF 表示预测错误并冲刷。\n\nP 和 T 可能属于不同指令，判断预测失误请直接看 F。',
    ]
    if cpu is not None:
        dest = ' '.join(map(str,cpu))
        pages.append('返回主控台\n\n/tp @s '+dest+'\n\n回到灯墙\n\n/tp @s '+' '.join(map(str,POSITION)))
        _sign(f,168,175,-113,['主控台坐标']+[f'{a}  {v}' for a,v in zip('XYZ',cpu)],'yellow')
    else:
        _sign(f,168,175,-113,['灯墙观察点','176.5 172','-101.5','朝东'],'yellow')
    book = {'id':'minecraft:written_book','count':1,'components':{'minecraft:written_book_content':
            {'title':'硅光 32 · 读灯指南','author':'RV32','pages':pages}}}
    f.put(176,172,-108,TEAL)
    f.extra.append('setblock 176 173 -108 lectern[facing=west,has_book=true]{Book:'
                   +json.dumps(book,ensure_ascii=False,separators=(',',':'))+',Page:0}')


def scope(f,cpu=None):
    """Build into an existing Fab. Lamp coordinates point to each centre block."""
    _screen(f)
    inputs,lamps = _wires(f)
    _chassis(f)
    _deck(f)
    _guide(f,cpu)
    return dict(inputs=inputs,lamps=lamps,tp=POSITION,guide=GUIDE,cpu=cpu,
                flags={name:lamps[0,j] for j,name in enumerate(FLAGS)},
                rows=ROWS,book=(176,173,-108))


if __name__=='__main__':
    from fab import Fab
    f = Fab()
    h = scope(f,(410,7,18,90,-10))
    assert len(h['lamps'])==len(h['inputs'])==64
    for (r,j),p in h['inputs'].items():
        assert f.b[p]==DUST
        x,y,z=h['lamps'][r,j]
        for dz in (-1,0,1):
            assert f.b[x+1,y,z+dz]==WEST
            for dh in (-1,0,1):
                assert f.b[x,y+dh,z+dz]=='redstone_lamp'
        assert f.b[255,y,z]==WEST
    for x,y,z in f.b:
        assert 130<=x<=256 and 97<=y<=230 and -154<=z<=-41
    for line in f.extra:
        _,x,y,z,block=line.split(' ',4)
        x,y,z=map(int,(x,y,z))
        assert (x,y,z) not in f.b
        if 'wall_sign' in block:
            assert (x+(1 if 'facing=west' in block else -1),y,z) in f.b
    print('scope',len(f.b),'blocks',len(f.extra),'annotations',h['tp'])

