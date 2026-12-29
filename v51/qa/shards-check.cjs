// node qa/shards-check.cjs [path/to/星港落晶.html]
// VM-only behavioral checks and a reusable bridge for hardware comparisons.
'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');

function load(file=path.join(__dirname,'../交付/星港落晶.html')) {
 const source=fs.readFileSync(file,'utf8');
 assert.doesNotMatch(source,/https?:\/\/|file:\/\/|fetch\s*\(|WebSocket|localStorage|src\s*=|<iframe|<audio|[A-Za-z]:[\\\/]/i);
 const nodes={},events={},timeouts=new Map();
 let clock=0,tag=1;
 for(const [,id] of source.matchAll(/\bid="([^"]+)"/g)) {
  assert(!Object.hasOwn(nodes,id),id);
  const cls=new Set();
  nodes[id]={id,open:false,style:{},attrs:{},tagName:'BUTTON',classList:{add:n=>cls.add(n),remove:n=>cls.delete(n)},
   setAttribute(k,v){this.attrs[k]=v},showModal(){this.open=true},close(){this.open=false},blur(){}};
 }
 for(const [,id] of source.split('<script>')[0].matchAll(/\bhref="#([^"]+)"/g))assert(Object.hasOwn(nodes,id),'missing SVG '+id);
 const doc={
  hidden:false,
  getElementById(id){assert(Object.hasOwn(nodes,id),id);return nodes[id]},
  addEventListener(e,fn){events[e]=fn}
 };
 const context=vm.createContext({window:{},document:doc,performance:{now:()=>clock},
  setTimeout(fn,ms){let id=tag++;timeouts.set(id,{fn,at:clock+ms});return id},
  clearTimeout(id){timeouts.delete(id)}});
 const js=source.split('<script>')[1].split('</script>')[0];
 vm.runInContext(js,context,{timeout:3000});
 const api=context.window.shardsTest;
 const advance=ms=>{
  const end=clock+ms;
  for(let n=0;n<1e4;n++){
   const next=[...timeouts].sort((a,b)=>a[1].at-b[1].at)[0];
   if(!next||next[1].at>end){clock=end;return}
   clock=next[1].at;timeouts.delete(next[0]);next[1].fn();
  }
  throw Error('timer loop');
 };
 return {api,doc,nodes,events,advance,
  click:id=>nodes[id].onclick({currentTarget:nodes[id],detail:1}),
  key:(code,repeat=false)=>events.keydown({code,repeat,target:{tagName:'BODY'},preventDefault(){}})};
}
module.exports=load;
if(require.main!==module)return;

const {api,doc,nodes,events,advance,click,key}=load(process.argv[2]);
const plain=o=>JSON.parse(JSON.stringify(o));
const match=(a,b)=>assert.deepEqual(plain(a),plain(b));
const initial={rows:[0,0,0,0,0,0,0,0],x:2,y:6,p:7,kind:0,phase:'play',score:0,total:0};
match(api.state(),initial);
advance(6000);match(api.state(),initial);
assert.equal((nodes.wells.innerHTML.match(/#empty/g)||[]).length,48);
assert.equal((nodes.blocks.innerHTML.match(/#live/g)||[]).length,3);
assert.equal((nodes.blocks.innerHTML.match(/#ghost/g)||[]).length,3);
click('hint');assert(!nodes.blocks.innerHTML.includes('#ghost'));click('hint');
click('toggle');advance(1199);assert.equal(api.state().y,6);
advance(1);assert.equal(api.state().y,5);
advance(1000);click('toggle');advance(18000);assert.equal(api.state().y,5);
click('resume');advance(199);assert.equal(api.state().y,5);
advance(1);assert.equal(api.state().y,4);
key('ArrowLeft');assert.equal(api.state().x,1);
key('KeyW');assert.equal(api.state().p,13);
key('KeyD');assert.equal(api.state().x,2);
key('KeyS');assert.equal(api.state().y,3);
click('help');assert(nodes.rules.open);advance(2400);assert.equal(api.state().y,3);
click('close');key('KeyP');advance(1200);assert.equal(api.state().y,2);
doc.hidden=true;events.visibilitychange();advance(1200);assert.equal(api.state().y,2);
doc.hidden=false;key('KeyR');match(api.state(),initial);
click('manual');click('left');click('left');click('left');assert.equal(api.state().x,0);
click('right');key('KeyD',true);assert.equal(api.state().x,1);
click('turn');assert.equal(api.state().p,13);
advance(6000);assert.equal(api.state().y,6);
key('Space');assert.equal(api.state().phase,'settle');
match(api.state().rows,[2,6,0,0,0,0,0,0]);
assert(!nodes.blocks.innerHTML.includes('#live'));
click('turn');assert.equal(api.state().p,9);assert.equal(api.state().phase,'play');
api.reset();api.auto(true);advance(8400);assert.equal(api.state().phase,'settle');
advance(1200);assert.equal(api.state().phase,'play');api.auto(false);
api.reset();
let n=0;
while(api.state().phase!=='over'&&n++<50)click('drop');
assert.equal(api.state().phase,'over');
assert.equal(nodes.veil.hidden,false);click('resume');match(api.state(),initial);
let copy=api.state();copy.rows[0]=25;match(api.state(),initial);

// Independent board oracle uses Cartesian sets instead of packed row tests.
const masks={7:[[0,0],[1,0],[0,1]],13:[[0,0],[0,1],[1,1]],14:[[1,0],[0,1],[1,1]],
 11:[[0,0],[1,0],[1,1]],9:[[0,0],[1,1]],6:[[1,0],[0,1]]};
const turn={7:13,13:14,14:11,11:7,9:6,6:9};
function oracle(a,op){
 if(op==='reset')return plain(initial);
 const s=plain(a);
 if(s.phase==='over')return s;
 const bg=new Set();
 for(let i=0;i<48;i++) if(s.rows[Math.floor(i/6)]&2**(i%6)) bg.add(i);
 const free=(x,y,p)=>masks[p].every(([u,v])=>x+u>=0&&x+u<6&&y+v>=0&&y+v<8&&!bg.has(x+u+6*(y+v)));
 if(s.phase==='settle'){
  for(let y=0;y<8;y++)if([0,1,2,3,4,5].every(x=>bg.has(x+6*y))){
   for(let i=y;i<7;i++)s.rows[i]=s.rows[i+1];
   s.rows[7]=0;s.total++;s.score=s.total%16;return s;
  }
  s.phase=free(s.x,s.y,s.p)?'play':'over';
  return s;
 }
 if(op==='drop')while(free(s.x,s.y-1,s.p))s.y--;
 let {x,y,p}=s;
 if(op==='turn')p=turn[p];
 if(op==='down'||op==='drop')y--;
 if(op==='left')x--;
 if(op==='right')x++;
 if(free(x,y,p))Object.assign(s,{x,y,p});
 else if(y<s.y){
  for(let [u,v] of masks[s.p])s.rows[s.y+v]+=2**(s.x+u);
  s.phase='settle';s.kind=1-s.kind;s.p=s.kind?9:7;s.x=2;s.y=6;
 }
 return s;
}
let seed=2212026;
function rand(n){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return Math.floor(seed/4294967296*n)}
let checks=0;
function verify(input){
 const original=plain(input);
 for(let op of ['left','right','turn','down','drop','reset']){
  let result=api.transition(input,op);
  match(result,oracle(original,op));
  if(op==='drop'&&input.phase==='play'){
   let q=input;for(let j=0;j<8&&q.phase==='play';j++)q=api.transition(q,'down');
   match(q,result);
  }
  match(input,original);checks++;
 }
}
for(let i=0;i<4096;i++){
 const s=plain(initial);
 s.total=rand(128);s.score=s.total%16;s.rows=s.rows.map(()=>rand(64));
 s.x=rand(5);s.y=rand(7);s.p=[7,13,14,11,9,6][rand(6)];s.kind=+(s.p===9||s.p===6);
 for(let [u,v] of masks[s.p])s.rows[s.y+v]&=~(1<<(s.x+u));
 verify(s);
}
for(let i=0;i<512;i++){
 const s=plain(initial);
 s.phase='settle';s.total=15;s.score=15;s.rows=s.rows.map((_,y)=>i>>y&1?63:y+1);
 s.kind=i>>8;s.p=s.kind?9:7;
 verify(s);
}
const sequence={...plain(initial),rows:[51,63,48,63,0,0,0,0],total:15,score:15,phase:'settle'};
let cleared=api.transition(sequence,'drop');assert.equal(cleared.score,0);assert.equal(cleared.total,16);
match(cleared.rows,[51,48,63,0,0,0,0,0]);assert.equal(cleared.phase,'settle');
cleared=api.transition(cleared,'left');assert.equal(cleared.score,1);match(cleared.rows,[51,48,0,0,0,0,0,0]);
assert.equal(api.transition(cleared,'down').phase,'play');
console.log('PASS',checks,'independent transitions, timers, keyboard, controls, modal, visibility, ghost, snapshots, double clear, wrap and game over');

// Find an actual short sequence from the empty board and validate the UI state.
function search(s,depth){
 if(s.total)return [];
 if(s.phase==='over')return null;
 if(s.phase==='settle'){
  const q=search(oracle(s,'down'),depth);
  return q&&['down',...q];
 }
 if(!depth)return null;
 for(let r=0;r<(s.kind?2:4);r++)for(let x=0;x<5;x++){
  let ops=[...Array(r).fill('turn'),...Array(Math.abs(2-x)).fill(x<2?'left':'right'),'drop'];
  const q=search(ops.reduce(oracle,s),depth-1);
  if(q)return [...ops,...q];
 }
 return null;
}
let seq=search(initial,4);
assert(seq);api.reset();let state=plain(initial);
for(const action of seq){
 state=oracle(state,action);match(api.step(action),state);
}
assert.equal(api.state().total,1);assert.equal(nodes.total.textContent,'01');assert.equal(nodes.bits.textContent,'0001');
console.log('PASS first clear from reset',seq.join(' '));
