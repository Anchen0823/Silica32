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
    panel.update(master=(339,y,26),pulse=(331,y,26))
    return panel
