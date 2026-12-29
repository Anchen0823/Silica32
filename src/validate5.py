"""Re-evaluate the public V5 captures with the CPU netlist and display model.

Run after records5.py. This is an offline audit. No Minecraft process or
world files are needed. It checks the sampled state, not the paths between
samples or every physical lamp of each pixel.
"""
import records5
from game5 import Screen, WORDS
from program import ri, store, branch
from sim4 import Sim

PAIR = [ri(1,0,-247),ri(2,0,0x70b),store(1,40),store(2,40),branch(0,0,4),
        store(0,40),store(0,40),store(0,40),branch(0,0,0)] + [0x13]*7
BUS = [0, 0xA126B9, 0x1762, 0x9BFC, 6, 3, 5, 7, 0x762]


def snapshot(s):
    v = s.signals()
    def slot(j):
        if v[f'u{j}.v']:
            return sum(v[f'u{j}.pc{k}'] << k for k in range(4))
    return dict(pc=s.pc, regs=s.regs[1:], mem=s.mem, q=s.q,
                display=f'{s.mem[8]:02X}', slots=[slot(j) for j in range(8)],
                ready=[v[f'u{j}.done'] for j in range(8)],
                busy=[v[f'u{j}.busy'] for j in range(8)],
                bht=[2*v[f'hi{j}'] + v[f'lo{j}'] for j in range(4)],
                panel=[''.join(str(v[s.c.scope[k,j]]) for j in range(8)) for k in range(8)])


def check(g):
    rows = g['rows']
    assert len(rows) == g['count'], (g['title'], 'incomplete')
    key = rows[0]['key']
    d, last = Screen(), 0
    if g['cpu']:
        s = Sim(WORDS if key=='cpu_demo5' else PAIR)
    for i,r in enumerate(rows):
        at = (r['key'], i+1)
        if g['cpu']:
            pins = s.signals()
            word = pins['gpu_word'] if pins['gpu_valid'] else None
            assert r['command'] == word, at
            if word is not None:
                last = word
                d.send(word)
            s.step()
            expect = snapshot(s)
            assert r['cycle']==s.cycle and r['tick']==3720*s.cycle+1800*(i==len(rows)-1), at
            for k,v in expect.items():
                assert r['cpu'][k]==v, (at, k, r['cpu'][k], v)
        elif r['mode']=='bench':
            last = BUS[i]
            d.send(last)
        elif r['mode']!='cold':
            action = r['key'].split('_')[1]
            d.send(0 if action=='clear' else action)
        screen,hit = d.layers()
        assert (r['bg'],r['screen'],r['hit'])==(d.bg,screen,hit), at
        assert (r['x'],r['y'],r['p'],r['en'])==(d.x,d.y,d.p,d.en), at
        assert r['bridge']==last, at
        assert r['busy']==r['diff']==int(key=='cpu_pair5' and i in (5,6)), at
    print('PASS', key, len(rows), 'frames')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions to check captures.')
    groups = records5.collect()
    assert sum(g['count'] for g in groups)==40
    for group in groups:
        check(group)
    assert records5.OUTPUT.read_text('utf8').rstrip()==records5.render(groups).rstrip()
    print('PASS all 40 offline captures and HTML source')
