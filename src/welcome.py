from edition import *
def polish(f):
    for y in range(10,17):
        for x in range(-124,-46):
            m=navy if -106<=x<=-65 else teal
            if y==16 or x in (-124,-47,-107,-64):m=metal
            if x in (-123,-48):m=copper if y in (10,15) else light
            f.put(x,y,-213,m)
    for w,x0,m in [('RV32',-122,white),('READ',-93,light),('V3',-59,glow)]:
        for j,ch in enumerate(w):
            for i,a in enumerate(font[ch]):
                if a=='1':f.b[(x0+j*4+i%3,15-i//3,-213)]=m
    for x in range(-105,-65):
        if -95<=x<=-76:continue
        f.b[x,13,-213]=copper if x%5 else glow
    # Facing the control wall, the five guide placards are read left to right.
    guide=[(-161,['硅光 32 V3','硬件编程台','八位读回屏','朝北看'],'yellow'),
        (-163,['示例','把加一改加三','HOME 后','按两次 NEXT'],'light_blue'),
        (-165,['第 2 行','原值','00108113','键入新值'],'white'),
        (-167,['00308113','依次按 0030','再按 8113','每键等 3 秒'],'lime'),
        (-169,['最后等 12 秒','按 WRITE','自动加一行','返回运行'],'yellow')]
    for z,msg,c in guide:
        if z!=-165:
            f.extra.append('setblock -94 -9 '+str(z)+' air')
            sign(f,-94,-9,z,msg,c)
    for z in [-141,-153]:
        f.put(-82,-11,z,teal)
    pages=[
    '硅光 32 V3\n硬件编程台\n\n面向键盘，两面墙配合使用。身后选地址和写入，面前输机器码。左手边尽头是读回屏，右手边是去 CPU 的矿车。',
    '先跑出厂程序\n\n向南走到矿车，右键坐下，按车尾的按钮。到站按 Shift。\n\n也可用指令直达\n/tp @s 648 7 18 90 -10',
    '运行\n\n面向主屏，走到左侧。开连续运行。输入默认是 5，屏幕依次显示 05 和 06。\n\n每次单步推进一拍。可用\n/tick rate 200\n恢复用 /tick rate 20',
    '换一条指令\n\n让输入加三。先停机，两灯灭后开启清流水线，等 30 秒，单步一次，灯灭后关闭清流水线。\n\n按 HOME，等 10 秒，再按 NEXT 两次，隔 10 秒。确认只有权值 2 的地址灯亮。',
    '输入机器码\n\n站在金块上，找数字牌下的按钮。从左到右依次按\n0 0 3 0 8 1 1 3\n\n每键隔 3 秒。错了可直接重新输满八位。最后等 12 秒。',
    '写入和核对\n\n转身按 WRITE。地址自动加一。等 10 秒。再次选第 2 行，往北走到金色标记。选行后约 45 秒，读回屏应为\n00308113',
    '再跑一次\n\n控制台 PC 为 0 时启动。输入 5，结果将从 05 变为 08。\n\n恢复加一时，仍选第 2 行，输入\n00108113\n再写入。']
    book={'id':'minecraft:written_book','count':1,'components':{'minecraft:written_book_content':{'title':'硅光 32 · 入门','author':'RV32','pages':pages}}}
    f.extra.append('setblock -82 -10 -141 lectern[facing=west,has_book=true]{Book:'+json.dumps(book,ensure_ascii=False,separators=(',',':'))+',Page:0}')
    sign(f,-83,-11,-141,['右键看书','操作说明','编程示例','去 CPU 向南'],'yellow','west')
    f.put(-82,-10,-153,metal)
    sign(f,-83,-10,-153,['左侧读回屏','往北走','站到金块上','抬头看屏幕'],'light_blue','west')
    sign(f,-83,-11,-153,['地址在身后','本行亮灯相加','改写前停机','8 位按顺序输'],'white','west')
    f.put(-86,-12,-175,'gold_block')
    for x,z in [(-87,-175),(-85,-175),(-86,-174),(-86,-176)]:f.put(x,-12,z,'ochre_froglight')
    for x,z in [(-81,-148),(-81,-146),(-82,-147)]:f.put(x,-12,z,'ochre_froglight')
    for z in [-132,-125,-118,-111]:
        for i in range(3):
            for d in {-1,1}:f.put(-86+i*d,-12,z-i,glow if i==0 else copper)
    for z in [-156,-162,-168]:
        for i in range(3):
            for d in {-1,1}:f.put(-86+i*d,-12,z+i,glow if i==0 else copper)
    return f
if __name__=='__main__':
    assert 'SilicaV3' in mc.state.read_text()
    f=polish(Fab());base,_=entire()
    for pt in f.b:
        if pt in base.b and pt[1]!=-12:raise AssertionError((pt,base.b[pt]))
    f.info()
    if 'apply' in sys.argv:print(batch(['tick rate 1000']+tickets(f)+['@wait 5']+f.commands()+['@wait 130','save-all flush'],'welcome')[-320:])

