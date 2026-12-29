"""Compare the physical game captures and heartbeat with the discrete circuits."""
from pathlib import Path
import json
import crystal
from validate5 import snapshot
from sim4 import Sim

def load(name):
    return json.loads(Path('qa',name+'.json').read_text(encoding='utf8'))

def verify():
    if not __debug__:raise SystemExit('Run without -O.')
    game=crystal.Game()
    moves=load('play51')
    first=load('firstclear')
    assert len(moves)==39
    assert [m['op'] for m in moves]==['',*first['keys'],'reset']
    for j,frame in enumerate(moves):
        if j:game.step(frame['op'])
        assert frame==dict(op=frame['op'],**game.state()),j
    assert moves[-2]==dict(op='down',**first['state']) and first['state']['score']==1
    stack=load('stack51')
    assert stack['edges']==[[4,0],[392,1],[3016,0]]
    for frame in stack['frames']:
        game.step('down')
        assert game.state()==frame
    assert game.state()['phase']=='over'
    print('PASS manual play, line, reset, game over after',len(stack['frames']),'down commands')
    game.step('reset')
    sim=Sim(crystal.HEART)
    records=load('gravity51')
    prev=0
    assert len(records)==8
    for j,row in enumerate(records):
        sim.step()
        assert row['cycle']==j+1 and row['tick']==3360*(j+1)+1800*(j==7)
        assert row['cpu']==snapshot(sim),j
        assert row['command'] is None and row['diff']==0
        out=sim.mem[8]
        if out&128 and not prev&128:game.step('down')
        prev=out
    assert game.state()==load('gravity_result') and game.state()['y']==5
    print('PASS 8 CPU samples and one game board transition')

if __name__=='__main__':verify()
