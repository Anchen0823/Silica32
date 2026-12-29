from studio import *
from factory import fac
import json
def lab(f,h):
    # Programming hall. South wall for the address bus, north for the readback display.
    for x in range(-124,-46):
        for y in range(-7,9):
            if (x,y,-213) in f.b:continue
            s=black
            if y in (-7,8) or x in (-124,-47):s=metal
            if y in (-6,7) or x in (-123,-48):s=teal if x%7 else light
            if (x+53)%8==0 and -5<=y<=5:s=navy
            if x==-85 and -5<=y<=5:s=copper
            f.put(x,y,-213,s)
    for x in [-124,-123,-48,-47]:
        for y in range(-44,10):
            if (x,y,-212) not in f.b:f.put(x,y,-212,light if y%7==0 else edge)
    for x in range(-124,-46):
        f.put(x,9,-213,white)
        for y in [-7,8]:
            if (x,y,-212) not in f.b:f.put(x,y,-212,glow if x%8 in [2,3] else metal)
    for x in range(-97,-77):
        for z in range(-124,-97):
            s='polished_andesite'
            if x in [-97,-78] or z in [-124,-98]:s=teal
            if x in (-94,-85):s=light if z%6==0 else teal
            if x==-90:s=white
            if (x,-12,z) not in f.b:f.put(x,-12,z,s)
    # No physical link from address displays to button wires.
    for z in range(-157,-136):
        for y in range(-11,-4):
            if (-92,y,z) in f.b:continue
            m=metal if y in (-11,-5) else navy
            if z in (-157,-137):m=copper
            if y==-5 and z%4==0:m=light
            f.put(-92,y,z,m)
    for i in range(4):
        sign(f,-91,-8,-154+i*4,['地址位 '+str(i),'权值 '+str(1<<i),'亮灯相加','0 … 15'],'yellow')
    for z,t,c in [(-151,['HOME','选择第 0 行','只改编程地址'],'light_blue'),(-147,['NEXT','前进一行','不写入'],'white'),(-143,['WRITE','写入并前进','等 10 秒'],'lime')]:
        sign(f,-91,-9,z,t,c)
    for z,msg,c in [
        (-155,['操作前停机','等时钟灯灭','先选地址','再输数据'],'white'),
        (-139,['读回屏','看北面大屏','选行后等','约 45 秒'],'yellow')]:
        sign(f,-91,-9,z,msg,c)
    for z in (-154,-149,-144,-139):
        f.b[-89,-12,z]=amber
    for x in range(-97,-78):
        for z in range(-185,-178):
            f.put(x,-12,z,white if z==-182 else navy if x%4 else teal)
    for z in (-173,-142,-101):
        for x in (-96,-80):
            for y in range(-44,-12):
                if (x,y,z) not in f.b and abs(z+142)>10 and x==-96:f.put(x,y,z,metal if y%8 else light)
    for z in range(-184,-157):
        if z%2==0:f.put(-96,-11,z,glass)
    # Guide and address sample.
    for z in range(-170,-159):
        for y in range(-11,-7):
            f.put(-95,y,z,teal if y==-11 else (light if z%4==0 else white) if y==-8 else navy)
    for z,msg,c in [
        (-169,['硅光 32 V3','硬件编程台','八位读回屏','朝北看'],'yellow'),
        (-167,['示例','把加一改加三','HOME 后','按两次 NEXT'],'light_blue'),
        (-165,['第 2 行','原值','00108113','键入新值'],'white'),
        (-163,['00308113','先按三个 0','再按 08113','每键等 3 秒'],'lime'),
        (-161,['最后等 12 秒','按 WRITE','自动加一行','返回运行'],'yellow')]:
        if z==-163:msg=['00308113','依次按 0030','再按 8113','每键等 3 秒']
        sign(f,-94,-9,z,msg,c)
    # Corner sign visible from spawn.
    for z,msg in [(-121,['乘车去 CPU','沿地面白线','往南走','到站台']),(-118,['CPU 控制台','648  7  18','面向西','自动运行']),(-115,['编程台','-85 -11 -147','朝东是键盘','朝西是写入'])]:
        f.put(-80,-11,z,teal);f.put(-80,-10,z,metal);sign(f,-81,-10,z,msg,'light_blue','west')
def transit(f):
    # Single shuttle; a button starts the carriage from either terminus.
    stops=((-89,-11,-104),(396,7,3))
    for x in range(-89,396):
        h=-11+max(0,min(x+76,32))
        st='ascending_east' if -76<=x<-44 else 'east_west'
        if x in (-88,395):
            rail='rail[shape=east_west]'
        else:rail='powered_rail[shape='+st+',powered='+('false' if x<-88 else 'true')+']'
        if (x,h-1,-104) not in f.b:f.put(x,h-1,-104,'redstone_block' if x>=-87 else metal)
        elif x>=-87:f.b[x,h-1,-104]='redstone_block'
        f.put(x,h,-104,rail)
        if x>=-77:
            for z in [-103,-105]:
                if (x,h-1,z) not in f.b:f.put(x,h-1,z,light if x%15==0 else metal)
    f.put(396,20,-104,metal)
    f.put(396,21,-104,'rail[shape=south_west]')
    for z in range(-103,4):
        h=21-min(14,max(0,z+55))
        st='ascending_north' if -54<=z<=-41 else 'north_south'
        rail='rail[shape=north_south]' if z in (-103,2) else 'powered_rail[shape='+st+',powered='+('false' if z>2 else 'true')+']'
        f.b[396,h-1,z]='redstone_block' if z<2 else metal
        f.b[396,h,z]=rail
        if z<=-10:
            for x in [395,397]:
                f.b[x,h-1,z]=metal if z%15 else light
                f.b.pop((x,h,z),None)
    for (x,y,z),n,t in zip([(-90,-11,-104),(396,7,4)],['cpu','programmer'],['前往 CPU','前往编程台']):
        f.put(x,y,z,copper);h=f.put(x,y+1,z,'stone_button[face=floor]')
        f.points[n]=h
        offset=2 if x<0 else -2
        sign(f,x+offset,y,z+2,[t,'右键上车','按车尾按钮','Shift 下车'],'yellow','west' if x>0 else 'north',False)
    return stops
def entire():
    f,h=combined()
    console(f)
    frame=Fab();fac(frame)
    for pt,s in frame.b.items():
        if pt not in f.b:f.b[pt]=s
    f.extra+=frame.extra
    lab(f,h)
    h['stops']=transit(f)
    return f,h
if __name__=='__main__':
    f,h=entire();f.info();print('chunks',len(tickets(f)))

