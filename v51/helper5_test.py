"""V5.1 standalone helper. Run with python -B helper5_test.py [--sync].

--sync embeds the current net4/datapath4 gate table before testing. No server,
game, browser, network, or third-party Python/Node dependencies are required.
"""
import argparse
import base64
from graphlib import TopologicalSorter
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import struct
import subprocess

import game5
import crystal
import program
import random
import datapath4
import ooo
import ooo_check
import sim4

PAGE = Path(__file__).resolve().parent/'交付'/'硅光32V51编程助手.html'
ALU = ('0a','0b','1a','1b','result0','result1','sum','1sum','prop')


class Structure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags=[]
        self.ids=set()
        self.anchors=[]

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:
            assert a['id'] not in self.ids
            self.ids.add(a['id'])
        assert 'src' not in a
        if 'href' in a:
            assert a['href'].startswith('#')
            self.anchors.append(a['href'][1:])
        if tag not in ('meta','br','input','hr'):
            self.tags.append(tag)

    def handle_endtag(self,tag):
        assert self.tags.pop()==tag,(tag,self.getpos())


def circuit():
    sim = sim4.Sim([])
    c, ids = sim.c, sim._id
    gates = dict(c.gates)
    for i, g in enumerate(datapath4.slices(sim4._NoBlocks())):
        for (n,), args, _, bank in g.gates:
            assert not bank
            gates[sim4._bit(i,n)] = tuple(sim4._source(c,g,i,k) for k in args)
    gates['different'] = tuple(sim4._bit(i,'prop') for i in range(32))

    # 16-bit output id (high bit = OR), arity, then each input id.
    assert max(ids.values()) < 32768
    packed = []
    for n in TopologicalSorter(gates).static_order():
        if n in gates:
            packed.extend((ids[n] | (32768 if n == 'different' else 0), len(gates[n])))
            packed.extend(ids[k] for k in gates[n])
    blob = base64.b64encode(struct.pack('<%dH'%len(packed),*packed)).decode()
    labelled = {k:v for k,v in ids.items() if not k.startswith('bit') and not re.fullmatch(r'g\d+',k)}
    return dict(count=len(gates), size=max(ids.values())+1, ids=labelled, table=blob,
                game=dict(rows=game5.ROWS, x=game5.X,y=game5.Y,p=game5.P),
                gpuData=[ids[sim4._bit(i,'gpu_data')] for i in range(24)],
                gpuValid=ids[sim4._bit(0,'gpu_valid')],
                ctrl=[[src,d] for _,src,d in sim._ctrl], data=sim._data, rom=sorted(sim._rom),
                key=[ids[sim4._bit(i,'key')] for i in range(8)],
                alu={k:[ids[sim4._bit(i,k)] for i in range(32)] for k in ALU})


def gfx_state(g):
    lights,hit=g.layers()
    return [g.x,g.y,g.p,g.en,g.bg.copy(),lights,hit]


def mask_actions():
    rng=random.Random(506)
    actions=['home','turn','turn','turn','turn','stamp',6,'turn','up','stamp',0,7,
             0xffff04,0x7fb,'up','right','left','down',5,7]
    actions.extend(['left']*16+['down']*32+['up']*32+['right']*16)
    actions.extend(rng.choice(game5.KEYS) if rng.randrange(3)==0 else rng.randrange(1<<24) for _ in range(1024))
    screen=game5.Screen()
    steps=[]
    for cmd in actions:
        screen.send(cmd)
        steps.append([cmd,gfx_state(screen)])
    return steps


def vectors():
    def visible(v):
        def tag(prefix,count):
            return next((j for j in range(count) if v[prefix+str(j)]),-1)
        rat=[tag(f'rat{k}.',8) for k in range(3)]
        predictor=[2*v[f'hi{j}']+v[f'lo{j}'] for j in range(4)]
        rob=[]
        for j in range(8):
            n=f'u{j}.'
            if not v[n+'v']:
                rob.append(None)
                continue
            pc=sum(v[n+f'pc{k}'] << k for k in range(4))
            rob.append([pc,v[n+'done'],v[n+'busy'],v[n+'ready'],v[n+'alive'],
                        tag(n+'issue',2),tag(n+'bypass',j),tag(n+'aq',j),tag(n+'bq',j)])
        return [rat,predictor,rob]

    cases = [(n,words,5) for n,words in ooo.experiments.items()]
    cases += [(n,words,255) for n,words in sim4.directed()]
    cases += [(f'random-{seed}',*ooo_check.random_case(seed)) for seed in range(411100,411116)]
    cases.append(('switches', [0x02002083,0x00102823,0x01002103,0x02202223,0xfe0008e3], 37))
    p=program
    cases += [
        ('preload',game5.WORDS,5),
        ('gravity',crystal.HEART,5),
        ('edit',[game5.WORDS[0],p.ri(2,1,3),*game5.WORDS[2:]],5),
        ('two-draw',[p.ri(1,0,7),p.ri(2,0,5),p.store(1,40),p.store(2,40),p.branch(0,0,-4)],0),
        ('cancel-draw',[p.load(1,32),p.branch(1,1,3),p.store(0,40),p.store(1,40),p.branch(0,0,-4)],9),
        ('screen-and-draw',[p.ri(1,0,-1),p.store(1,36),p.store(1,40),p.store(0,36),p.store(0,40),p.branch(0,0,-5)],255),
        ('repeated-draw',[p.store(0,40)]*16,5),
        ('draw-all',[w for k in range(8) for w in [p.ri(1,0,k),p.store(1,40)]],5)]
    data=[]
    for name,words,key in cases:
        s = sim4.Sim(words,key)
        screen=game5.Screen()
        rows=[]
        for cycle in range(40):
            s.key = (key + 37*(cycle//7)) & 255
            s.protect = int(8 <= cycle < 18)
            s.clear = int(cycle == 23)
            v = s.signals()
            assert v['gpu_valid']==v['gpuH']+v['gpuT']<=1
            if v['gpu_valid']:
                assert v['gpu_word']==(s.q[v['gpuT']]&0xffffff)
                screen.send(v['gpu_word'])
            retired = s.step()
            rows.append([s.key,s.protect,s.clear,retired,s.issued,s.squashed,s.overtook,
                         s.pc,s.regs.copy(),s.mem.copy(),s.q.copy(),
                         base64.b64encode(bytes(s.state.values())).decode(),
                         [v[k] for k in ALU],
                         [v[k] for k in ('hold','move','flush','taken','resolve','i0.pred','i1.pred')],
                         visible(v), [v['gpuH'],v['gpuT'],v['gpu_valid'],v['gpu_word'],v['shortpair']],
                         gfx_state(screen)])
        data.append(dict(name=name,words=s.words,rows=rows))
    return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sync',action='store_true')
    args=parser.parse_args()
    payload=circuit()
    current=json.dumps(payload,separators=(',',':'),sort_keys=True)
    html=PAGE.read_text(encoding='utf8')
    pattern=r'/\*CIRCUIT\*/(.*?)/\*END_CIRCUIT\*/'
    old=re.search(pattern,html,re.DOTALL).group(1)
    if args.sync:
        html=re.sub(pattern,lambda _: '/*CIRCUIT*/'+current+'/*END_CIRCUIT*/',html,count=1,flags=re.DOTALL)
        PAGE.write_text(html,encoding='utf8')
    else:
        assert old==current,'Gate table differs. Rebuild with --sync after reviewing circuit changes.'
    structure=Structure()
    structure.feed(html)
    structure.close()
    assert not structure.tags and set(structure.anchors)<=structure.ids
    assert set(re.findall(r"\$\('([^']+)'\)",html))<=structure.ids
    assert not re.search(r'https?://|\bfetch\(|XMLHttpRequest|RV32v4[/\\]',html)
    assert 'RV32' in html.split('<script>')[0] and 'RV42' not in html.split('<script>')[0]
    print('Controller FFs',len(payload['ctrl']),'total gates',payload['count'],flush=True)
    process=subprocess.run(['node','-e',NODE,str(PAGE)],input=json.dumps(dict(cases=vectors(),maskActions=mask_actions())),text=True)
    if process.returncode:
        raise SystemExit(process.returncode)


NODE=r"""
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict')
const html=fs.readFileSync(process.argv[1],'utf8')
const source=html.split('<script>')[1].split('</script>')[0]
const {cases,maskActions}=JSON.parse(fs.readFileSync(0,'utf8'))
let saved,buffer
class Element{
 set value(v){this._value=String(v)}
 get value(){return this._value}
 set valueAsNumber(v){this.value=v}
 get valueAsNumber(){return Number(this.value)}
 constructor(){this.rows=[];this.children=[];this.checked=false;this.textContent='';this.classList={toggle(){}}}
 append(...arr){this.children.push(...arr)}
 replaceChildren(...arr){this.children=arr}
 setAttribute(key,val){this[key]=val}
 click(){saved=this}
}
const els={}
for(const [,id] of html.split('<script>')[0].matchAll(/ id="([^"]+)"/g)){
 assert(!els[id],'Repeated id '+id);els[id]=new Element()
}
els.example.selectedIndex=0;els.range.value='diff';els.input.valueAsNumber=5
els.operation.value='3';els.drawX.value='7';els.drawY.value='14';els.drawMask.value='0027';els.drawOn.checked=true;els.drawReg.value='x1'
const document={getElementById:k=>els[k],createElement:()=>new Element()}
const URL={createObjectURL:b=>{buffer=b;return 'blob:mock'},revokeObjectURL:()=>{}}
const check=(x,y,tag)=>assert.equal(JSON.stringify(x),JSON.stringify(y),tag)
const sandbox=vm.createContext({console,document,assert,check,URL,Blob,atob,btoa,cases,maskActions,setTimeout:fn=>fn()})
vm.runInContext(source,sandbox)
vm.runInContext(`
const rename=cases.find(c=>c.name==='rename')
const preload=cases.find(c=>c.name==='preload')
const gfxState=g=>[g.x,g.y,g.p,g.en,[...g.bg],[...layers(g).visible],layers(g).hit]
check(program,preload.words,'preload')
assert.equal(entries.length,0)
assert.equal(program[1],0x00108113)
assert.equal(program.filter(w=>w===19).length,3)
$('save').onclick()
$('commit').onclick();assert.equal(sim.cycles,5);assert.equal(sim.retired,2)
$('reset').onclick();$('sixteen').onclick()
assert.equal(sim.m[8],15);assert.equal($('screen').textContent,'0F')
assert(historyLog[2].t.overtook)
check(historyLog[3].t.issued,[1,3])
check(historyLog[5].t.squashed,[])
assert.equal(historyLog[6].state.m[8],15)
assert.equal(historyLog[5].state.m[8],0)
assert.equal(historyLog[11].t.gpuSlot,1)
$('history').onclick({target:{closest:()=>({dataset:{index:'2'}})}})
assert.equal(sim.cycles,3);assert($('ports').innerHTML.includes('发射口 1'))
$('prev').onclick();assert.equal(sim.cycles,2)
$('once').onclick();assert.equal(sim.cycles,3);assert.equal(historyLog.length,3)
$('five').onclick();assert.equal(sim.cycles,8)
const committed=sim.x.slice()
$('clearPipe').onclick()
check(sim.x,committed)
assert.equal(sim.pc,0);assert.equal(sim.m[8],15)
assert(inspect(sim,program,5).t.slots.every(r=>!r))
assert(inspect(sim,program,5).t.predictor.every(v=>!v))
function sample(i){$('example').selectedIndex=i;choose()}
sample(1);assert.equal(program[1],0x00308113)
assert.equal(entries.length,11)
assert.equal(entries.map(e=>e.lab.children[1].textContent).join(' '),'HOME NEXT 0 0 3 0 8 1 1 3 WRITE')
for(let i=0;i<entries.length;i++){const b=entries[i].box;assert(!b.disabled);b.checked=true;b.onchange();assert.equal(done,i+1)}
entries[10].box.checked=false;entries[10].box.onchange();assert.equal(done,10)
$('restart').onclick();assert.equal(done,0)
$('sixteen').onclick();assert.equal(sim.m[8],17)
$('range').value='all';guide()
assert.equal(entries.length,145);assert.equal(groups.length,16)
$('range').value='diff';guide()
for(let i=0;i<9;i++){
 sample(i);advance(32)
 console.log('Sample',i,'out',hx(sim.m[8],2),'retired',sim.retired,'dual',sim.dual,'bypass',sim.bypasses,'flush',sim.flushes)
 if(i===4)assert(sim.bypasses>0)
 if(i===8){
   check(historyLog[6].t.squashed,[6,7,8,9,10,11])
   assert.equal(historyLog[3].state.q[3],4294967295)
   assert.equal(historyLog[3].state.m[0],0)
   assert.equal(historyLog[13].state.m[8],6)
   assert.equal(sim.m[1],0)
 }
 assert.equal(sim.m[8],[15,17,0,0,7,5,6,5,6][i])
}
sample(7)
$('reset').onclick();$('protect').checked=true;$('protect').onchange()
advance(24);assert.equal(sim.m[4],0);assert.equal(sim.m[8],0)
$('protect').checked=false
for(const src of ['add x4,x0,x0','sw x1,32(x0)','beq x1,x1,2',Array(17).fill('nop').join('\\n')]){
 $('source').value=src;compile()
 assert(program===null&&$('error').textContent&&$('once').disabled)
}
sample(0)
$('input').valueAsNumber=256;$('input').oninput();advance(1);assert.equal(sim.cycles,0)
$('input').valueAsNumber=5;advance(175)
assert.equal(historyLog.length,128);assert.equal(sim.cycles,175)
const end=snapshot(sim)
rewind(0);$('prev').onclick();assert.equal(sim.cycles,47)
advance(128);check(sim,end)

const click=data=>({target:{closest:()=>({dataset:data})}})
const wordCase=(word,reg)=>{
 const lines=gpuAssembly(word,reg)
 assert(lines.length<=15)
 const text=lines.join('\\n')+'\\nbeq x0, x0, 0',words=assemble(text)
 const state=cpu()
 let received=[]
 for(let i=0;i<32;i++){
  const t=step(state,words,5)
  if(t.gpuValid)received.push(t.gpuWord)
 }
 check(received,[word],'command '+word.toString(16))
}
for(const word of [0,1,2,3,4,5,6,7,2047,2048,4095,4096,65535,0x123456,0x7fffff,0x800000,0x800001,0xFFFFFE,0xFFFFFF]){
 wordCase(word,'x3')
}
for(let k=0;k<25000;k++){
 const word=Math.imul(k+1,0xb83e7d)&0xffffff,reg=['x1','x2','x3'][k%3]
 const lines=gpuAssembly(word,reg)
 assert(lines.length<=15)
 const words=assemble(lines.join('\\n'))
 let val=0
 for(let i=0;i<lines.length-1;i++){
   const ins=decode(words[i],i)
   assert(ins.name==='ADDI'||ins.name==='ADD')
   val=((ins.rs1?val:0)+(ins.immediate?ins.offset:val))>>>0
 }
 assert.equal(val&0xffffff,word)
 assert.equal(decode(words[lines.length-1],lines.length-1).offset,40)
}
assert.throws(()=>assemble('lw x1,40(x0)'))
assert.throws(()=>assemble('addi x2,x0,0xFFF1'),/2047/)
assert.throws(()=>assemble('sw x1,44(x0)'))
for(const [op,w] of [[0,0],[1,0xabcd39],[2,0x1f3a],[3,0x3fb],[4,0x55e6c],[5,5],[6,6],[7,7]]){
 assert.equal(gpuWord(op,15,7,0xabcd,1),w)
}
sample(0);$('reset').onclick()
advance(11)
assert.equal(sim.gpu.commands,0)
assert.equal(inspect(sim,program,5).t.gpuSlot,1)
$('once').onclick()
assert.equal(sim.gpu.commands,1)
check([sim.gpu.x,sim.gpu.y,layers(sim.gpu).hit],[7,14,0])
$('prev').onclick();assert.equal(sim.gpu.commands,0)
$('clearPipe').onclick();assert.equal(sim.gpu.commands,0)
sample(1);advance(12)
check([sim.gpu.x,sim.gpu.y,layers(sim.gpu).hit],[1,14,1])
sample(9);check(program,rename.words)
sample(11);advance(16)
assert.equal(sim.gpu.en,0)
assert.equal(sim.gpu.commands,2)
sample(12);$('nextGPU').onclick()
assert.equal(sim.gpu.commands,1)
assert.equal(layers(sim.gpu).hit,0)
$('nextGPU').onclick()
assert.equal(sim.gpu.commands,2)
assert.equal(layers(sim.gpu).hit,1)
sample(14);check(program,cases.find(c=>c.name==='gravity').words,'arcade preload')
assert(entries.length>0)
$('edition').value='arcade';$('edition').onchange();assert.equal(entries.length,0)
advance(7);assert.equal(sim.m[8],0x81)
advance(1);assert.equal(sim.m[8],1)
assert.equal(sim.gpu.commands,0)
$('reset').onclick();$('input').valueAsNumber=0;advance(48);assert.equal(sim.m[8],0)
$('input').valueAsNumber=5;advance(16);assert.notEqual(sim.m[8],0)
sample(0);assert(entries.length>0)
$('edition').value='main';$('edition').onchange();assert.equal(entries.length,0)
console.log('PASS arcade ROM, pause, strobe, counter and per-edition diff')
sample(13);advance(32);assert.equal(sim.gpu.p,0x6996)
$('reset').onclick()
assert.equal(($('matrix').innerHTML.match(/data-cell=/g)||[]).length,384)
$('pad').onclick(click({action:'clear'}))
assert(sim.gpu.bg.every(v=>!v))
check([sim.gpu.x,sim.gpu.y,sim.gpu.p,sim.gpu.en],[6,10,39,1])
$('reset').onclick()
$('pad').onclick(click({action:'left'}))
assert.equal(sim.gpu.x,5);assert.equal(sim.cycles,0)
$('pad').onkeydown({key:'ArrowUp',preventDefault(){}})
assert.equal(sim.gpu.y,11)
let count=0
for(const action of maskActions){
 const [cmd,want]=action
 if(typeof cmd==='string')pressPad(sim.gpu,cmd)
 else drawCommand(sim.gpu,cmd)
 check(gfxState(sim.gpu),want,'drawing/control '+count++)
}
$('operation').value='4';$('operation').onchange()
$('drawMask').value='0000';$('drawMask').oninput()
$('maskBits').onclick(click({bit:15}))
assert.equal($('drawMask').value,'8000')
assert.equal(draft.word,0x40004)
const before=snapshot(sim)
$('preview').checked=true;$('preview').onchange()
check(sim,before)
$('replaceGPU').onclick();$('nextGPU').onclick()
assert.equal(sim.gpu.p,0x8000)
$('nextGPU').onclick()
assert.match($('gpuLog').textContent,/64/)
$('operation').value='2';$('operation').onchange()
$('matrix').onclick(click({cell:16*22+13}))
assert.equal(draft.word,2|(22<<3)|(13<<8)|(1<<12))
$('operation').value='1';$('operation').onchange()
$('drawMask').value='zz';$('drawMask').oninput()
assert(!draft&&$('replaceGPU').disabled)
$('drawMask').value='FFFF';$('drawMask').oninput()
assert(draft)
$('source').value='nop';compile()
$('insertGPU').onclick()
assert(program.some(w=>decode(w,0).store))
console.log('PASS drawing, physical pad, clipping, preview, next/rewind/clear, all samples and 25000 constants')

console.log('PASS editor, samples, checklist, controls, branch training, rewind')
let ticks=0,total=0
for(const test of cases){
 const state=cpu()
 for(const expect of test.rows){
  const [key,protect,clear]=expect
  const t=step(state,test.words,key,!!protect,!!clear)
  const actual=[key,protect,clear,t.retired,t.issued,t.squashed,t.overtook,
    state.pc,[...state.x],[...state.m],[...state.q],
    btoa(String.fromCharCode(...state.ff)),['0a','0b','1a','1b','result0','result1','sum','1sum','prop'].map(k=>t.alu[k]),
    [t.hold,t.move,t.flush,t.taken,t.resolve,t.fetch[0].pred,t.fetch[1].pred],
    [t.rat,t.predictor,t.slots.map(r=>r&&[r.pc,r.done,r.busy,r.ready,r.alive,r.lane,r.bypass,r.a?.q??-1,r.b?.q??-1])],
    [t.gpuH,t.gpuT,t.gpuValid,t.gpuWord,t.shortpair],gfxState(state.gpu)]
  check(actual,expect,test.name+' @ cycle '+state.cycles)
  ticks++;total+=t.retired.length
 }
}
console.log('PASS against sim4.Sim',cases.length,'cases',ticks,'cycles',total,'commits')
`,sandbox)
assert.equal(saved.download,'silica32-v51.bin')
assert.equal(buffer.size,64)
buffer.arrayBuffer().then(raw=>{
 const data=Buffer.from(raw)
 check(Array.from({length:16},(_,i)=>data.readUInt32LE(4*i)),cases.find(c=>c.name==='preload').words)
 console.log('PASS .bin little-endian export')
})
"""

if __name__ == '__main__':
    main()
