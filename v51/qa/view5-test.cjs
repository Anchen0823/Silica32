// Offline smoke test: node qa/view5-test.cjs. No browser or game needed.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(path.resolve(__dirname,'../交付/V51实机回放.html'),'utf8');
assert.doesNotMatch(html,/https?:\/\/|file:\/\/|(?:[A-Z]:[\\/])|\/(?:home|Users)\/|(?:href|src)\s*=|XMLHttpRequest|fetch\s*\(|WebSocket|localStorage/i);
const elements=Object.fromEntries([...html.split('<script>')[0].matchAll(/ id="([^"]+)"/g)].map(m=>[m[1],{}]));
let key,callback;
const document={
  getElementById(id){assert(Object.hasOwn(elements,id),id);return elements[id]},
  addEventListener(type,fn){assert.equal(type,'keydown');key=fn}
};
const context=vm.createContext({
  document,
  setInterval(fn){callback=fn;return 1},
  clearInterval(){callback=null}
});
const run=src=>vm.runInContext(src,context,{timeout:5000});
run(html.split('<script>')[1].split('</script>')[0]);
const groups=JSON.parse(run('JSON.stringify(groups)'));
const press=k=>key({key:k,preventDefault(){}});
const click=(target,data)=>elements[target].onclick({target:{closest:()=>({dataset:data})}});
function lights(id,words,size) {
  const items=[...elements[id].innerHTML.matchAll(/class="pixel([^"]*)" data-cell="(\d+)"/g)];
  assert.equal(items.length,words.length*size);
  for(const [i,match] of items.entries()){
    const x=i%size,y=words.length-1-Math.floor(i/size);
    assert.equal(+match[2],y*size+x);
    assert.equal(+match[1].includes('lit'),(words[y]>>>x)&1);
  }
}
let n=0;
for(const [g,{rows}] of groups.entries()){
  assert.equal(rows.length,groups[g].count,'Incomplete capture group '+g);
  click('tabs',{g});
  assert(elements.prev.disabled);
  for(const [i,r] of rows.entries()){
    click('steps',{i});
    const source=JSON.parse(fs.readFileSync(path.join(__dirname,r.key+'.json'),'utf8'));
    const raw=Array.isArray(source)?source.find(v=>v.cycle===r.cycle):source;
    assert.deepEqual(r.screen,raw.screen);
    assert.deepEqual(r.bg,raw.bg);
    assert.equal(r.p,raw.p);
    lights('screen',raw.screen,16);
    lights('bg',raw.bg,16);
    lights('shape',[0,1,2,3].map(v=>raw.p>>>(v*4)&15),4);
    assert.equal(elements.bridge.textContent,'0x'+raw.bridge.toString(16).toUpperCase().padStart(6,'0'));
    assert.equal(elements.lamps.innerHTML.includes('碰撞灯亮'),!!raw.hit);
    assert.equal(elements.cpu.hidden,!r.cpu);
    assert.equal(JSON.parse(elements.raw.textContent).diff,raw.diff);
    if(r.mode==='bench')assert(elements.method.textContent.includes('3,360'));
    if(r.mode==='wait')assert(elements.method.textContent.includes('3,600'));
    if(r.cpu){
      assert.equal(r.command,raw.command);
      assert.equal(elements.command.innerHTML.includes('本拍写入'),raw.command!==null);
      if(i===0)assert(elements.commits.innerHTML.includes('无前序样本'));
      assert(elements.tick.textContent.includes(String(raw.tick)));
      assert.equal(elements.check.className==='amber',raw.busy===1&&raw.diff===1);
    }
    assert(!JSON.stringify(elements).includes('undefined'));
    n++;
  }
  assert(elements.next.disabled);
  press('Home');assert(elements.prev.disabled);
  click('screen',{cell:'0'});assert.match(elements.readout.innerHTML,/\(0, 0\)/);
  click('bg',{cell:'0'});assert.doesNotMatch(elements.readout.innerHTML,/\(0, 0\)/);
  if(rows.length>1){
    elements.play.onclick();assert(callback);callback();assert.equal(run('index'),1);
    press('End');assert(elements.next.disabled);assert.equal(callback,null);
    press('ArrowLeft');assert(!elements.next.disabled);
  }
}
assert.equal(run('decode(0)'), '清空背景');
assert.equal(run('decode(0x70b)'),'移动到 (1, 14)');
console.log('PASS',n,'captured frames. Pixel orientation, controls, lamp states, bus, source fields and static privacy checks verified.');
