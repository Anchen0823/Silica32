from front import *
import json
black='black_concrete'
navy='gray_concrete'
edge='polished_blackstone'
metal='polished_deepslate'
tile='deepslate_tiles'
white='smooth_quartz'
light='sea_lantern'
glow='ochre_froglight'
amber='yellow_concrete'
copper='waxed_cut_copper'
teal='cyan_concrete'
aqua='light_blue_concrete'
glass='light_blue_stained_glass'
def sign(f,x,y,z,msg,c='white',facing='east',wall=True):
    if wall:b='dark_oak_wall_sign[facing='+facing+']'
    else:b='dark_oak_sign[rotation='+str({'east':12,'west':4,'north':8,'south':0}[facing])+']'
    s=json.dumps((msg+['']*4)[:4],ensure_ascii=False)
    f.extra.append('setblock '+xyz((x,y,z))+' '+b+'{is_waxed:1b,front_text:{has_glowing_text:1b,color:"'+c+'",messages:'+s+'}} replace')
font={'P':'110101110100100','C':'111100100100111','R':'110101110101101','V':'101101101101010','1':'010110010010111','2':'111001111100111','3':'111001111001111','4':'101101111001001','8':'111101111101111','A':'010101111101101','M':'101111111101101','D':'110101101101110','I':'111010010010111','S':'111100111001111','K':'101101110101101','L':'100100100100111','U':'101101101101111','O':'111101101101111','T':'111010010010010','B':'110101110101110','E':'111100110100111','G':'111100101101111','F':'111100110100100','X':'101101010101101','0':'111101101101111'}
def glyph(f,x,y,z,msg,mat=light,dz=-1):
    for j,ch in enumerate(msg):
        if ch==' ':continue
        for i,a in enumerate(font[ch]):
            if a=='1':f.b[x,y-i//3,z+dz*(j*4+i%3)]=mat
def console(f):
    # Overhanging instrument panel. No placed block touches the contacts behind the lamps.
    for z in range(-9,45):
        for h in range(7,23):
            m=black
            if z in (-9,44) or h in [7,22]:m=metal
            elif h in (8,21) or z in [-8,3,4,23,24,41,43]:m=teal
            elif z<=2 or z>=42:m=navy
            elif z in [7,8,9,10,11,15,16,17,18,19] and h in [9,19]:m=tile
            if (z in [8,12,16,20] and h in [11,12,13,15,16,17]) or (z in (9,10,11,17,18,19) and h in (10,14,18)) or (z in (26,30,34,38) and 11<=h<=13):continue
            f.put(372,h,z,m)
    for z in range(-10,46):
        for h in [7,21,22]:
            m=white if h==22 else metal
            if h==21 and z in [-5,-4,8,9,10,17,18,19,28,29,35,36]:m=light
            if 24<=z<=41 and h==21 and m==light:m=glow
            f.put(373,h,z,m)
        for x in [371,372,373]:
            f.put(x,23,z,edge if x!=372 else teal)
        if z in [-10,-9,3,4,23,24,41,42,44,45]:
            for h in range(8,21):
                m=white if z in [-10,45,3,24,42] else metal
                if h in [8,19,20]:m=copper
                if z in (23,4) and 11<=h<=17:m=glow
                f.put(373,h,z,m)
    glyph(f,372,19,0,'RV',light);glyph(f,372,13,0,'32',glow)
    glyph(f,372,19,39,'8421',white)
    for z,n in [(26,1),(30,2),(34,4),(38,8)]:sign(f,373,10,z,['指令编号',str(n),'亮灯权值相加','PC ÷ 4'],'yellow')
    sign(f,373,8,14,['输出','十六进制','00 — FF','地址 36'],'yellow')
    # Pearl and blue-grey viewing deck.
    for x in range(372,401):
        for z in range(-10,46):
            m='polished_andesite'
            if x in (372,373,400) or z in (-10,45):m=edge
            elif z in (-9,44) or x in (374,399):m=teal if (x+z)%6 else light
            elif x in (376,380,381,382):m=navy
            elif x in [384,394]:m=white if z%6 else light
            elif z%8==0 or x in (390,398):m='smooth_stone'
            if x==385 and z in (12,16,24,28,32,40):m=amber
            if x==389 and z in (18,19,20):m=teal
            if x in (376,377,378,379,380) and z in [3,7,9,11,13,15,17,19,21,24,28,32,36,40]:
                f.put(x,8,z,'tinted_glass')
                continue
            f.put(x,6,z,m)
    for z in range(2,42):
        if z in [3,36,24,28,32,40] or z in range(7,22,2):continue
        m=metal
        if z in (2,4,23,25,27,29,31,33,35,37,39,41):m=copper
        if 6<=z<=22:m=teal
        f.put(381,7,z,m)
    for j in range(8):
        z=7+2*j
        sign(f,382,7,z,['输入  D'+str(j),'◆  '+str(1<<j)+'  ◆','亮灯相加','0 — 255'],'light_blue')
    for z,msg,c in [(3,['时钟 Ⅱ','等待灯','两端都灭','可以单步'],'yellow'),(24,['单步','按一次','推进一拍','等两侧灯灭'],'lime'),(28,['连续运行','拉下启动','关闭后','本拍会跑完'],'yellow'),(32,['清流水线','等30秒后单步','再关闭','无效化在途指令'],'red'),(36,['时钟 Ⅰ','执行灯','指令编号','看大屏左侧'],'yellow'),(40,['硬盘写保护','亮灯只读','运行示例时','请保持熄灭'],'pink')]:
        sign(f,382,7,z,msg,c)
    # Common places to stop and read.
    for z in (-10,45):
        for x in range(374,401):
            m=glass if x%5 else ('sea_lantern' if x%10 else 'waxed_cut_copper')
            f.put(x,7,z,m)
    for z in range(-9,45):f.put(400,7,z,glass if z%6 else light)
    for x in [374,399]:
        for z in [-9,44]:
            for h in range(-44,6):
                f.put(x,h,z,metal if h%7 else teal)
                f.put(x-1,h,z,navy if h%7 else light)
    for x in (394,):
        for z in range(11,29):
            for h in range(7,11):
                m=teal if h==7 else navy
                if h==10:m=light if z%4==0 else white
                f.put(x,h,z,m)
    for z,msg,c in [(12,['硅光 32 V3','红石计算机','Java 26.4.1','RISC-V 子集'],'light_blue'),(14,['第 1 步','设输入拉杆','默认 5','灯亮为 1'],'white'),(16,['第 2 步','拉下连续运行','或等两灯灭','按单步'],'yellow'),(18,['第 3 步','第 6 拍回显','第 14 拍加一','最后循环'],'lime'),(20,['原速偏慢','五级流水','推进一拍','可调刻速'],'yellow'),(22,['PC 灯区','权值 8421','加起来是','取指地址'],'white'),(24,['内存 0–12','硬盘 16–28','键盘 32','屏幕 36'],'light_blue'),(26,['编程台','乘坐矿车','-85 -11 -147','键入机器码'],'pink'),(28,['控制台','648 7 18','朝西','请勿拆线'],'light_blue')]:
        sign(f,x-1,9,z,msg,c,'west')
    # Handbook on lectern outside the signal path.
    f.put(386,7,29,teal)
    sign(f,387,7,29,['使用说明','右键翻阅','支持指令','与坐标'],'yellow')
    pages=[
    '硅光 32 V3\n纯红石计算机\n\n面向显示屏，右侧蓝色区为输入，左侧是时钟与硬盘开关。指令编号从 0 开始。\n\n输出以十六进制显示。',
    '运行示例\n\n关闭清流水线和写保护。按权值设置输入，亮灯为 1。拉下连续运行。\n\n第 6 拍回显输入，第 14 拍显示加一，之后循环。',
    '速度\n\n单步推进一拍。单步需等两端时钟灯熄灭。连续运行中可以关闭开关，本拍会完成。\n\n可选加速命令\n/tick rate 200\n恢复用\n/tick rate 20',
    '清流水线和写保护\n\n两灯灭后开启清流水线，等 30 秒，单步一次，两灯灭后关闭。再等 30 秒，可从 0 开始。寄存器和存储保持。\n\n写保护亮起时禁止硬盘写入。两个开关请在时钟空闲时操作。',
    '地址表\n\n内存 0、4、8、12\n硬盘 16、20、24、28\n输入 32，只读\n屏幕 36，只写\n\nLW 和 SW 的基址用 x0。硬盘和内存随存档保存。',
    '指令子集\n\nADD ADDI\nAND ANDI\nOR ORI\nXOR XORI\nLW SW BEQ BNE\n\n寄存器 x0 至 x3。x0 恒为零。分支偏移按字节编码，需四字节对齐。',
    '写程序\n\n停机后乘矿车去编程台，或飞到\n-85 -11 -147\n\nHOME 选择第 0 行，NEXT 选择下一行。先输入八位十六进制机器码，再按 WRITE。写入后地址自动加一。',
    '输入节奏\n\n原速每键间隔 3 秒。最后一键后等 12 秒再写。写完等 10 秒再换行。键盘对面的四盏灯表示编程地址，与 CPU 编号分开。\n\n回控制台\n648 7 18 朝西']
    book={'id':'minecraft:written_book','count':1,'components':{'minecraft:written_book_content':{'title':'硅光 32 V3','author':'RV32','pages':pages}}}
    f.extra.append('setblock 386 8 29 lectern[facing=east,has_book=true]{Book:'+json.dumps(book,ensure_ascii=False,separators=(',',':'))+',Page:0}')



