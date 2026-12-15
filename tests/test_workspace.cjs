// Drive the actual UI against snapshots produced by the offline Python scheduler.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const states = JSON.parse(execFileSync('python3',['-B','-c',`
from opencompany.runtime import Company
from tempfile import TemporaryDirectory
import json
with TemporaryDirectory() as root:
    company = Company(root+'/test.db', background=False)
    states = [company.snapshot()]
    company.sample()
    for choice in [True, True, False, True, None]:
        while company.tick():
            pass
        states.append(company.snapshot())
        if choice is not None:
            company.decide(states[-1]['inbox'][-1]['id'], choice, '改标题' if not choice else '')
    print(json.dumps(states,ensure_ascii=False))
`],{encoding:'utf8'}));
const html=fs.readFileSync('opencompany/web/index.html','utf8');
class Element {
  constructor(tag){this.tag=tag;this.children=[];this.value=''}
  append(...n){this.children.push(...n)}
  replaceChildren(...n){this.children=n}
  setAttribute(k,v){this[k]=v}
  focus(){this.focused=true}
}
const nodes={};
for(const m of html.matchAll(/id="([^"]+)"/g))nodes[m[1]]=new Element();
function el(id){assert.ok(nodes[id],id);return nodes[id]}
let step=0;
const ctx=vm.createContext({
  document:{getElementById:el,createElement:tag=>new Element(tag)},
  setInterval(){},
  fetch:async(url,opt)=>{
    if(opt.body){
      const body=JSON.parse(opt.body);
      if(step===0){
        assert.equal(url,'/api/company/sample');
        assert.deepEqual(body,{});
      }else{
        assert.equal(url,'/api/company/decision');
        assert.equal(body.id,states[step].inbox.at(-1).id);
        assert.equal(body.approve,step!==3);
        if(step===3)assert.equal(body.comment,'改标题');
      }
      step++;
    }
    return {ok:true,json:async()=>states[step]};
  }
});
for(const f of ['flow.js','app.js'])vm.runInContext(fs.readFileSync('opencompany/web/'+f,'utf8'),ctx);
const flush=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
  await flush();
  assert.equal(el('launch').hidden,false);
  el('sample').onclick();
  await flush();
  for(const caption of ['采用新方向','批准增员','退回修改','验收并完成']){
    const card=el('inbox').children[0];
    const button=card.children.find(n=>n.className==='actions').children.find(n=>n.textContent===caption);
    assert.ok(button,caption);
    if(step===3){
      button.onclick();
      assert.equal(step,3);
      card.children.find(n=>n.tag==='textarea').value='改标题';
    }
    button.onclick();
    await flush();
  }
  assert.equal(el('result-panel').hidden,false);
  assert.match(el('result').children[0].children[1].textContent,/备选标题/);
  const report=el('result').children[1].children[2].textContent;
  assert.match(report,/Offline sample/);
  assert.match(report,/Team size — 5/);
  assert.match(report,/sign-off\) — 4/);
  assert.match(report,/Revision requests — 1/);
  assert.doesNotMatch(report,/改标题|小红书|备选标题|OpenCompany 首发/);
  const live=structuredClone(states.at(-1));
  Object.assign(live.run,{mode:'live',spent:12345,held:21750,goal:'private goal'});
  const receipt=ctx.projectSummary(live);
  assert.match(receipt,/\$0\.012345/);
  assert.match(receipt,/\$0\.02175/);
  assert.doesNotMatch(receipt,/private goal|改标题|小红书|备选标题|Offline sample/);
  assert.equal(el('decision-panel').hidden,true);
  assert.equal(el('new').hidden,false);
  console.log('CEO workspace: offline start, choice, hire, revise, accept and document preview passed');
})().catch(e=>{console.error(e);process.exitCode=1});
