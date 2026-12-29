"""SILICA 05 display bezel, arcade desk and passive wiring to the GPU.

The raster occupies z0-124..z0+3 and y=56..247. View it from the east.
Inputs terminate on the west side of the desk, 30 blocks in front of the
display. All eight button lines point west. HIT and BUSY point east.
"""
import json
from fab import Fab, dust, rep, xyz
from panel import line
from control import spiral
from scope4 import FONT, BLACK, RIM, SLATE, GRAY, SILVER, TEAL, OXIDE, COPPER, ICE, GOLD, MINT

KEYS = ('left', 'right', 'up', 'down', 'turn', 'stamp', 'home', 'clear')
# The player looks west. High Z appears to the left.
SLOTS = ('right', 'left', 'down', 'up', 'turn', 'stamp', 'home', 'clear')
SWITCH = 'oak_button[face=wall,facing=east]'
LAMP = 'redstone_lamp'
LABEL = {
    'left':  ('<  左移', 'LEFT', 'light_blue', TEAL),
    'right': ('右移  >', 'RIGHT', 'light_blue', TEAL),
    'up':    ('上移', 'UP', 'light_blue', TEAL),
    'down':  ('下移', 'DOWN', 'light_blue', TEAL),
    'turn':  ('顺时针', 'TURN  90°', 'yellow', COPPER),
    'stamp': ('确认盖章', 'STAMP', 'yellow', COPPER),
    'home':  ('精灵复位', 'HOME', 'lime', OXIDE),
    'clear': ('清空背景', 'CLEAR', 'pink', 'magenta_concrete')
}


def _frame(f, face, z0):
    """Chamfered surround with coordinate rulers and an illuminated nameplate."""
    left, right = z0+21, z0-142
    rows = {}
    glyphs = dict(FONT, U='55557')

    def text(z, y, caption, mat, scale=1):
        for j, char in enumerate(caption):
            for i, row in enumerate(glyphs[char]):
                for bit in range(3):
                    if int(row) & (4 >> bit):
                        for a in range(scale):
                            for b in range(scale):
                                p = z-(4*j+bit)*scale-a, y-i*scale-b
                                assert p in rows, (p, char)
                                rows[p] = mat

    for z in range(right, left+1):
        for y in range(48, 264):
            if z0-124 <= z <= z0+3 and 56 <= y <= 247:
                continue
            side = min(left-z, z-right)
            end = min(y-48, 263-y)
            depth = min(side, end, side+end-7)
            if depth < 0:
                continue
            material = BLACK
            if depth == 0:
                material = RIM
                for dx in (1,2,3):
                    f.put(face+dx,y,z,OXIDE if dx == 2 else RIM)
            elif depth == 1:
                material = ICE if (y+z)%16 in (0,1) else OXIDE
            elif depth == 2 and end > 3:
                material = SLATE
            elif y == 248:
                material = OXIDE if z < z0-42 else COPPER
            elif 250 <= y <= 260 and side >= 5:
                if z >= z0-34:
                    material = TEAL
                elif z <= z0-95:
                    material = SLATE
            elif 56 <= y <= 247:
                if z in (z0+4,z0-125):
                    material = OXIDE
                elif z in (z0+5,z0-126):
                    material = TEAL
                elif z in (z0+6,z0-127) and (y-60)%8 == 0:
                    material = GOLD if (y-60)%32 == 0 else ICE
                elif 7 <= side <= 10 and (y-60)%16 in (7,8):
                    material = SLATE
            rows[z,y] = material
    text(z0+14,259,'SILICA',ICE,2)
    text(z0-42,259,'05',GOLD,2)
    text(z0-66,259,'GPU',MINT,2)
    text(z0-98,259,'16X24',ICE,2)
    for k in range(16):
        text(z0-8*k+1,54,format(k,'X'),GOLD if k%4==0 else SILVER)
    for r in range(24):
        shade = GOLD if not r%4 else SILVER
        text(z0+15,62+8*r,f'{r:02}',shade)
        text(z0-129,62+8*r,f'{r:02}',shade)
    for (z,y),mat in rows.items():
        f.put(face,y,z,mat)


def _sign(f, x, y, z, msg, color='white', facing='east'):
    content = {'is_waxed':True, 'front_text':{'messages':(msg+['']*4)[:4],
               'has_glowing_text':True, 'color':color}}
    f.extra.append('setblock '+xyz((x,y,z))+' dark_oak_wall_sign[facing='+facing+']'
                   +json.dumps(content, ensure_ascii=False, separators=(',',':')))


def _book(f, p):
    def jump(caption, target):
        return dict(text=caption, color='dark_blue', underlined=True,
                    click_event=dict(action='run_command', command='/tp @s '+target))
    pages = [
        {'text':'硅光 05  ·  图形台\n\n开局 CPU 已停机。直接右键木按钮即可操控精灵，不需要开时钟。\n\n',
         'extra':[jump('前往 CPU 主控台\n\n','1336 7 18 90 -10'),
                  jump('前往编程键盘','-85 -11 -147 -90 4')]},
        {'text':'操作节奏\n\n每次只按一个按钮。按下后等左侧 BUSY 灯先亮再灭，画面稳定后再操作。\n\nCPU 在运行时请勿按键。主控台停机后也请先等信号传完。'},
        {'text':'方向与旋转\n\n上下左右每次移动一格。转动按钮让精灵在自己的四乘四区域内顺时针转九十度。\n\n坐标从左下角起，向右和向上增大。'},
        {'text':'盖章与碰撞\n\n盖章把当前图案印到背景。移动精灵后就能看到留下的印记。\n\n精灵与背景重叠时 HIT 灯亮。它只作提示，不会阻止移动。'},
        {'text':'复位与清屏\n\n复位会还原精灵的位置和形状，背景保留。\n\n清空背景会擦掉全部背景像素。想保留当前画面请先备份存档。'},
        {'text':'观察位置\n\n沿台阶向上，站到金块上面向西。若有云层遮挡，请在视频设置中关闭云。\n\nCPU 主控台\n1336  7  18\n\n编程键盘\n-85  -11  -147'}
    ]
    data = dict(title='硅光 05 · 图形台', author='RV32', pages=pages)
    book = dict(id='minecraft:written_book', count=1, components={'minecraft:written_book_content':data})
    f.extra.append('setblock '+xyz(p)+' lectern[facing=east,has_book=true]{Book:'
                   +json.dumps(book,ensure_ascii=False,separators=(',',':'))+',Page:0}')


def _deck(f, face):
    # The eight descending steps keep the console below the screen's bottom edge.
    for d in range(159,185):
        y = 141 + min(8, max(0,d-162))
        for z in range(176,230):
            edge = min(z-176,229-z,184-d,(z-176)+(184-d)-4,(229-z)+(184-d)-4)
            if edge < 0:
                continue
            mat = GRAY
            if edge < 2:
                mat = RIM if edge == 0 else OXIDE
            elif z in (180,218,226):
                mat = ICE if d%4 == 0 else TEAL
            elif z in (181,217):
                mat = SLATE
            elif z in (199,209):
                mat = GOLD if d%5 == 1 else COPPER
            elif d == 171 and z == 204:
                mat = 'gold_block'
            elif d in (171,173) and z in (203,205) or d == 172 and z == 204:
                mat = ICE
            elif d >= 171 and (d-172)**2+(z-204)**2 in (9,10,13):
                mat = COPPER
            elif d in (161,174,181):
                mat = 'polished_andesite'
            stair = 163 <= d <= 170
            f.put(face+d,y-1 if stair else y,z,mat)
            if stair:
                style = 'waxed_cut_copper' if z in (199,209) else 'polished_blackstone' if edge < 2 else 'polished_andesite'
                f.put(face+d,y,z,style+'_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]')
            if edge == 0:
                f.put(face+d,y+1,z,ICE if (d+z)%6 == 0 else 'cyan_stained_glass')

    for z in range(177,229):
        f.put(face+159,142,z,SLATE if (z-178)%4 else RIM)
        if z == 204:
            continue
        if z in (220,224):
            mat = LAMP
        elif 186 <= z <= 214 and (z-186)%4 == 0:
            mat = LABEL[SLOTS[(z-186)//4]][3]
        elif z in (179,183,200,208,216,218,222,226):
            mat = ICE if z in (183,200,218) else GOLD
        else:
            mat = RIM if z%2 else SLATE
        f.put(face+159,143,z,mat)
    text = [
        (178,['硅光 05','图形控制台','右键木按钮','一次按一个'],'light_blue'),
        (180,['CPU 停机','无需开时钟','运行期间','请勿按键'],'yellow'),
        (182,['操作节奏','等 BUSY 亮','再等灯灭','画面稳定'],'yellow'),
        (204,['图形台手册','右键上方书','主控与键盘','可点击传送'],'lime'),
        (220,['BUSY','正在处理','亮后等熄灭','请勿连按'],'yellow'),
        (224,['HIT','精灵重叠','碰撞提示','仍可移动'],'pink')
    ]
    for z,caption,ink in text:
        _sign(f,face+160,142,z,caption,ink)
    book = (face+159,143,204)
    _book(f,book)
    return book


def _button(f,face,slot):
    name = SLOTS[slot]
    z = 184+4*slot
    command = 184+4*KEYS.index(name)
    cn,en,ink,mat = LABEL[name]
    key = f.put(face+160,143,z+2,SWITCH)
    _sign(f,face+160,142,z+2,['',cn,en],ink)
    f.wire(face+158,143,z+2,rep('w'),mat)
    # Turn a powered wall switch into the left entry to a falling 21-stage spiral.
    line(f,[(face+157,143,z+2),(face+154,140,z+2),(face+154,140,z),(face+166,140,z)],mat,12,[6,16])
    spiral(f,face+166,140,z,-28,mat)
    # Separate the two directions in each opposing pair on different heights.
    path = [(face+166,-28,z)]
    if command < z:
        path.extend([(face+144,-28,z),(face+140,-32,z),(face+120,-32,z),
                     (face+120,-32,command),(face+108,-32,command),(face+104,-28,command)])
    elif command > z:
        path.extend([(face+120,-28,z),(face+120,-28,command)])
    output = (face+30,-28,command)
    path.append(output)
    line(f,path,mat,12,[1,135+abs(command-z)])
    return key,output


def _indicator(f,face,z,mat):
    p = (face+30,-28,z)
    line(f,[p,(face+152,-28,z)],mat,12,[1,121])
    f.rise(face+152,-28,z,168)
    line(f,[(face+152,140,z),(face+154,140,z),(face+157,143,z)],mat,12,[1])
    f.wire(face+158,143,z,rep('e'),mat)
    return p,(face+159,143,z)


def build(f, face, z0):
    """All returned coordinates are local to the supplied Fab, with yaw/pitch in spawn."""
    _frame(f,face,z0)
    book = _deck(f,face)
    buttons, wires, inputs, lamps = {}, {}, {}, {}
    for n in KEYS:
        buttons[n],wires[n] = _button(f,face,SLOTS.index(n))
    for n,z,mat in [('busy',220,'orange_concrete'),('hit',224,'magenta_concrete')]:
        inputs[n],lamps[n] = _indicator(f,face,z,mat)
    return dict(buttons=buttons,wires=wires,inputs=inputs,**lamps,book=book,
                spawn=(face+171.5,150,204.5,90,-1))


def check():
    from console4 import _walk
    from timing3 import trace_wire
    from raster5 import FACE,Z0
    f = Fab()
    h = build(f,FACE,Z0)
    delays = {}
    reached = set()
    def path(n,start,dest,initial):
        travel = _walk(f,start)
        assert travel.keys() == trace_wire(f.b,start,lambda x: True).keys()
        assert dest in travel and not reached.intersection(travel), n
        reached.update(travel)
        delays[n] = initial+travel[dest]

    for i,n in enumerate(KEYS):
        x,y,z = h['buttons'][n]
        dest = h['wires'][n]
        assert dest == (FACE+30,-28,184+4*i)
        assert f.b[dest] == dust and f.b[FACE+31,-28,184+4*i] == rep('w')
        assert f.b[x,y,z] == SWITCH and f.b[x-2,y,z] == rep('w')
        path(n,(x-2,y,z),dest,2)
    for n,p in h['inputs'].items():
        x,y,z = h[n]
        assert f.b[x,y,z] == LAMP and f.b[x-1,y,z] == rep('e')
        path(n,p,(x-1,y,z),0)
    assert {delays[n] for n in KEYS} == {76}
    assert delays['hit'] == delays['busy'] == 66
    for (x,y,z),s in f.b.items():
        if s == dust or s.startswith('repeater'):
            assert not f.b[x,y-1,z].startswith(('repeater',dust))
            assert (x,y,z) in reached
        if x == FACE:
            assert not (Z0-124<=z<=Z0+3 and 56<=y<=247)
    annotations = set()
    for cmd in f.extra:
        _,x,y,z,block = cmd.split(' ',4)
        p = x,y,z = int(x),int(y),int(z)
        assert p not in f.b and p not in annotations
        annotations.add(p)
        if 'wall_sign' in block:
            assert (x-1,y,z) in f.b
        else:
            assert p == h['book'] and (x,y-1,z) in f.b and block.count('run_command') == 2
    print('desk', len(f.b), 'blocks', len(f.extra), 'annotations', h['spawn'])
    print('routed',len(reached),'dust or repeater positions, propagation (gt)',delays)


if __name__ == '__main__':
    check()
