from panel import *
orange='orange_concrete'
def clock(f,p):
    # u grows west from the master latch, v south. Positive feedback makes
    # a short button press persist until the falling half of the delay loop.
    y=-12
    def w(u,v,s=dust):
        s=s.replace('east','TEMP').replace('west','east').replace('TEMP','west')
        return f.wire(340-u,y,26+v,s,orange)
    for u in [0,8]:w(u,0,'comparator[facing=west,mode=subtract]')
    for u in [-2,-1,1,2,3,4,5,6,7,9,10,11,12]:
        w(u,0,rep('e') if u in (-2,3,6,11) else dust)
    w(1,1,rep('s'));w(1,2)
    for u in range(-1,2):w(u,3)
    w(-1,2);w(-1,1,rep('n'))
    w(4,1,rep('s',4));w(4,2)
    for u in range(4,9):w(u,3,rep('e',4) if u==6 else dust)
    w(8,2);w(8,1,rep('n',4))
    w(0,-1,rep('s'));w(0,-2);w(-1,-2)
    length=84
    for u in [-2,-1,0,1]:w(u,-length)
    for v in range(-1,-length,-1):w(1,v,rep('n',4))
    for v in range(-2,-length,-1):
        w(-2,v,rep('s',4) if v not in (-2,-6) else dust)
    # key and toggle wired OR
    def lead(z,back=False):
        a=[(380,7,z),(378,7,z),(369,-2,z),(365,-2,z),(355,-12,z),(348,-12,z)]
        if back:a=a[::-1]
        line(f,a,orange,14,[1] if not back else [31])
    panel={}
    for z,n,kind in [(24,'step','stone_button'),(28,'auto','lever'),(32,'home','lever')]:
        lead(z)
        f.put(381,7,z,'polished_blackstone')
        panel[n]=f.put(381,8,z,kind+'[face=floor,facing=east]')
    for z in [24,28]:
        line(f,[(348,y,z),(345,y,z),(345,y,26),(342+1,y,26)],orange,extra=[1])
    # RUN and recovery indicators. A new STEP is allowed when both are off.
    w(-3,-6,rep('w'));w(-4,-6)
    line(f,[(344,y,20),(345,y,20),(345,y,3),(348,y,3)],orange)
    w(-2,3,rep('w'));w(-3,3)
    line(f,[(343,y,29),(343,y,36),(348,y,36)],orange,extra=[2])
    for z,n in [(3,'cool'),(36,'work')]:
        lead(z,True);panel[n]=f.put(381,7,z,'redstone_lamp')
    # External phase A. In parallel the PC shadow and data writeback latch settle.
    def data_clk(x,z):
        line(f,[(x,y,26),(x,y,z),(206,y,z)],orange,extra=[1])
        f.rise(206,y,z,16,-1)
        line(f,[(206,4,z),(R,4,z)],orange,extra=[1])
    data_clk(330,C_A)
    # Delay from capture to commit.
    for x in range(327,293,-1):f.wire(x,y,26,rep('w',4),orange)
    f.wire(293,y,26,dust,orange)
    data_clk(293,C_B)
    # Shadow and current PC lock strobes. Reset selects 0 at the shadow input.
    def pc_line(x,z,h,xx,extra_wait):
        path=[(x,y,26),(x,y,z),(128,y,z)]
        line(f,path,orange,extra=[1])
        for i in range(1,extra_wait+1):f.wire(128-i,y,z,rep('w',4),orange)
        left=128-extra_wait
        pts=[(left-1,y,z),(left-4,y,z)]
        for j in range((y-h)//4):
            xx0,hh,_=pts[-1];pts+=[(xx0-4,hh-4,z),(xx0-8,hh-4,z)]
        pts+=[(xx,h,z)]
        line(f,pts,orange)
    pc_line(328,-16,-40,-18,1)
    pc_line(293,-8,-36,-16,28)
    for n,x,h,start in [('tmp',-18,-40,-16),('p',-16,-36,-8)]:
        taps=[p.rows[n+str(k)] for k in range(4)]
        rs=boosts(start,max(taps),taps,10)
        for z in range(start,max(taps)+1):f.wire(x,h,z,rep('s') if z in rs else dust,orange)
        for z in taps:
            f.wire(x+1,h,z,rep('e'),orange)
            if h==-40:
                for i in range(-16,-10):f.wire(i,max(-40,-40+i+15),z,dust,orange)
            else:
                for i in range(-14,-10):f.wire(i,h,z,dust,orange)
            f.wire(-10,PC,z,rep('e'),orange);f.put(-9,PC,z,'smooth_quartz')
            f.put(-8,PC,z,'redstone_wall_torch[facing=east]')
            f.wire(-7,PC,z,dust,orange)
    # Reset control goes around the processor at a separate altitude.
    line(f,[(348,y,32),(346,y,32),(346,y,46),(339,y,46),(332,-19,46),(328,-19,46),(321,-26,46),(317,-26,46),(313,-30,46),(28,-30,46),(28,-30,40),(-13,-30,40),(-13,PC,46),(-13,PC,48),(-11,PC,48)],orange,14,[1])
    f.wire(-10,PC,48,rep('e'),orange);f.put(-9,PC,48,'smooth_quartz')
    f.put(-8,PC,48,'redstone_wall_torch[facing=east]');f.wire(-7,PC,48,dust,orange)
    f.b[207,-12,428]=rep('w')
    f.b[-18,-40,-15]=rep('s')
    panel.update(master=(339,y,26),pulse=(331,y,26),enable=(293,y,26))
    return panel
def whole(words,num=32):
    f,a,d,r,p=core(words,num)
    lamps=display(f,a);kbd=keyboard(f,a);panel=clock(f,p)
    return f,a,d,r,p,lamps,kbd,panel
if __name__=='__main__':
    from program import demo
    f,*args=whole(demo,8);f.info()



