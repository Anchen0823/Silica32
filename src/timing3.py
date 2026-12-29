"""Static timing for the two-phase Redstone Pipe. All delays are game ticks.

Run python -B timing3.py --phase 250 --width 22 --period 2100 --paths
The clock references are the two dust nodes at the feet of the risers. A
symmetric input repeater before those references cancels in the differences.
Setup checks require D stable by local MA *opening*, not by its closing edge.
Hold checks assume the earliest SL output propagates along each possible fanout.
This structural analysis includes false paths and assumes stable panel inputs,
working dust signal strength, no torch burnout, and no extra server tick lag.
"""
import argparse
from collections import defaultdict
from graphlib import TopologicalSorter
from heapq import heappop, heappush
from functools import cache

import issue

@cache
def delay(block):
    if block.startswith("repeater"):
        return 2 * int(block.split("delay=")[1][0])
    if block.startswith("redstone_torch"):
        return 2
    if block == issue.dust:
        return 0
    raise ValueError(block)

DIR = {(1,0):"west",(-1,0):"east",(0,1):"north",(0,-1):"south"}

def trace_wire(blocks, start, limit):
    """Shortest propagation through the external wires, including glass risers,
    downward solid spirals and the clock trunks. Do not pass through logic gates."""
    best = {start:0}
    queue = [(0,start)]
    while queue:
        d,p = heappop(queue)
        if d != best[p]:
            continue
        x,y,z = p
        wire = blocks[p]
        is_dust = wire == issue.dust
        for (dx,dz), facing in DIR.items():
            xx,zz = x+dx,z+dz
            if not limit(xx):
                continue
            if not is_dust and facing not in wire:
                continue
            for dy in ((0,1,-1) if is_dust else (0,)):
                q = xx,y+dy,zz
                other = blocks.get(q,"")
                if dy:
                    if other != issue.dust:
                        continue
                    # Dust can ascend transparent blocks, but cannot descend them.
                    roof = blocks.get((x,y+1,z) if dy>0 else (xx,y,zz),"")
                    if roof and "glass" not in roof:
                        continue
                    if dy<0 and "glass" in blocks[x,y-1,z]:
                        continue
                elif other != issue.dust and not (other.startswith("repeater") and facing in other):
                    continue
                t = d + delay(other)
                if t < best.get(q,10**9):
                    best[q] = t
                    heappush(queue,(t,q))
    return best

class Timing:
    def __init__(self,f,h):
        self.f = f
        self.grids = {k.upper():h[k] for k in ("p","r","d","u")}
        self.grids.update({f"A{i:02d}":g for i,g in enumerate(h["a"])})
        self.pred = defaultdict(list)
        self.ma,self.sl = {},{}
        self.ports()
        self.latches()
        self.solve()

    def row(self,g,n,x):
        z = g.rows[n]
        a,b = sorted((g.src[n],x))
        return sum(delay(self.f.b[j,g.y,z]) for j in range(a+1,b))

    def nand(self,g,n,a):
        x,y = g.stations[n],g.y
        z = g.rows[a]
        lo,hi = sorted((z+2,g.rows[n]+3))
        b = self.f.b
        return (self.row(g,a,x) + delay(b[x,y,z+1]) + delay(b[x,y+1,z+2])
                + sum(delay(b[x,y+3,j]) for j in range(lo+1,hi)))

    def ports(self):
        b = self.f.b
        incoming,outgoing = {},{}
        for k,g in self.grids.items():
            for ns,args,_,bank in g.gates:
                assert not bank, (k,ns)
                for n in ns:
                    for a in args:
                        self.pred[k,n].append(((k,a),self.nand(g,n,a)))
            for n,z in g.rows.items():
                for x,sign in ((g.left,1),(g.right,-1)):
                    p = x,g.y,z
                    rep = b.get((x+sign,g.y,z),"")
                    if not rep.startswith("repeater"):
                        continue
                    if g.src.get(n)==x+2*sign and DIR[sign,0] in rep:
                        incoming[p] = ((k,n),delay(rep))
                    if x+2*sign in g.loads.get(n,[]) and DIR[-sign,0] in rep:
                        outgoing[p] = ((k,n),self.row(g,n,x))
        for p,(src,out) in outgoing.items():
            ext = trace_wire(b,p,lambda x:x>=issue.R or x<=-6)
            for q in ext.keys() & incoming.keys():
                sink,inp = incoming[q]
                self.pred[sink].append((src,out+ext[q]+inp))
        # Floating first group C_in is the constant zero, panel inputs are
        # assumed stable, and program cells are not edited during execution.
        self.static = {v for v,_ in incoming.values() if not self.pred[v]}
        self.unwired = sorted((k,n) for k,n in self.static if n not in ("key","protect","clear")
                              and not (n=="cla_block" and int(k[1:])<4))
        self.nports = len(incoming)

    def latches(self):
        b = self.f.b
        self.sink = {}
        self.launch = {}
        for phase,origin in enumerate(((-18,-36,issue.MA),(-24,-38,issue.SL))):
            clock = trace_wire(b,origin,lambda x:x<=3)
            for k,g in self.grids.items():
                for n,pair in getattr(g,"ffmap",{}).items():
                    x,y,z = pair[phase]
                    q = (k,n)
                    # Tap -> side repeater -> vertical inverter -> lock repeater.
                    t = (clock[x-2,y-2,z-2] + delay(b[x-1,y-2,z-2])
                         + delay(b[x,y-1,z-2]) + delay(b[x,y,z-1]))
                    if phase==0:
                        self.ma[q] = t
                        d = "d:"+n
                        self.sink[q] = v = (k,"@"+n)
                        self.pred[v].append(((k,d), self.row(g,d,x+1)))
                    else:
                        self.sl[q] = t
                        # Slave output repeater, then row driver into g.src[n].
                        self.launch[q] = t + delay(b[x,y,z]) + delay(b[g.src[n]-1,y,z])

    def solve(self):
        order = tuple(TopologicalSorter({k:[u for u,_ in e] for k,e in self.pred.items()}).static_order())
        self.late,self.early = {},{}
        self.tail = {v:(-self.ma[q],None) for q,v in self.sink.items()}
        for v in order:
            if v in self.launch:
                self.late[v] = self.early[v] = (self.launch[v],None)
            elif v not in self.static:
                assert self.pred[v], ("missing source",v)
                for table,fn in ((self.late,max),(self.early,min)):
                    options = [(table[u][0]+d,u) for u,d in self.pred[v] if u in table]
                    if options:
                        table[v] = fn(options)
        for v in reversed(order):
            if v in self.tail:
                for u,d in self.pred[v]:
                    t = self.tail[v][0]+d
                    if u not in self.tail or t > self.tail[u][0]:
                        self.tail[u] = t,v
        self.setup = {v:self.late[v][0]-self.ma[q] for q,v in self.sink.items() if v in self.late}
        self.hold = {v:self.ma[q]-self.early[v][0] for q,v in self.sink.items() if v in self.early}

    def critical(self,fn):
        return max(((self.late[v][0]+self.tail[v][0],v) for v in self.late
                    if v in self.tail and fn(*v)),default=None)

    def route(self,v,early=False):
        table = self.early if early else self.late
        path = [v]
        while table[path[-1]][1] is not None:
            path.append(table[path[-1]][1])
        path.reverse()
        while self.tail[path[-1]][1] is not None:
            path.append(self.tail[path[-1]][1])
        return path

    def describe(self,path):
        """Cumulative path time from SL. Past a forced via point the chosen
        path can be earlier than the global latest arrival at that node."""
        elapsed = self.launch[path[0]]
        result = [f"{label(path[0])}({elapsed})"]
        for before,v in zip(path,path[1:]):
            elapsed += max(d for u,d in self.pred[v] if u==before)
            result.append(f"{label(v)}({elapsed})")
        k,n = path[-1]
        offset = self.ma[k,n[1:]]
        return " > ".join(result)+f"  minus MA {offset} = {elapsed-offset} gt"

def label(v):
    return ".".join(v)

def groups():
    yield "PC input", lambda k,n:k=="P" and n in ("@p0","@p1","@p2","@p3")
    yield "PC sequential", lambda k,n:k=="P" and n.startswith("seq")
    yield "prediction", lambda k,n:k=="P" and n=="predict"
    yield "branch target", lambda k,n:k=="P" and n.startswith("target")
    yield "PC alternative", lambda k,n:k=="P" and n.startswith("@back")
    yield "branch redirect", lambda k,n:k=="P" and n=="redirect"
    yield "flush", lambda k,n:k=="P" and n=="flush"
    yield "valid", lambda k,n:k=="P" and n.startswith("@") and n.endswith("valid")
    yield "IF/ID data", lambda k,n:k=="D" and n.startswith("@")
    yield "issue latches", lambda k,n:k=="U" and n.startswith("@")
    yield "stall feedback", lambda k,n:k=="U" and n=="stall"
    yield "ID operands", lambda k,n:k.startswith("A") and n in ("@QA","@QB")
    yield "EX ALU", lambda k,n:k.startswith("A") and n=="@M"
    yield "EX forwarding", lambda k,n:k=="U" and n in ("aM","bM","aW","bW","aQ","bQ")
    yield "EX sum", lambda k,n:k.startswith("A") and n=="sum"
    yield "EX compare", lambda k,n:k=="P" and n=="different"
    yield "MEM/WB data", lambda k,n:k.startswith("A") and n=="@W"
    yield "RAM read", lambda k,n:k.startswith("A") and n in ("ng0","ng1","ng2","ng3")
    yield "Disk read", lambda k,n:k.startswith("A") and n in ("ng4","ng5","ng6","ng7")
    yield "RAM write", lambda k,n:k.startswith("A") and n in ("@m0","@m1","@m2","@m3")
    yield "Disk write", lambda k,n:k.startswith("A") and n in ("@m4","@m5","@m6","@m7")
    yield "MMIO write", lambda k,n:k.startswith("A") and n=="@m8"
    yield "WB registers", lambda k,n:k.startswith("A") and n.startswith("@x")

def report(s,phase=250,width=22,period=2100,guard=20,paths=False):
    print(f"{len(s.ma)} FFs, {s.nports} input ports, {len(s.static)} static inputs, {len(s.late)} dynamic nets")
    if s.unwired:
        print("WARNING: unconnected ports excluded",s.unwired)
    for k in ("P","D","U","A"):
        vals = [q for q in s.ma if q[0].startswith(k)]
        def span(ts):
            t = [ts[q] for q in vals]
            return f"{min(t)}..{max(t)}"
        print(f"{k:2}   local unlock offsets from each clock root: MA {span(s.ma):>10}  SL {span(s.sl):>10} gt")
    setup = max(s.setup.values())
    hold = max(s.hold.values())
    local = max(s.ma[q]-s.sl[q] for q in s.ma)
    reverse = max(s.sl[q]-s.ma[q] for q in s.ma)
    full = max(s.ma.values())-min(s.sl.values())+width
    full_reverse = max(s.sl.values())-min(s.ma.values())+width
    lower = max(local,hold)+width
    upper = max(setup,reverse+width)
    print(f"period={period} phase={phase} pulse={width} guard={guard} gt")
    print(f"MA->SL minimum: local non-overlap {local+width}, feedback hold {hold+width}, full-plane {full}")
    print(f"SL->next MA minimum: setup {setup}, local non-overlap {reverse+width}, full-plane {full_reverse}")
    print(f"margins: MA->SL {phase-lower}, global non-overlap {phase-full}, SL->MA {period-phase-upper}")
    print(f"with guard: phase >= {lower+guard} (global {full+guard}), period >= {phase+upper+guard} at current phase")
    print(f"shortest guarded period with local checks {lower+upper+2*guard}, global checks {max(full,lower)+max(full_reverse,upper)+2*guard}")
    print("Paths show cumulative gt from SL, ending at D before MA opens. @ names mark D endpoints.")
    print("class              SL->MA   period   slack   source -> destination   via")
    for name,fn in [("worst",lambda k,n:n.startswith("@")),*groups()]:
        result = s.critical(fn)
        if result is None:
            continue
        d,v = result
        route = s.route(v)
        print(f"{name:18} {d:6} {phase+d:8} {period-phase-d:7}   {label(route[0])} -> {label(route[-1])}   {label(v)}")
        if paths or name=="worst":
            print("  "+s.describe(route))
    path = s.route(max(s.hold,key=s.hold.get),early=True)
    print("hold-critical: "+" > ".join(map(label,path)))

if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag,val in (("phase",250),("width",22),("period",2100),("guard",20),("bits",32)):
        parser.add_argument("--"+flag,type=int,default=val)
    parser.add_argument("--paths",action="store_true")
    args = vars(parser.parse_args())
    f = issue.Fab()
    h = issue.core3(f,args.pop("bits"))
    report(Timing(f,h),**args)

