from fab import *
# Logical coordinates prior to site placement.
ROM=-20; PC=-36; DEC=4; BITS=20; R=194
X=74
def keys(st,i):return [st+str(j) for j in range(i)]
REG=keys('x',4)[1:]
MEM=keys('m',9)
IMM=keys('i',12)
def alu(f,i):
    g=Grid(f,BITS+8*i,right=X);I=g.inp;N=g.nand
    ctrl=[]
    def C(n):
        ctrl.append(n);return I(n)
    def bank(names,neg):
        for n in names:
            g.row(n);ctrl.append(n)
        g.bank(names,neg)
    # Physical ports. Each output bit has its own path down to the front panel.
    for j in range(8):
        if i==j:N('video','m8',z=j*4);g.out('video',True,x=R)
    if i<8:I('key',32+4*i,True,x=R)
    if 60 not in g.rows.values():g.row('_pad',60)
    for n in MEM:
        if n=='m0':
            N('negB','B');g.row('_space')
        if n=='m8' and i>=8:g.row(n);continue
        g.row(n);ctrl.append(n)
    g.bank(MEM if i<8 else MEM[:-1],'negB')
    for j in range(9):
        C('rd'+str(j))
        if j<8 or i<8:N('ng'+str(j),('m'+str(j) if j<8 else 'key'),'rd'+str(j))
        else:g.row('_ng')
    N('load',*keys('ng',9 if i<8 else 8))
    N('nw','W')
    g.row('_p')
    bank(REG,'nw')
    for j in range(1,4):
        for p in 'AB':
            C(p+str(j));N('n'+p+str(j),'x'+str(j),p+str(j))
    N('A',*keys('nA',4)[1:]);N('B',*keys('nB',4)[1:])
    for k,s in enumerate(IMM):
        if k==min(i,11):C(s)
        else:g.row(s);ctrl.append(s)
    # Select rs2 or sign-extended imm12.
    C('useI');C('useB')
    N('ii','i'+str(min(i,11)),'useI');N('bb','B','useB');N('T','ii','bb')
    # Bitwise sum, propagate and generate. Carry crosses to the next floor.
    N('gen','A','T',x=40)
    N('a1','A','gen');N('b1','T','gen')
    N('prop','a1','b1',x=36)
    I('cin',right=True)
    N('half','prop','cin',x=48)
    N('cout','half','gen',x=56);g.out('cout',True)
    N('h1','prop','half');N('h2','cin','half');N('sum','h1','h2')
    N('and','gen');N('or','na','nt');N('na','A');N('nt','T')
    # prop is A XOR rs2 for a branch.
    g.out('prop',True,x=R)
    for n in ['sum','and','or','prop','load']:
        C('op'+n);N('s'+n,n,'op'+n)
    N('D','ssum','sand','sor','sprop','sload');N('nd','D');g.row('_p2')
    bank(['W'],'nd')
    for n in MEM:g.colors[n]='green_concrete' if n in MEM[:4] else 'purple_concrete' if n!='m8' else 'yellow_concrete'
    for n in REG+['A','B','W']:g.colors[n]='cyan_concrete'
    for n in ['cout','cin','sum','half','gen','prop']:g.colors[n]='red_concrete'
    g.ctrl={n:g.rows[n] for n in ctrl}
    g.draw()
    if i<31:
        z=g.rows['cout']
        assert z==g.rows['cin']+8
        for j in range(1,9):f.wire(X,g.y+j,z-j,dust,'pink_stained_glass')
    return g
def alubank(f,num=32):
    lanes=[alu(f,i) for i in range(num)]
    ctrl=lanes[0].ctrl
    for n,z in ctrl.items():
        high=7 if n=='m8' else min(num-1,int(n[1:])) if n in IMM[:-1] else num-1
        f.rise(-6,DEC,z,BITS-DEC+8*high)
    return lanes
if __name__=='__main__':
    f=Fab();gs=alubank(f,10);print(gs[0].rows,gs[0].stations,gs[0].ctrl);f.info()




