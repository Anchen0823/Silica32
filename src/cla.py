"""Four-bit carry-lookahead on stacked slices. gen is the active-low bit generate."""
from fab import Fab, Grid

RIGHT = 194
PG = [444,448,452,456,460,464]
BC = [496,504]

def adder(g,i):
    assert g.right==RIGHT and 0<=i<32
    j=i%4
    def N(n,*args,z,x):
        g.colors[n]='red_concrete'
        return g.nand(n,*args,z=z,x=x)
    def tap(n,z):
        g.colors[n]='orange_concrete'
        return g.inp(n,z,right=True)
    # Slices j=0..2 send positive bit P/G to all higher slices in the group.
    # The vertical taps are independent, so no intermediate bit sum or carry
    # is needed before the top slice can resolve the entire group's output.
    P=[tap('cla_p'+str(k),PG[k]) for k in range(j)]
    G=[tap('cla_g'+str(k),PG[3+k]) for k in range(j)]
    if j<3:
        inv=N('cla_np','prop',z=440,x=116)
        g.out(N('cla_p'+str(j),inv,z=PG[j],x=128),True)
        g.out(N('cla_g'+str(j),'gen',z=PG[3+j],x=124),True)
    P.append('prop')
    parity=(i//4)%2
    carry=tap('cla_block',BC[parity])
    if j==3:
        # G[3:0] = G3 + P3 G2 + P3 P2 G1 + P3 P2 P1 G0
        terms=[N('cla_c4_t'+str(k),G[k],*P[k+1:],z=468+4*k,x=132+4*k) for k in range(3)]
        gc=N('cla_gg','gen',*terms,z=480,x=144)
        ngc=N('cla_ngg',gc,z=484,x=160)
        np=N('cla_ngp',*P,z=488,x=148)
        gp=N('cla_gp',np,z=492,x=156)
        arm=N('cla_pass',gp,carry,z=500,x=180)
        cout=N('cla_cout',ngc,arm,z=BC[1-parity],x=184)
        g.out(cout,True)
    # For each local sum, form only its own full prefix expression.
    if j:
        terms=[N('cla_t'+str(k),G[k],*P[k+1:j],z=508+4*k,x=168+4*k) for k in range(j)]
        last=N('cla_low',carry,*P[:j],z=520,x=164)
        cin=N('cin',*terms,last,z=524,x=152)
    else:
        cin=carry
    half=N('cla_h','prop',cin,z=528,x=120)
    l=N('cla_l','prop',half,z=532,x=112)
    r=N('cla_r',cin,half,z=536,x=136)
    return N('sum',l,r,z=540,x=108)

def link(f,lanes):
    # Upward glass risers, one redstone tick per 8m. Alternating block
    # carries let a group receive C_in and drive its own C_out at once.
    for i,g in enumerate(lanes):
        y=g.y
        if i:assert y==lanes[i-1].y+8
        j=i%4
        steps=min(3-j,len(lanes)-1-i)
        if steps:
            for z in [PG[j],PG[3+j]]:
                f.rise(RIGHT,y,z,8*steps,d=-1,mat='orange_stained_glass')
        if j==3 and i+1<len(lanes):
            f.rise(RIGHT,y,BC[1-((i//4)%2)],8*min(4,len(lanes)-1-i),d=-1,mat='red_stained_glass')


