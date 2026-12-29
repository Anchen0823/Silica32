"""Physical circuit acceptance (Java edition). Use only on a test world."""
import json,sys,time
from pathlib import Path
import crystal_world as cw, crystal, accept5 as a
from fab import batch,blockval,parse,use,read

def expected(h,g):
    field={}
    for n,pair in h['ff'].items():
        for p in pair:field[p]=g.q[n]
    s=g.state()
    rows=s['rows'].copy()
    if s['phase']=='play':
        for i in range(4):
            if s['p']>>i&1:rows[s['y']+i//2]|=1<<(s['x']+i%2)
    flags=dict(over=int(s['phase']=='over'),settle=int(s['phase']=='settle'),next=s['kind']^int(s['phase']=='play'))
    flags.update({'score'+str(i):s['score']>>i&1 for i in range(4)})
    d=h['desk']
    def face(p,v):
        x,y,z=p
        for dy in range(-2,3):
            for dz in range(-2,3):field[x,y+dy,z+dz]=v
    for k,p in d['flags'].items():face(p,flags[k])
    for (x,y),p in d['lamps'].items():face(p,rows[y]>>x&1)
    field[d['busy']]=0
    assert len(field)==1518,len(field)
    return field
def points(h,g):
    return [read(p) for p in sorted(expected(h,g))]
def check(h,g,w,name):
    diff=[(p,b,w[p]) for p,b in expected(h,g).items() if blockval(w[p])!=b or ('locked=true' if 'repeater' in w[p] else 'redstone_lamp') not in w[p]]
    print(time.strftime('%H:%M:%S'),name,g.state(),'diff',len(diff),diff[:3],flush=True)
    assert not diff
def play(h):
    g=crystal.Game()
    frames=[]
    def action(key,ordinary=False):
        j=len(frames)
        cmds=['tick rate 3000','@sync 5000'] if not j else []
        if key:
            cmds+=[use(h['desk']['buttons'][key])]
            g.step(key)
            if ordinary:
                cmds+=['@wait 700',read(h['desk']['busy']),'@wait 2500']
            else:cmds+=['@fast 3200']
        tag='move51_%02d'%j
        samples=parse(batch(cmds+points(h,g),tag))
        if ordinary:
            assert blockval(next(iter(samples.values()))[h['desk']['busy']])
        w=list(samples.values())[-1]
        check(h,g,w,tag+' '+key)
        frames.append(dict(op=key,**g.state()))
        Path('qa/play51.json').write_text(json.dumps(frames,indent=1))
    action('')
    for k in ['turn','left','left']+['down']*16+['turn','right','right']+['down']*15:
        action(k,len(frames)==1)
    assert g.state()['score']==1
    action('reset')
    print('PHYSICAL CLEAR PASSED',flush=True)
def gravity(h):
    batch([use(h['desk']['buttons']['reset']),'@fast 3500'],'before_gravity')
    a.cpu(a.get(),crystal.HEART,8,'gravity51')
    g=crystal.Game()
    g.step('down')
    w=list(parse(batch(points(h,g),'gravity_state51')).values())[-1]
    check(h,g,w,'gravity')
    Path('qa/gravity_result.json').write_text(json.dumps(g.state(),indent=1))
def stress(h):
    g=crystal.Game()
    d=h['desk']
    cmds=['tick rate 3000','@sync 5000',use(d['buttons']['down'])]
    cmds+=['@wait 4',read(d['busy'])]*800
    samples=parse(batch(cmds+points(h,g),'game_wave'))
    edges=[]
    for t,w in samples.items():
        v=blockval(w[d['busy']])
        if not edges or edges[-1][1]!=v:edges.append([t,v])
    print('BUSY',edges,flush=True)
    assert [v for t,v in edges]==[0,1,0]
    g.step('down')
    check(h,g,w,'down')
    frames=[g.state()]
    for j in range(2,40):
        if g.state()['phase']=='over':break
        g.step('down')
        w=list(parse(batch([use(d['buttons']['down']),'@fast 3200',*points(h,g)],'stack%02d'%j)).values())[-1]
        check(h,g,w,'stack'+str(j))
        frames.append(g.state())
    assert g.state()['phase']=='over'
    Path('qa/stack51.json').write_text(json.dumps(dict(edges=edges,frames=frames),indent=1))
def manuals():
    # Replace only the two program-specific tutorials in the arcade edition.
    from world4 import ext4,Fab
    f=Fab()
    ext4(f)
    cmds=[]
    for src in f.extra:
        if '结果 0F' in src:
            cmds.append(src.replace('结果 0F','81 后为 01'))
        if not src.startswith(('setblock -82 -10 -141 lectern','setblock 1330 8 29 lectern')):continue
        start,rest=src.split('{Book:',1)
        book=json.loads(rest.split(',Page:0}')[0])
        meta=book['components']['minecraft:written_book_content']
        meta['title']=meta['title'].replace('V5','V5.1')
        p=meta['pages']
        p[0]['text']=p[0]['text'].replace('V5','V5.1')
        notes=[
            '星港落晶\n\n手动玩请关 CPU，等执行灯和忙灯熄灭。\n\n要回棋盘，点击下一页的坐标。',
            '自动重力\n\n保持默认输入 5，开连续运行。写数码屏的第 7 位从 0 到 1，棋盘就执行一次下落。数码屏低七位为命令计数。',
            '第一次命令\n\n第 7 拍显示 81，第 8 拍显示 01。输入为零时循环等待。已经发出的命令仍会生效。运行时别按游戏按钮。',
            '固件 0 至 3 行\n\n02002083\nFE008EE3\n00110113\n07F17113\n\n读取输入、等待、计数加一、保留低七位。',
            '固件 4 至 7 行\n\n08016193\n02302223\n02202223\nFE0002E3\n\n置高位、写屏两次、回到第 0 行。其余行填 00000013。']
        page=dict(text='返回游戏台\n\n',extra=[dict(text='/tp @s 2002.5 110 908.5 90 -1',color='dark_blue',underlined=True,
            click_event=dict(action='run_command',command='/tp @s 2002.5 110 908.5 90 -1'))])
        meta['pages']=[p[0],dict(text=notes[0]),page,*[dict(text=t) for t in notes[1:]],*(p[3:5] if start.startswith('setblock -') else p[2:8])]
        cmds.append(start+'{Book:'+json.dumps(book,ensure_ascii=False,separators=(',',':'))+',Page:0}')
    assert len(cmds)==3
    return cmds
def finish(h):
    g=crystal.Game()
    c=a.pinmap()
    host=a.get()
    s=a.sim4.Sim(crystal.HEART)
    cmds=['gamerule block_drops false']+manuals()+a.prepare(c,crystal.HEART)+a.cleanbridge(host)+a.seed(host)
    cmds+=[use(h['desk']['buttons']['reset']),'@fast 3500','@wait 120']
    cmds+=a.observe(c,1)+a.points(host,True)+points(h,g)
    cmds+=['setworldspawn 2002 110 908 90 -1','gamerule block_drops true','tick rate 20','save-all flush']
    w=list(parse(batch(['tick rate 3000','@sync 5000',*cmds],'checkoutArcade')).values())[-1]
    assert not a.compare(c,s,w,1)
    r=a.describe(host,w,a.Screen(),True)
    assert not r['diff'] and not r['bridge']
    check(h,g,w,'boot')
    print('ARCADE PASSED',flush=True)
if __name__=='__main__':
    cw.checkarcade()
    h=cw.pins()
    for name in sys.argv[1:]:
        {'play':play,'gravity':gravity,'stress':stress,'checkout':finish}[name](h)
