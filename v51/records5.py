"""Build a self-contained replay exclusively from accept5.py captures.

python -B records5.py             writes 交付/V51实机回放.html
python -B records5.py --check     validates the available inputs without writing
node qa/view5-test.cjs            exercises the generated page without a browser
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / '交付' / 'V51实机回放.html'
PAD = (
    ('cold5','冷启动'), ('pad_left','左移'), ('pad_right','右移'),
    ('pad_up','上移'), ('pad_down','下移'), ('pad_turn','旋转'),
    ('pad_home','归位'), ('pad_stamp','盖印'), ('pad_clear','清屏'),
)
CASES = (
    ('面板操作',PAD),
    ('完整推进',[('full_right','右移')]),
    ('CPU 演示','cpu_demo5'),
    ('双写测试','cpu_pair5'),
    ('端口单测',[
        ('bus_erase','清屏'),('bus_topline','顶行'),('bus_pixel','点亮像素'),
        ('bus_pattern','改图案'),('bus_hide','隐藏'),('bus_bottom','左下角'),
        ('bus_stamp','盖印'),('bus_home','归位'),('bus_unpixel','熄灭像素')]),
)


def integer(value, limit):
    if type(value) is not int or not 0 <= value < limit:
        raise ValueError('Expected a bounded unsigned integer')
    return value


def vector(value, size, limit, nullable=False):
    if not isinstance(value, list) or len(value) != size:
        raise ValueError('Unexpected array length')
    return [None if nullable and v is None else integer(v, limit) for v in value]


def frame(raw, cpu=False):
    """Allowlist numeric samples and fixed-length bit fields, never log text."""
    r = {k: integer(raw[k], limit) for k,limit in
         [('x',16),('y',32),('p',65536),('en',2),('hit',2),('busy',2),
          ('bridge',1<<24),('diff',1<<32)]}
    for k in ('screen','bg'):
        r[k] = vector(raw[k],24,65536)
    if cpu:
        r['tick'] = integer(raw['tick'],1<<53)
        r['cycle'] = integer(raw['cycle'],1<<32)
        r['command'] = None if raw['command'] is None else integer(raw['command'],1<<24)
        c = raw['cpu']
        panel = c['panel']
        if not isinstance(panel,list) or len(panel)!=8 or any(
                not re.fullmatch('[01]{8}', word) for word in panel):
            raise ValueError('Invalid ROB lamp bank')
        if not re.fullmatch('[0-9A-F?]{2}', c['display']):
            raise ValueError('Invalid hexadecimal display')
        r['cpu'] = dict(pc=integer(c['pc'],16), slots=vector(c['slots'],8,16,True),
                        regs=vector(c['regs'],3,1<<32), panel=panel, display=c['display'])
        for key,size,limit in [('ready',8,2),('busy',8,2),('q',8,1<<32),
                               ('mem',9,1<<32),('bht',4,4)]:
            if key in c:
                r['cpu'][key] = vector(c[key],size,limit)
    return r


def collect(qa=None):
    qa = ROOT / 'qa' if qa is None else Path(qa)
    data = []
    for title,source in CASES:
        cpu = isinstance(source,str)
        count = (12 if source=='cpu_demo5' else 9) if cpu else len(source)
        rows = []
        for key,label in ([(source,None)] if cpu else source):
            path = qa / (key+'.json')
            if not path.is_file():
                continue
            raw = json.loads(path.read_text(encoding='utf-8-sig'))
            for sample in (raw if cpu else [raw]):
                r = frame(sample,cpu)
                if cpu and rows and r['cycle'] <= rows[-1]['cycle']:
                    raise ValueError(f'{key} contains non-increasing sample indices')
                r.update(key=key,label=str(r['cycle']) if cpu else label,
                         mode='cold' if key=='cold5' else 'wait' if key=='full_right' else 'bench' if key.startswith('bus_') else 'fast')
                rows.append(r)
        data.append(dict(title=title,count=count,rows=rows,cpu=cpu))
    return data


PAGE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>硅光 32 V5.1 · 实机回放</title>
<style>
:root{color-scheme:dark;--bg:#0a141a;--panel:#10232a;--text:#eef8f5;--muted:#a6bcc3;--hot:#ffc06a;--cyan:#79ead3;--line:#2b454c;--inset:#09171c;--mono:Consolas,"SFMono-Regular",monospace;--bad:#ffa2a0}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.6 "Microsoft YaHei UI","PingFang SC",sans-serif}
main{max-width:1190px;margin:auto;padding:24px 25px 44px}
h1,h2,p{margin:0}h1{font-size:27px;letter-spacing:.04em}h2{font-size:17px;font-weight:600}
small,.sub,footer{color:var(--muted);font-size:13px}
.row,header,nav,.controls,.stepper{display:flex;align-items:center;flex-wrap:wrap;gap:9px}
.row,header{justify-content:space-between}
header{border-bottom:1px solid var(--line);padding-bottom:14px}
code,.mono,.counter,.label,.number{font-family:var(--mono);font-variant-numeric:tabular-nums}
.label{letter-spacing:.13em;font-size:13px;font-weight:600;color:var(--cyan)}
strong,.cyan{color:var(--cyan)}code,.amber{color:var(--hot)}.red{color:var(--bad)}
section,details{padding:17px 19px;background:var(--panel);border:1px solid var(--line);border-radius:12px;min-width:0}
button,summary{cursor:pointer}
button{border:1px solid #3a5963;border-radius:7px;background:#19323a;color:var(--text);font:inherit;font-size:14px;padding:6px 12px;min-height:36px}
button[aria-pressed=true],button[aria-current=step]{color:#062329;background:var(--cyan);border-color:var(--cyan);font-weight:700}
button:disabled{opacity:.46;cursor:default}button:hover:not(:disabled){border-color:var(--cyan)}
:focus-visible{outline:2px solid var(--hot);outline-offset:3px}
nav{margin:15px 0 11px}nav button{flex:1 1 125px}nav .warn,.stepper .warn{box-shadow:inset 0 -3px var(--hot)}nav .fail,.stepper .fail{box-shadow:inset 0 -3px #e57974}
.stepper{margin:11px 0 8px;gap:6px}.stepper button{flex:1 0 40px;max-width:108px;padding:4px 8px}
#headline{font-size:18px}#details{font-size:14px}
#partial:not(:empty){margin:10px 0;color:var(--hot)}
#summary{font-size:14px}#check{font-weight:600}
.deck,.planes,.spriteRow,.metrics,.cpuGrid{display:grid;gap:13px}
.deck{grid-template-columns:minmax(0,1.5fr) minmax(335px,1fr);margin-top:13px;align-items:start}
.planes{grid-template-columns:1fr 1fr;margin-bottom:10px}
.plane{min-width:0}.plane .row{margin-bottom:9px;gap:4px}
.raster{position:relative;display:grid;grid-template-columns:repeat(16,1fr);grid-template-rows:repeat(24,1fr);aspect-ratio:2/3;width:100%;gap:2px;background:#071115;outline:4px solid #08191f;outline-offset:1px;border-radius:3px;cursor:crosshair;touch-action:manipulation}
#matrices .planes{gap:21px;padding:0 4px}
.pixel{background:#162e35;border-radius:1.5px;display:block;min-width:0;min-height:0}
#screen .lit{background:var(--hot);box-shadow:0 0 7px #ffc06a39,inset 0 0 0 1px #ffe5aa99}
#bg .lit{background:var(--cyan);box-shadow:inset 0 0 0 1px #c9ffe788}
#shape .lit{background:#ceb4ff}
.pick{outline:1.5px solid white;outline-offset:-1px;z-index:1;box-shadow:inset 0 0 0 2px #18212a!important}
.pixel:hover{outline:1px solid white}
#readout{margin:14px 0 4px;background:var(--inset);border-radius:7px;padding:8px 10px;display:flex;justify-content:space-between;gap:5px;flex-wrap:wrap}
.spriteRow{grid-template-columns:95px auto;align-items:center;margin-top:12px;gap:16px}
#shape{grid-template-columns:repeat(4,1fr);grid-template-rows:repeat(4,1fr);aspect-ratio:1;cursor:default}
.metric,.fact{background:var(--inset);border-radius:7px;padding:8px 11px;min-width:0}
.metrics,.cpuGrid{grid-template-columns:1fr 1fr;gap:7px;margin:10px 0}
.metric b{display:block;font:600 19px/1.5 var(--mono)}
.fact{display:flex;justify-content:space-between;flex-wrap:wrap;gap:4px}
.fact code{font-size:15px}
.lamps,.tags{display:flex;flex-wrap:wrap;gap:8px;margin-top:11px}
.lamps span{border-radius:6px;background:#112027;color:var(--muted);padding:5px 9px;font-size:13px}
.lamps .on{color:var(--hot);background:#372b1b}.lamps .hit{color:var(--bad);background:#41262b}
aside section+section,details{margin-top:13px}
#command{font-size:14px;margin:7px 0 2px}
#method{font-size:13px;color:var(--muted);margin-top:4px}
#busText{display:flex;align-items:center;gap:9px;justify-content:space-between;margin:8px 0 5px}
#bridge{font-size:21px}
.bits{display:grid;gap:3px;grid-template-columns:repeat(24,1fr);margin-bottom:4px}
.bits i{background:#29454c;height:12px;border-radius:2px}.bits i.on{background:var(--cyan)}
.bits i:nth-child(8n){margin-right:3px}
.cpuGrid .full{grid-column:1/-1}.tags{font-size:14px;color:var(--muted)}
#rob{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:3px;margin:5px 0 9px}
#rob span{display:block;text-align:center;padding:4px 0;border-radius:4px;background:var(--inset);font:16px var(--mono)}
#rob span.sel{color:var(--hot);box-shadow:inset 0 -2px var(--hot)}
#regs{display:flex;gap:8px;justify-content:space-between;flex-wrap:wrap;font-size:13px}
summary{font-size:15px;font-weight:600}details p,footer p{margin-top:7px}
pre{max-height:320px;overflow:auto;background:var(--inset);font:13px/1.5 var(--mono);padding:10px}
[hidden]{display:none!important}
@media(max-width:940px){main{padding:17px 13px 34px}.deck{grid-template-columns:minmax(0,1fr)}aside{display:grid;grid-template-columns:1fr 1fr;gap:12px}aside section+section{margin:0}section,details{padding:14px}.raster{max-width:285px;margin:auto}.plane .row{max-width:285px;margin:0 auto 9px}}
@media(max-width:615px){body{font-size:14px}h1{font-size:23px}h2{font-size:15px}nav{gap:6px}nav button{flex:1 1 43%;padding:5px}main{padding:14px 10px 30px}section,details{padding:12px}.raster{gap:1px;outline-width:2px}#matrices .planes{gap:13px;padding:0 1px}.plane .row{display:block;margin-bottom:6px}aside{display:block}aside section+section{margin-top:11px}.controls{width:100%;gap:6px}.controls button{flex:1;padding:6px 8px}.stepper button{font-size:13px;flex-basis:15%;max-width:none;padding:4px}.stepper{gap:4px}#headline{font-size:16px}.spriteRow{grid-template-columns:76px auto}#readout{font-size:13px}.bits{gap:2px}}
</style>
</head>
<body><main>
<header>
 <div><div class="label">SILICA 32 / V5.1</div><h1>红石图形处理器 · 实机回放</h1></div>
 <div><div id="summary"></div><div class="sub">Minecraft Java 26.4.1 · 离线采样记录</div></div>
</header>
<nav id="tabs" aria-label="测试组"></nav>
<p id="partial"></p>
<section>
 <div class="row">
  <div><strong id="headline" aria-live="polite"></strong>　<span id="check"></span></div>
  <div class="controls"><button id="prev">← 上一帧</button><button id="next">下一帧 →</button><button id="play">播放</button></div>
 </div>
 <div class="stepper" id="steps" aria-label="跳到指定样本"></div>
 <p id="details"></p><p id="method"></p>
</section>
<div id="replay" hidden>
 <div class="deck">
  <section id="matrices">
   <div class="planes">
    <div class="plane"><div class="row"><h2 class="amber">实体灯屏</h2><small id="litCount"></small></div><div id="screen" class="raster" role="img" aria-label="实体灯屏，16 列 24 行"></div></div>
    <div class="plane"><div class="row"><h2 class="cyan">背景显存 VRAM</h2><small id="bgCount"></small></div><div id="bg" class="raster" role="img" aria-label="显存，16 列 24 行"></div></div>
   </div>
   <div id="readout" aria-live="polite"></div>
   <p class="sub">点选像素可对照两层。左下角为 (0, 0)，向右为 X，向上为 Y。灯屏直接显示实测亮灭。显存只保存背景。</p>
  </section>
  <aside>
   <section>
    <div class="row"><h2>精灵 Sprite</h2><small id="visibility"></small></div>
    <div class="spriteRow">
     <div id="shape" class="raster" role="img" aria-label="精灵图案，4 列 4 行"></div>
     <div><div class="fact"><small>左下角</small><code id="xy"></code></div><div class="fact" style="margin-top:6px"><small>图案寄存器</small><code id="pattern"></code></div></div>
    </div>
    <div class="lamps" id="lamps"></div>
   </section>
   <section>
    <div class="row"><h2>图形总线</h2><small>地址 40 · 24 位</small></div>
    <div id="busText"><small>桥接锁存值</small><code id="bridge"></code></div>
    <div id="bits" class="bits" aria-hidden="true"></div>
    <div class="row sub"><span>位 23</span><span>位 0</span></div>
    <p id="command"></p>
    <p class="sub">没有新写入时，桥接电路仍保留上一个命令字。面板按键走独立线路。</p>
   </section>
   <section id="cpu" hidden>
    <div class="row"><h2>CPU 提交与取指</h2><small id="tick"></small></div>
    <div class="metrics" id="meters"></div>
    <div id="regs"></div>
    <div id="commits" class="cpuGrid"></div>
    <div class="row sub"><span>ROB 槽 0 → 7 · 数字为 ROM 行号</span><span class="amber">金色为待提交</span></div>
    <div id="rob"></div>
    <p class="sub">本拍提交行号由前一拍的提交灯和槽位推读。当前灯号指向下一拍。首拍缺少前一拍记录，无法反推。</p>
   </section>
   <section id="panelHelp">
    <h2>看懂图层</h2>
    <p class="sub">精灵可以在背景上移动。盖印会把精灵写入显存，覆盖位置若与精灵重合，碰撞灯会亮。清屏会清空背景，精灵仍可见。</p>
   </section>
  </aside>
 </div>
 <details><summary>当前采样原值</summary><pre id="raw"></pre></details>
</div>
<details><summary>验收方式与覆盖范围</summary>
 <div id="coverage"></div>
 <p>冷启动直接读取初始状态。面板按键从初始图案开始依次测试，每次等待 3,600 个游戏刻。完整推进组重新初始化后只按一次右移，使用 @wait 推进全部游戏刻。</p>
 <p>其余按键和 CPU 测试使用 @fast 驱动原版计划方块刻，跳过无事件区间和生物、随机刻等其他系统。CPU 连续运行周期为 3,360 游戏刻，每拍采样一次，游戏刻数在本批内计数，末拍含停机等待。</p>
 <p>端口单测使用临时测试电路直接驱动 24 位接口，逐条触发八种操作码。每条命令依次等待 38 刻、请求 22 刻、等待 3,300 刻，均用 @fast。该组只验证显示控制器，CPU 没有执行这些写入。</p>
 <p>每个像素由 5 × 5 盏灯组成。冷启动、按键和端口单测核对全部 9,600 盏灯，CPU 测试读取 384 个中心灯。页面按中心灯数据重现点阵，并保留图形验收差异总数。</p>
 <p>CPU 测试允许采样时 BUSY 尚未熄灭。对应的差异会单独标示。回放仅展示已有样本，播放速度与实机频率无关。</p>
</details>
<footer><p>使用左右方向键前后查看，按 Home 或 End 跳到组内首末样本。屏幕和显存的行值、精灵图案及总线字均用十六进制表示。</p></footer>
</main>
<script>
'use strict';
const groups=__CAPTURES__;
const $=id=>document.getElementById(id);
const hex=(v,n)=>v.toString(16).toUpperCase().padStart(n,'0');
const bit=(n,k)=>(n>>>k)&1;
const count=words=>words.reduce((n,w)=>n+w.toString(2).split('1').length-1,0);
const total=groups.flatMap(g=>g.rows),plan=groups.reduce((n,g)=>n+g.count,0);
const allowed=r=>r.cpu&&r.busy===1&&r.diff===1;
const severity=r=>r.diff?(allowed(r)?'warn':'fail'):'';
const difference=total.filter(r=>r.diff>0);
let group=Math.max(0,groups.findIndex(g=>g.rows.length)),index=0,timer=null,pick=null;
function grid(id,words,size){
 let cells='';
 for(let y=words.length-1;y>=0;y--)for(let x=0;x<size;x++){
  const k=y*size+x,on=bit(words[y],x);
  cells+='<span class="pixel'+(on?' lit':'')+(size===16&&pick===k?' pick':'')+'" data-cell="'+k+'" title="('+x+', '+y+') · '+on+'"></span>'
 }
 $(id).innerHTML=cells
}
function planes(r){
 grid('screen',r.screen,16);grid('bg',r.bg,16);
 $('litCount').textContent=count(r.screen)+' 个亮点';$('bgCount').textContent=count(r.bg)+' 个置位';
 if(pick===null){
  $('readout').innerHTML='<span>16 列 × 24 行</span><span class="sub">选中一点查看行数据</span>';return
 }
 const x=pick%16,y=Math.floor(pick/16);
 $('readout').innerHTML='<span>像素 ('+x+', '+y+')</span><span class="amber">灯 '+bit(r.screen[y],x)+' · 行值 '+hex(r.screen[y],4)+'</span><span class="cyan">显存 '+bit(r.bg[y],x)+' · 行值 '+hex(r.bg[y],4)+'</span>'
}
function sprite(r){
 grid('shape',[0,1,2,3].map(k=>(r.p>>>(k*4))&15),4);
 $('visibility').textContent=r.en?'显示中':'已隐藏';
 $('xy').textContent='('+r.x+', '+r.y+')';
 $('pattern').textContent='0x'+hex(r.p,4);
 $('lamps').innerHTML='<span class="'+(r.hit?'hit':'')+'">'+(r.hit?'● 碰撞灯亮':'○ 碰撞灯灭')+'</span><span class="'+(r.busy?'on':'')+'">'+(r.busy?'● BUSY 亮':'○ BUSY 灭')+'</span>'
}
function decode(w){
 const row=(w>>>3)&31,data=w>>>8;
 return ['清空背景','写入背景第 '+row+' 行，行值 '+hex(data,4),
   '像素 ('+(data&15)+', '+row+') 置 '+bit(data,4),
   '移动到 ('+(row&15)+', '+((w>>>7)&31)+')',
   '图案改为 '+hex((w>>>3)&65535,4),'盖印','隐藏精灵','精灵归位'][w&7]
}
function bus(r){
 $('bridge').textContent='0x'+hex(r.bridge,6);
 $('bits').innerHTML=Array.from({length:24},(_,k)=>'<i class="'+(bit(r.bridge,23-k)?'on':'')+'"></i>').join('');
 $('command').innerHTML=r.mode==='bench'?'外部测试信号 · '+decode(r.bridge):!r.cpu?'本组未采集 CPU 提交口。':r.command===null?'本拍没有写入图形命令。':
  '本拍写入 <code>0x'+hex(r.command,6)+'</code>　'+decode(r.command)
}
function retired(c){
 if(!c)return '无前序样本';
 const ids=[0,1].filter(j=>c.panel[0][j]==='1').map(j=>c.slots[j]===null?'槽 '+j+' 空':'行 '+c.slots[j]);
 return ids.join('、')||'无'
}
function cpu(r,previous){
 const c=r.cpu;
 $('cpu').hidden=!c;$('panelHelp').hidden=!!c;
 if(!c)return;
 const metric=(title,value,cls='cyan')=>'<div class="metric"><small>'+title+'</small><b class="'+cls+'">'+value+'</b></div>';
 $('meters').innerHTML=metric('取指 PC · 行',c.pc)+metric('数码管 · HEX',c.display,'amber');
 $('tick').textContent='批内 '+r.tick+' 游戏刻';
 $('regs').innerHTML=c.regs.map((v,j)=>'<span>x'+(j+1)+' <code>'+hex(v,8)+'</code></span>').join('');
 const prev=previous&&previous.cycle+1===r.cycle?previous.cpu:null;
 $('commits').innerHTML='<div class="full fact"><small>本拍提交 · 据上拍灯号</small><strong>'+retired(prev)+'</strong></div>'+
  '<div class="full fact"><small>下一拍待提交</small><span class="amber">'+retired(c)+'</span></div>';
 $('rob').innerHTML=c.slots.map((v,j)=>'<span class="'+(j<2&&c.panel[0][j]==='1'?'sel':'')+'">'+(v??'·')+'</span>').join('')
}
function describe(r,previous){
 if(r.mode==='cold')return '冷启动读数。对照两张点阵，观察背景上方的精灵。';
 if(r.mode==='wait')return '从初始图案独立右移一次，使用完整服务器游戏刻核对。';
 if(r.mode==='bench')return '外部测试电路直接驱动图形接口。'+decode(r.bridge)+'。';
 if(r.cpu){
  if(r.command!==null)return 'CPU 向地址 40 写入图形命令。'+decode(r.command)+'。';
  if(r.cpu.panel[0][6]==='1')return '当前冲刷灯亮，下一拍会丢弃预测错误路径上的指令。';
  return r.key==='cpu_demo5'?'演示程序先计算数码管输出，再根据计算结果设置精灵位置。':'两条相邻的存储指令都写地址 40。取指时拆开这对指令，观察第 6、7 拍先后提交的命令。'
 }
 if(r.key==='pad_stamp')return '对比显存和实体灯屏，检查盖印后背景中新增的像素与碰撞灯。';
 if(r.key==='pad_clear')return '清屏只清除背景。查看精灵图案及灯屏上保留的像素。';
 if(r.key==='pad_home')return '归位会恢复精灵的初始位置和图案。';
 if(r.key==='pad_turn')return '对照 4 × 4 图案和灯屏上的旋转结果。';
 return '面板'+r.label+'一次。'+(previous?'上一样本的精灵坐标为 ('+previous.x+', '+previous.y+')。':'')
}
function render(){
 const g=groups[group],r=g.rows[index],prev=g.rows[index-1];
 $('tabs').innerHTML=groups.map((a,k)=>'<button data-g="'+k+'" class="'+(a.rows.some(v=>severity(v)==='fail')?'fail':a.rows.some(v=>v.diff)?'warn':'')+
   '" aria-pressed="'+(k===group)+'" '+(a.rows.length?'':'disabled')+'>'+a.title+'　'+a.rows.length+'/'+a.count+'</button>').join('');
 $('prev').disabled=!index;$('next').disabled=index>=g.rows.length-1;$('play').disabled=g.rows.length<2;
 $('steps').innerHTML=g.rows.map((s,j)=>'<button data-i="'+j+'" class="'+severity(s)+'" aria-current="'+(j===index?'step':'false')+'">'+s.label+(s.diff?' ·':'')+'</button>').join('');
 $('replay').hidden=!r;
 if(!r){$('headline').textContent='暂无可回放的验收样本';return}
 $('headline').textContent=g.title+'　'+(r.cpu?'第 '+r.cycle+' 拍':r.label);
 $('check').className=allowed(r)?'amber':r.diff?'red':'cyan';
 $('check').textContent=allowed(r)?'1 处差异 · BUSY 仍亮':r.diff?r.diff+' 处图形差异':'图形核对无差异';
 $('details').textContent=describe(r,prev);
 $('method').textContent=r.key+'.json　'+(r.mode==='cold'?'直接读取初始状态':r.mode==='wait'?'@wait · 3,600 个完整游戏刻':r.mode==='bench'?'@fast · 端口单测 3,360 游戏刻':'@fast · 仅执行原版计划方块刻'+(r.cpu?'':' · 等待 3,600 游戏刻'))+
   (r.cpu?'　核对 384 个中心灯':'　核对 9,600 盏实体灯');
 planes(r);sprite(r);bus(r);cpu(r,prev);
 const {key,label,mode,...fields}=r;$('raw').textContent=JSON.stringify(fields,null,2)
}
function stop(){clearInterval(timer);timer=null;$('play').textContent='播放'}
function move(g,i,auto=false){
 if(!auto)stop();
 group=g;index=Math.max(0,Math.min(i,groups[g].rows.length-1));
 render();
 if(index>=groups[g].rows.length-1)stop()
}
$('tabs').onclick=e=>{const b=e.target.closest('button');if(b&&!b.disabled)move(Number(b.dataset.g),0)};
$('steps').onclick=e=>{const b=e.target.closest('button');if(b)move(group,Number(b.dataset.i))};
$('prev').onclick=()=>move(group,index-1);
$('next').onclick=()=>move(group,index+1);
$('play').onclick=()=>{
 if(timer){stop();return}
 if(index===groups[group].rows.length-1)move(group,0);
 $('play').textContent='暂停';timer=setInterval(()=>move(group,index+1,true),1300)
};
$('screen').onclick=$('bg').onclick=e=>{
 const p=e.target.closest('[data-cell]');if(!p)return;
 const k=Number(p.dataset.cell);pick=pick===k?null:k;
 planes(groups[group].rows[index])
};
document.addEventListener('keydown',e=>{
 if(e.ctrlKey||e.altKey||e.metaKey)return;
 const dest={ArrowLeft:index-1,ArrowRight:index+1,Home:0,End:groups[group].rows.length-1};
 if(Object.hasOwn(dest,e.key)){e.preventDefault();move(group,dest[e.key])}
});
$('summary').innerHTML='已采集 <strong>'+total.length+' / '+plan+'</strong> 个样本　'+
 (difference.length?'<span class="amber">'+difference.length+' 个样本含差异</span>':total.length?'图形核对无差异':'暂无数据');
const partial=groups.filter(g=>g.rows.length!==g.count);
$('partial').textContent=partial.length?'仅展示已有记录。'+partial.map(g=>g.title+' '+g.rows.length+'/'+g.count).join('，')+'。':'';
$('coverage').innerHTML=groups.map(g=>{
 const diffs=g.rows.filter(r=>r.diff);
 return '<p><strong>'+g.title+'</strong>　'+g.rows.length+'/'+g.count+' 个样本'+
  (diffs.length?'　'+diffs.map(r=>(r.cpu?'第 '+r.cycle+' 拍':r.label)+' '+r.diff+' 处'+(allowed(r)?'（BUSY）':'')).join('，'):'')+'</p>'
}).join('');
render();
</script>
</body>
</html>"""


def render(data):
    return PAGE.replace('__CAPTURES__',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    data=collect()
    for group in data:
        differences=[(r['label'],r['diff'],r['busy']) for r in group['rows'] if r['diff']]
        print(group['title'],len(group['rows']),'/',group['count'],'differences',differences)
    page=render(data)
    if not args.check:
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_text(page,encoding='utf-8')
        print(OUTPUT.name)


if __name__=='__main__':
    main()
