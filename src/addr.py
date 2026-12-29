"""16-row one-hot hardware programmer. Pure redstone dual-register ring."""
from fab import Fab,rep,dust,torch
def address(f,remote=False):
    base='cyan_concrete'
    writecol='orange_concrete'
    control='yellow_concrete'
    memory='purple_concrete'
    R='comparator[facing=west,mode=subtract]'
    def w(x,y,z,s=dust,m=base):return f.wire(x,y,z,s,m)
    def u(x,z,s=dust):return w(x,-2,z,s,control)
    def gate(x,z):
        u(x-1,z-2,rep('e'))
        f.put(x,-2,z-2,'smooth_quartz')
        f.put(x,-1,z-2,torch)
        f.put(x,0,z-2,'smooth_quartz')
        w(x,0,z-1,rep('s'),control)
    def straight(x1,x2,z,reps,y=0,m=base):
        d=1 if x2>x1 else -1
        for x in range(x1,x2+d,d):
            w(x,y,z,rep('e' if d==1 else 'w') if x in reps else dust,m)
    state={'write':[],'read':[],'a':[],'b':[],'lights':[]}
    for i in range(16):
        z=i*4
        for x in [-49,-38,-24,-7]:gate(x,z)
        for v in [-49,-7]:
            if v==-49 and i==0:w(v,0,z)
            else:w(v,0,z,R)
        for x,n in [(-38,'a'),(-24,'b')]:
            state[n].append(w(x,0,z,rep('e'),'gold_block'))
        straight(-53,-50,z,[-52,-50])
        straight(-48,-39,z,[-47])
        straight(-37,-25,z,[-31])
        straight(-23,-8,z,[-21,-16,-9])
        straight(-6,0,z,[-5,-1],m=writecol)
        state['write'].append((0,0,z))
        # Return from committed stage to next shadow stage.
        for h in range(1,5):w(-20,h,z+h,dust,memory)
        if i<15:
            straight(-21,-57,z+4,[-23,-33,-43,-54],4,memory)
        else:
            straight(-21,-64,64,[-23,-33,-43,-54],4,memory)
            for j in range(63,-5,-1):w(-64,4,j,rep('n') if j%11==6 or j==-2 else dust,memory)
            straight(-63,-54,-4,[-57],4,memory)
        if i==0:
            for j in range(1,5):w(-54,4-j,-4+j,dust,memory)
        else:
            for j in range(1,5):w(-57-j,4-j,z,dust,memory)
            w(-61,0,z+1,dust,memory);w(-53,0,z+1,dust,memory)
            straight(-61,-53,z+2,[-59],0,memory)
        # Ascend read state to the second port bank and binary encoder.
        for j in range(1,9):w(-15,j,z-j%2,dust,'lime_stained_glass')
        w(-14,8,z,rep('e'),base)
        w(-13,8,z)
        for j in range(1,5):w(-13,j+8,z-j%2,dust,'lime_stained_glass')
        straight(-12,0,z,[-12,-1],12)
        state['read'].append((0,12,z))
        straight(-14,-39,z,[-14,-25,-37],12)
        for j in range(4):
            if not i>>j&1:continue
            x=-20-6*j
            w(x,12,z+1,rep('s'),writecol)
            for h in range(3):w(x-h,12+h,z+2,dust,writecol)
    for j in range(4):
        x=-23-j*6
        for z in range(-48,63):
            s=rep('n') if z in (-47,-38,-29,-20,-11,-3) or z>=0 and z%8==3 else dust
            w(x,15,z,s,writecol)
        state['lights'].append((x,15,-48))
    # Shared phase buses.
    for x,start in [(-51,-16),(-40,-31),(-26,-21),(-9,-33)]:
        for z in range(start,59):
            s=rep('s') if z in (-30,-17,-9) or z>=0 and z%8==3 else dust
            u(x,z,s)
    # A -> B delay. Committed stage can only change after A closes.
    for x in range(-39,-25):
        u(x,-22,rep('e',4) if x in [-39,-38,-37,-36] else dust)
    # Inputs, isolated wired OR and write branch
    for x in (-44,-40,-36):
        u(x,-48);u(x,-47,rep('s'));u(x,-46)
    for z in range(-45,-31):
        if z<=-34:u(-44,z,rep('s') if z==-40 else dust)
        u(-40,z,rep('s') if z==-39 else dust)
    for x in range(-43,-40):u(x,-34,rep('e') if x==-42 else dust)
    for x in range(-36,-8):u(x,-45,rep('e') if x in [-33,-22,-11] else dust)
    for z in range(-44,-33):u(-9,z,rep('s') if z==-38 else dust)
    for x in range(-10,-40,-1):u(x,-34,rep('w') if x in (-10,-20,-30,-38) else dust)
    # HOME assertions also keep the returning bits low through A close.
    for x in range(-45,-52,-1):u(x,-43,rep('w') if x==-45 else dust)
    for z in range(-42,-18):
        u(-51,z,rep('s') if z in (-38,-28,-20) else dust)
    for x in range(-52,-56,-1):
        u(x,-38+1,rep('w') if x==-52 else dust)
        u(x,-24,rep('e') if x==-52 else dust)
    for z in range(-36,-24):u(-55,z,rep('s',2) if z in [-33,-32,-31] else dust)
    f.put(-51,-2,-18,'smooth_quartz')
    f.put(-51,-2,-17,'redstone_wall_torch[facing=south]')
    state['inputs']={n:(x,-2,-48) for n,x in [('home',-44),('next',-40),('write',-36)]}
    if not remote:
        for n,(x,y,z) in state['inputs'].items():
            f.put(x,y,z-1,'polished_blackstone')
            state[n+'_button']=f.put(x,y+1,z-1,'stone_button[face=floor]')
        for x,y,z in state['lights']:f.put(x,y,z-1,'redstone_lamp')
    return state



