from accept5 import *
from world5 import BASE
from pulse5 import KEYPORT
def probe(key='left',wait=4200,step=6):
    h=get()
    b=h['pad'];z=KEYPORT[key];x,y,zz=BASE
    def p(a,c,d):return x+a,c,zz+d
    tips={'button':b['buttons'][key],'tail':b['wires'][key],'active':h['active'][key],
       'GPU':h['cpins']['key.'+key],'collector':p(-45,4,z),'last':p(-45,4,-76),
       'toedge':p(-31,4,-76),'start':h['start'],'MA':h['master'],'SL':h['slave'],
       'MA0':p(-16,20,360),'SL0':p(-22,18,368),'busy':b['busy'],'RB':b['inputs']['busy'],
       'a':h['ctrl']['qx0'][0],'b':h['ctrl']['qx0'][1],'da':h['cpins']['d:qx0'],
       'alu':h['cpins']['decx'],'turn':h['cpins']['key.turn'],
       'MA1':h['tiles']['roots'][0],'SL1':h['tiles']['roots'][1]}
    for a in [-75,-74,-72,-71,-66,-55,-48]:tips['re'+str(a)]=p(a,-4,z)
    for a in [-64,-42,30]:tips['delay'+str(a)]=p(a,-4,z-3)
    tips['input']=p(-90,-4,z);tips['tap']=p(-47,4,z)
    tips['inhibit']=p(-72,-4,z-1);tips['shape']=p(-28,4,-75)
    tips['echo']=p(212,-36,216)
    print(key,'timing',len(tips))
    cmds=[use(b['buttons'][key])]+(['@fast '+str(step)]+[read(pt) for pt in tips.values()])*(wait//step)
    raw=batch(cmds+['@stats'],'wave5'+key);data=parse(raw)
    for n,pt in tips.items():
        a=[j for j,r in data.items() if blockval(r[pt])]
        on=[j for j in a if j-step not in a];off=[j for j in a if j+step not in a]
        print(n,len(a),list(zip(on,off))[:4],next(iter(data.values()))[pt] if not a else '')
if __name__=='__main__':probe(*sys.argv[1:])
