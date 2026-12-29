"""V5.1 GPU static path bounds, game ticks. No server or world access.

Each signal tracks the earliest and latest time that each source can affect
it. Independent sources: active key/request, command bus, controller SL and
VRAM SL. Traces every plane one at a time to limit memory. Unlike the CPU,
controller and VRAM use a single event rather than a free-running clock.
"""
import argparse
from graphlib import TopologicalSorter
from collections import defaultdict
from fab import Fab,rep
from timing3 import trace_wire, delay
from check4time import Plane
from console4 import _walk
from panel import line
from control import spiral
import world5 as w, sprite5 as s, draw5 as d, pulse5 as p, raster5 as r


def trace(f,a):
    return trace_wire(f.b,a,lambda x:True)


def link(a,b):
    f=Fab()
    assert a[1:]==b[1:]
    line(f,[a,b],'cyan_concrete',12,[1,b[0]-a[0]-1])
    return trace(f,a)[b]


def plus(src,t):
    return {k:(a+t,b+t) for k,(a,b) in src.items()}


def settle(pl,vals):
    pred={n:args for ns,args,_,_ in pl.g.gates for n in ns}
    for n in TopologicalSorter(pred).static_order():
        if n in vals:continue
        v={}
        for a in pred[n]:
            for k,(early,late) in plus(vals[a],pl.nand(n,a)).items():
                lo,hi=v.get(k,(early,late))
                v[k]=min(lo,early),max(hi,late)
        vals[n]=v


class Analysis:
    def __init__(self,period):
        self.period=period
        self.entries=defaultdict(list)
        self.ma=[];self.sl=[]
        self.controller()
        self.shifter()
        self.adapter()
        self.raster()


    def clocks(self,f,g,ma,sl,tag,vals):
        mt={}
        for n,pair in g.ffmap.items():
            def gate(pos,path):
                x,y,z=pos
                return path[x-2,y-2,z-2]+sum(delay(f.b[q]) for q in [
                    (x-1,y-2,z-2),(x,y-1,z-2),(x,y,z-1)])
            mt[n]=gate(pair[0],ma)
            st=gate(pair[1],sl)
            self.ma.append(mt[n]);self.sl.append(st)
            vals[n]=plus({tag:(st,st)},delay(f.b[pair[1]]))
        pl=Plane(f.b,g)
        settle(pl,vals)
        for n,t in mt.items():
            h='d:'+n
            for k,(early,late) in plus(vals[h],pl.row(h,6)).items():
                point=tag+'.'+n+'@'+str(g.y)
                if k in ('key','bus'):
                    self.entries[k+' setup'].append((t-late,point))
                    first_change=self.width if k=='key' else self.period-96
                    self.entries[k+' hold'].append((first_change+early-t-22,point))
                else:
                    self.entries['SL hold'].append((early-t-22,point))
                    self.entries['SL setup next'].append((self.period+t-late,point))
        return pl

    def controller(self):
        f=Fab()
        g,outputs=d.control(f)
        h=p.pulse(f,w.RX,w.FACE)
        # Front of pulse at the stretch latch output. Feedback runs from
        # that same point, through the long delay, to the side input.
        z=d.KEYPORT['cpu']
        comp=(-72,-4,z)
        side=(-72,-4,z-1)
        self.width=_walk(f,(-71,-4,z))[side]+2
        assert f.b[comp].startswith('comparator')
        print('stretch',self.width,'rearm',2*self.width,'next CPU lead',self.period-2*self.width)
        vals={}
        to_event=[]
        edge=(-29,4,-76)
        # Both edge shaper comparator and output repeater add 2 ticks.
        for i,(n,zz) in enumerate(d.KEYPORT.items()):
            # Check strength from the actual comparator output, including
            # its feedback, before treating the downstream tap as a source.
            b=_walk(f,(-71,-4,zz))
            assert b[-72,-4,zz-1]+2==self.width
            assert b[-28,4,-75]-b[edge]==22
            assert (w.FACE+30,-28,220) in b and (-6,20,zz) in b
            net=trace(f,h['active'][n])
            key='key.'+n
            q=net[-6,20,zz]+2-net[edge]-4
            vals[key]={'key':(q,q)}
            if n!='cpu':
                start=(w.FACE+30,-28,184+4*i)
                # 76 gt upstream (cabinet5.check); front end comparator 2.
                t=76+_walk(f,start)[-73,-4,zz]+2+b[edge]+4
                to_event.append(t)
            else:
                self.cpu_edge=_walk(f,(-100,-4,-96))[-73,-4,zz]+2+b[edge]+4
        print('physical button to event',min(to_event),max(to_event),'request to event',self.cpu_edge)
        self.edge_max=max(to_event)
        for j in range(24):
            # Command bus is ready before the request. Assume no lead.
            vals['b'+str(j)]={'bus':(-self.cpu_edge+10,-self.cpu_edge+10)}
        # Compare short BUSY path against the delayed parallel path.
        paths=[]
        for j in (216,220):
            q=(187,-36,j)
            b=f.b.pop(q)
            paths.append(_walk(f,(-45,4,-76))[(w.FACE+30,-28,220)]+66)
            f.b[q]=b
        busstart=trace(f,(-45,4,-76))[edge]+4
        self.busy=paths[1]-busstart+self.width+4
        print('BUSY rise, fall after event',paths[0]-busstart,self.busy,
              'overlap',self.width-(paths[1]-paths[0]),'worst button to off',self.edge_max+self.busy)
        self.entries['BUSY overlap'].append((self.width-(paths[1]-paths[0]),'desk'))
        net=_walk(f,h['start'])
        assert net[h['master']]==p.MA and net[h['slave']]==p.MA+p.PHASE
        self.roots=[net[x+w.RX,y,z] for x,y,z in r.ROOTS]
        pl=self.clocks(f,g,net,net,'ctrl',vals)
        self.out={n:plus(vals[n],pl.row(n,g.right)) for n in outputs}
        self.ports=outputs

    def shifter(self):
        f=Fab()
        grids=s._assemble(f)
        for g in grids:
            pl=Plane(f.b,g)
            vals={}
            for n,z in s.BUS.items():
                if n not in g.rows:continue
                tail=trace(f,(-6,20,z))[-6,g.y,z]+pl.receiver(n)
                vals[n]=plus(self.out[n],link(self.ports[n],(w.SX-6,20,z))+tail)
            settle(pl,vals)
            for n in g.rows:
                if n in r.PORTS:
                    self.out[n]=plus(vals[n],pl.row(n,g.right))
                    self.ports[n]=w.SX+g.right,g.y,g.rows[n]

    def adapter(self):
        self.inputs={}
        self.last=r.Y0+8*23
        for y in (20,28,36,44,52):
            f=Fab()
            g=r.adapter(f,y)
            pl=Plane(f.b,g)
            v={}
            for n,(x,yy,z) in r.PORTS.items():
                if y!=yy:continue
                # Upper decks can be folded to positive X. Their inputs
                # remain eastbound even when g.left is positive.
                assert g.left==x and f.b[x+1,y,z]==rep('e')
                v[n]=plus(self.out[n],link(self.ports[n],(w.RX+x,y,z))+delay(f.b[x+1,y,z]))
            settle(pl,v)
            for n,a in g.output.items():
                z=r.VBUS[n]
                end=r.ORIGIN-6
                line(f,[(g.right,y,z),(end,y,z)],'purple_concrete',12,[1,end-g.right-1])
                f.rise(end,y,z,self.last-y,1,'purple_stained_glass')
                path=trace(f,(g.right,y,z))
                t=pl.row(a,g.right)
                for row in range(24):
                    self.inputs[row,n]=plus(v[a],t+path[end,r.Y0+8*row,z]+2)

    def raster(self):
        f=Fab()
        offset={}
        for j,(x,y,z) in enumerate(r.ROOTS):
            line(f,[(x-r.ORIGIN,y,z),(x,y,z)],'orange_concrete',12,[1,r.ORIGIN-1])
            f.rise(x,y,z,self.last-20,-1,'orange_stained_glass')
            f.wire(x+1,y,z)
            for t in range(y+16,y+self.last-20+1,16):f.b[x+2,t-1,z]='orange_stained_glass'
            net=trace(f,(x-r.ORIGIN,y,z))
            for row in range(24):
                offset[row,j]=self.roots[j]+net[x+2,r.Y0+row*8+y-20,z]
        for row in range(24):
            self.layer(row,offset)

    def layer(self,row,offset):
        f=Fab()
        g=r.plane(f,row)
        r._layer(f,g,row)
        x=r.GATHER-r.ORIGIN
        spiral(f,x,self.last,r.CZ,20,'magenta_concrete')
        nets=[]
        for j,(xx,yy,z) in enumerate(r.ROOTS):
            src=(xx+2,g.y+yy-20,z)
            nets.append({q:t+offset[row,j] for q,t in trace(f,src).items()})
        vals={n:self.inputs[row,n] for n in r.VBUS}
        pl=self.clocks(f,g,*nets,'VRAM',vals)
        for k in range(16):
            n='led'+str(k)
            net=trace(f,(r.RIGHT,g.y,g.rows[n]))
            t=max(net[r.FACE-r.ORIGIN-1,g.y+dy,r.Z0-8*k+dz] for dy in (-1,1) for dz in range(-2,3))
            for src,(a,b) in plus(vals[n],pl.row(n,r.RIGHT)+t+4).items():
                self.entries['BUSY after LED'].append((self.busy-b,f'{src} {k},{row}'))
        q=(x,20,r.CZ)
        links=[q,(x+10,20,r.CZ)]
        _,y,z=q
        for _ in range(6):
            z-=6;links.append((x+10,y,z))
            z-=8;y-=8;links.append((x+10,y,z))
        links.extend([(x+10,-28,224),(r.FACE-r.ORIGIN+30,-28,224)])
        line(f,links,'magenta_concrete',12,[1])
        f.b[r.FACE-r.ORIGIN+29,-28,224]=rep('e')
        net=trace(f,(r.RIGHT,g.y,r.OUTPUT))
        t=pl.row('hit',r.RIGHT)+net[links[-1]]+66+4
        for src,(a,b) in plus(vals['hit'],t).items():
            self.entries['BUSY after HIT'].append((self.busy-b,f'{src} row {row}'))

    def check(self):
        print('MA and SL openings',min(self.ma),max(self.ma),min(self.sl),max(self.sl),'latches',len(self.ma))
        self.entries['next pulse inhibition'].append((self.period-2*self.width,'CPU'))
        self.entries['key recovery'].append((self.busy-2*self.width,'buttons, excludes return distance'))
        self.entries['local phase'].append((min(b-a for a,b in zip(self.ma,self.sl))-22,'MA close to SL open'))
        self.entries['next setup to SL close'].append((self.period+min(self.ma)-max(self.sl)-22,'global'))
        for key,v in self.entries.items():
            margin,node=min(v)
            print(f'{key:28} {margin:5} gt   {node}')
        for name in ('LED','HIT'):
            tail=self.busy-min(self.entries['BUSY after '+name])[0]
            print('structural upper bound to',name,'from button',self.edge_max+tail,
                  'from CPU MA',70+self.cpu_edge+tail)
        # bridge5.check() measures the request 70 gt after CPU MA and
        # world4.clockfeed() fixes MA 362 gt after the console output.
        from console4 import _controls
        f=Fab()
        h=_controls(f,self.period)
        trigger=(_walk(f,(380,7,28))[341,-12,26]+2
                 +_walk(f,h['master'])[333,-12,26]+2
                 +_walk(f,h['source'])[h['pulse']])
        off=70+self.cpu_edge+self.busy
        print('CPU MA to BUSY off',off,'start of continuous run to console output',trigger)
        print('BUSY off before end of CPU sample',self.period-trigger-362-off,
              'gt (negative is allowed while status indicator falls)')
        assert min(min(v)[0] for v in self.entries.values())>=20


if __name__=='__main__':
    import world4
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--period',type=int,default=world4.PERIOD)
    Analysis(ap.parse_args().period).check()
