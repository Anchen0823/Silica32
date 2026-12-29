from siteplan import *
def prombay(f):
    # 16 editing aisles. Stand at floor level on the marked stripe.
    for x in range(-3,140):
        for z in range(70,139):
            s=navy
            if x<=3 or x>135:s=tile if z%4 else metal
            elif x%16==6:s=teal
            elif z%4==3:s='smooth_stone' if (x-6)//16%2==0 else 'polished_andesite'
            if x%4==1 and z%4==2:s=glow if x%16==9 else copper
            if z%4==3 and x in (0,4,135):s=light
            f.put(x,-22,z,s)
    for j in range(16):
        z=74+4*j
        # Signed little-endian bit numbering, levers face east
        sign(f,1,-21,z,['行 '+str(j),'PC = '+str(j*4),'预装指令',format(demo[j],'08X')],'yellow','south',False)
        for i in range(32):
            x=9+i*4
            f.put(x,-21,z-1,navy)
            sign(f,x,-21,z,['位 '+str(i),'BIT '+str(i),'断开 1','通电 0'],'light_blue' if (i//4)%2 else 'white','south')
    for x in (-2,138):
        for z in [71,137]:
            for h in range(-44,-22):f.put(x,h,z,metal if h%6 else light)
    for z in (74,90,106,122,134):
        for h in range(-21,-17):f.put(-3,h,z,teal if h!=-17 else light)
        sign(f,-4,-20,z,['程序盘','共 16 条指令','每条 32 位','断开写 1'],'yellow','west')
def fac(f):
    # Writable cells replace the original floor
    # Exposed rack, subdivided into banks of 8 slices. No conductor passes
    # through a decorative member. Rails are kept clear of carries and ports.
    def add(x,y,z,s):f.b[x,y,z]=s
    marks=[-5,65,84,106,182,201,258,314,382,443]
    def tint(z):
        if z<65:return amber
        if z<85:return 'lime_concrete'
        if z<106:return 'purple_concrete'
        if z<182:return 'green_concrete'
        if z<258:return teal
        if z<314:return 'light_blue_concrete'
        if z<382:return 'red_concrete'
        return copper
    for x in [-14,82]:
        for z in marks:
            for y in range(15,278):
                add(x,y,z,metal if (y-16)%8 else light)
                add(x,y,z+1,tint(z))
                if (y-16)%64 in (0,1,2):add(x+(-1 if x<0 else 1),y,z,white)
        for h in [16,80,144,208,274]:
            for z in range(-5,445):
                add(x,h,z,tile if z%8 else light)
                add(x,h-1,z,tint(z))
        for z in [182,258,382,443]:
            for y in range(-44,15):add(x if x==-14 else 82,y,z,metal if y%10 else glow)
    for x in range(-14,83):
        for z in (-5,443):
            for h in [16,80,144,208,274]:
                add(x,h,z,tile if x%10 else light)
                add(x,h-1,z,teal)
    # Signs for visitors looking east at the memory and ALU.
    for z,n,c in [(18,'IO',glow),(68,'RAM',light),(87,'DISK',glow),(193,'REG',light),(274,'IMM',light),(340,'ALU',glow),(416,'CPU',light)]:
        for xx in range(z-2,z+len(n)*4+1):
            for h in range(23,31):add(-15,h,xx,black if h not in (23,30) else tint(z))
        glyph(f,-15,29,z,n,c,1)
    for z in range(-6,446):
        for x in range(-24,-15):
            add(x,17,z,navy if x in (-24,-16) else 'polished_andesite' if x!=-21 else teal)
        if z%12==0:add(-24,18,z,light)
    for z,n,msg in [(21,'输入和显示','8 位数字端口'),(71,'随机存取内存','0  4  8  12'),(90,'硬盘','16  20  24  28'),(194,'寄存器','x1  x2  x3'),(274,'立即数','12 位符号扩展'),(340,'运算器','跨层进位'),(420,'写回','32 位缓冲')]:
        sign(f,-17,18,z,[n,msg,'每层 1 位','向上为高位'],'yellow','west',False)
    # Tips at the corners of the inspection deck.
    for z in [0,100,200,300,400]:
        sign(f,-23,18,z,['主控制台','392  7  18','编程台','-85 -11 -147'],'light_blue','east',False)
    for z in range(2,42):
        if z in [3,7,9,11,13,15,17,19,21,24,28,32,36,40]:continue
        for x in range(376,381):add(x,8,z,'tinted_glass')
    # Careful not to overbuild control circuits below the rack feet.
def compose():
    f,a,d,r,p,lamps,kbd,panel=whole(demo)
    f.b.update(upgrades(f,p).b)
    console(f)
    s=Fab();fac(s)
    overlaps=set(f.b)&set(s.b)
    if overlaps:
        print(len(overlaps),[(k,f.b[k],s.b[k]) for k in sorted(overlaps)[:25]])
        for x,y,z in overlaps:
            assert y<15 and x in (-14,82)
        for x,y,z in list(s.b):
            if x in [-14,82] and y<15 and y!=-22 and z in [-5,65,182,258,382,443]:del s.b[x,y,z]
    return f,s
if __name__=='__main__':
    f,s=compose()
    s.info()
    if 'build' in sys.argv:
        print(batch(tickets(s)+['tick rate 2000','@wait 40'],'extrachunks')[-250:])
        s.build(120,False,'factory',False)
        print(mc.run(['setworldspawn 392 7 18 90 -10','data get block 9 -21 74','save-all flush']))


