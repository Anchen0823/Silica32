"""Static checks of every physical game board FF, key input and lamp driver."""
from check4time import Static
from collections import Counter,defaultdict
import routes4,crystal
class GameTime(Static):
    def __init__(self):
        self.routes=routes4
        self.pred=defaultdict(list)
        self.static=set()
        self.ma,self.sl,self.sink,self.launch={},{},{},{}
        self.counts=Counter()
        self.names={};self.port_out={};self.port_in={}
        self.estimates=Counter()
        load=routes4.loadplan
        routes4.loadplan=crystal.plan
        try:self.control()
        finally:routes4.loadplan=load
        self.launch.update(dict(self.port_in.values()))
        self.solve()
        print('registers',len(self.ma),'inputs',len(self.port_in),'outputs',len(self.port_out))
        assert len(self.ma)==71 and len(self.port_in)==5 and len(self.port_out)==55
        print('MA',min(self.ma.values()),max(self.ma.values()),'SL',min(self.sl.values()),max(self.sl.values()))
        print('worst input to MA',max((self.tail[v][0],v) for v,_ in self.port_in.values()))
        print('worst MA to input fall margin needs',max(self.hold.values())+22)
        print('worst SL to MA',max(self.setup.values()))
        print('worst LED driver relative to SL',max(self.late[v][0]+d for v,d in self.port_out.values()))
        print('longest path',self.show(self.route(self.critical(lambda k,n:k=='IN')[1])) if hasattr(self,'show') else self.route(self.critical(lambda k,n:k=='IN')[1]))
if __name__=='__main__':GameTime()
