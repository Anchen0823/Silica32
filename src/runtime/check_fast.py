"""Local smoke and differential test. Use exclusively on a fresh FastQA world.
Run python -B mc.py start FastQA, then in a second shell run this script,
and finish with python -B mc.py stop. Tests build a small disposable circuit.
"""
import json
import sys
import time

import mc

AREA = "-960 -992 959 991"
LANES = [(x,z) for x in (-951,-7,927) for z in (-981,0,980)]
DUST = "redstone_wire"


def run(commands, show=False):
    start = time.monotonic()
    result = mc.run(commands, timeout=600)
    elapsed = time.monotonic() - start
    if not result.strip().endswith("errors=0"):
        raise AssertionError([v for v in result.splitlines() if v.startswith("ERROR")][:8])
    if show:
        for line in result.splitlines():
            if not line.startswith("BLOCK "):
                print(line, flush=True)
    return result, elapsed


def build():
    cells = {}
    sample = []
    for x,z in LANES:
        def wire(dx,state=DUST,h=20,dz=0):
            cells[x+dx,h-1,z+dz] = "smooth_stone"
            cells[x+dx,h,z+dz] = state
            sample.append((x+dx,h,z+dz))
        wire(0,"stone_button[face=floor]")
        for i in (1,2,3,5,7,8):
            wire(i)
        for i,d in ((4,2),(6,1),(9,3)):
            wire(i,f"repeater[facing=west,delay={d}]")
        wire(6,"lever[face=floor]",dz=-2)
        wire(6,"repeater[facing=north]",dz=-1)
        wire(10,"redstone_torch",21)
        wire(10,h=23)
        for i in range(11,22):
            wire(i,{11:"repeater[facing=west]",19:"comparator[facing=west]",
                    21:"repeater[facing=west,delay=4]"}.get(i,DUST),23)
        wire(22,"redstone_lamp",23)
    cmds = [f"@quiet {x} {y} {z} {s}" for (x,y,z),s in cells.items()]
    cmds += [f"@refresh {x} {y} {z}" for (x,y,z),s in cells.items() if s==DUST]
    cmds += [f"@update {x} {y} {z}" for x,y,z in cells]
    run(cmds+["@wait 80","@stats"],True)
    return [f"@read {x} {y} {z}" for x,y,z in sample]


def capture(probes,mode,points):
    cmds=["@stats"]
    prev=0
    for t in points:
        if t!=prev:
            step = "@wait" if mode=="mixed" and t%3==0 else ("@fast" if mode=="mixed" else mode)
            cmds.append(f"{step} {t-prev}")
        if t==0:
            cmds.extend(f"@use {x} 20 {z}" for x,z in LANES)
        elif t in (12,32):
            cmds.extend(f"@use {x+6} 20 {z-2}" for x,z in LANES)
        cmds.extend(probes)
        prev=t
    lines,elapsed = run(cmds+["@stats"],True)
    rows = {}
    for line in lines.splitlines():
        if line.startswith("BLOCK "):
            _,t,x,y,z,state=line.split()
            rows[int(t),int(x),int(y),int(z)] = state
    assert len(rows)==len(points)*len(probes)
    print(mode, "readings",len(rows),"seconds",round(elapsed,3),flush=True)
    return rows


def burst():
    """Exceed the vanilla per-tick drain limit by four isolated repeaters."""
    positions = [((i % 256)*3-384, (i//256)*3-384) for i in range(65540)]
    def prepare():
        for x,z in positions:
            yield f"@quiet {x} 39 {z} smooth_stone"
            yield f"@quiet {x} 40 {z} repeater[facing=west]"

    def drive(on, mode):
        for x,z in positions:
            yield f"@quiet {x-1} 40 {z} "+("redstone_block" if on else "air")
        for x,z in positions:
            yield f"@update {x-1} 40 {z}"
        yield "@stats"
        for _ in range(3):
            yield mode+" 1"
            yield "@stats"
        for x,z in positions:
            yield f"@expect {x} 40 {z} repeater[powered={str(on).lower()}]"

    run(prepare(),True)
    for on,mode in ((True,"@fast"),(False,"@wait")):
        output,_ = run(drive(on,mode),True)
        pending = [int(l.split(" pending=")[1].split()[0])
                   for l in output.splitlines() if l.startswith("STATS")]
        assert pending==[65540,65540,4,0],pending
    print("PASS: 65,536 vanilla drain cap, 4 spillover events, 131,080 checks")


def main():
    if json.loads(mc.state.read_text())["name"] != "FastQA" or not mc.running():
        raise RuntimeError("Only run this test on the FastQA test world")
    if "--reload" not in sys.argv:
        run(["tick rate 2500","gamerule minecraft:random_tick_speed 0","@load "+AREA],True)
    run(["@sync 5000","@tickets "+AREA,"@stats gc"],True)
    if "--burst" in sys.argv:
        burst()
        return
    probes = build()
    points = list(range(81))
    reference = capture(probes,"@wait",points)
    for x,z in LANES:
        for point,flag in [((x,20,z),"powered"),((x+6,20,z),"locked"),
                           ((x+6,20,z),"powered"),((x+10,21,z),"lit"),
                           ((x+19,23,z),"powered"),((x+22,23,z),"lit")]:
            states = {f"{flag}=true" in reference[t,*point] for t in points}
            assert len(states)==2, (point,flag)
    for mode,times in (("@fast",points),("@fast",[0,7,12,24,32,42,57,80]),("mixed",points)):
        current = capture(probes,mode,times)
        for loc,state in current.items():
            assert reference[loc]==state,(mode,loc,reference[loc],state)
    for mode in ("@wait","@fast"):
        _,elapsed = run([f"{mode} 512","@stats"],True)
        print(mode,"idle 512gt",round(elapsed,3),"seconds")
    print("PASS: full-tick, fast, mixed and event-skipping traces agree.")


if __name__=="__main__":
    main()
