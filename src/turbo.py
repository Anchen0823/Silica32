"""Silica v2 hardware clock. Call turbo(f) after generating the original clock."""
from fab import rep,xyz
# Delay units are redstone ticks. One period includes two feedback traversals,
# each with a comparator and one terminating 1-tick repeater, or 1400 GT.
RING=348
WRITE=80
ADVANCE=50
PERIOD=4*(RING+2)
def delays():
    taps=[(339,-12,z) for z in range(25,-58,-1)]+[(342,-12,z) for z in range(-57,24) if z!=20]
    commits=[(x,-12,26) for x in range(327,293,-1)]
    updates=[(x,-12,-8) for x in range(127,99,-1)]
    for pts,total in ((taps,RING),(commits,WRITE),(updates,ADVANCE)):
        assert len(pts)<=total<=len(pts)*4
        for i,pt in enumerate(pts):
            d='n' if pt[0]==339 else 's' if pt[0]==342 else 'w'
            yield pt,d,total//len(pts)+int(i<total%len(pts))
def turbo(f):
    cmds=[]
    for pt,d,delay in delays():
        old=f.b[pt]
        assert old in (rep(d,4),rep(d,delay)),(pt,d,delay,old)
        if old!=rep(d,delay):
            f.b[pt]=rep(d,delay)
            cmds.append('@put '+xyz(pt)+' '+f.b[pt])
    return cmds

