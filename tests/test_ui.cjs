const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const e=()=>({children:[],append(...n){this.children.push(...n)},replaceChildren(...n){this.children=n}});
const els={};
const el=id=>els[id]??=e();
const state={run:{goal:'卡价',status:'needs_key',budget:250000,spent:200,held:100},agents:[{id:'pm',name:'阿林',tier:'standard',department:'产品'}],tasks:[],inbox:[{id:'i',kind:'external_spend',title:'广告',detail:'建议',status:'pending',amount:300000}],artifacts:[],events:[],ledger:[]};
const calls=[];
const ctx=vm.createContext({document:{getElementById:el,createElement:e},setInterval(){},fetch:async(url,opt)=>{calls.push([url,opt]);return {ok:true,json:async()=>state}}});
for(const f of ['flow.js','app.js'])vm.runInContext(fs.readFileSync('opencompany/web/'+f,'utf8'),ctx);
setImmediate(async()=>{
 assert.equal(el('run-goal').textContent,'卡价 · 需要 API Key');
 assert.equal(el('resume').hidden,false);
 assert.ok(el('totals').textContent.includes('$0.25'));
 const item=el('inbox').children[0];
 assert.match(item.children[1].textContent,/不会发帖、发布或付款/);
 assert.match(item.children[1].textContent,/\$0.30/);
 item.children[2].children[0].onclick();
 assert.deepEqual(JSON.parse(calls.at(-1)[1].body),{id:'i',approve:true});
 // A running live project: each idle member gets a model picker, and edits go to /staff.
 Object.assign(state.run,{status:'running',mode:'live',connections:[
   {id:'c1',name:'OpenAI',ready:true,tiers:{standard:{model:'gpt-5.4-mini'},senior:{model:'gpt-5.4'}}},
   {id:'c2',name:'Anthropic',ready:false,tiers:{standard:{model:'claude-haiku-5-5'},senior:{model:'claude-opus-5-5'}}}]});
 state.agents=[{id:'coo',name:'负责人',tier:'standard',provider:'c1',status:'idle'},
               {id:'pm',name:'阿林',tier:'standard',provider:'c1',status:'idle'},
               {id:'old',name:'已离开',tier:'standard',provider:'c2',status:'removed'}];
 state.tasks=[{id:'plan',title:'计划',agent:'coo',deps:[],status:'done'},{id:'a',title:'起草',agent:'pm',deps:['plan'],status:'queued'}];
 state.inbox=[];
 const settle=()=>new Promise(r=>setTimeout(r,20));
 await settle();
 await ctx.refresh();
 await settle();
 assert.equal(el('staff-title').textContent,'团队 · 2 人');
 assert.match(el('flow').innerHTML,/<svg/);
 const [boss,pm]=el('agents').children;
 assert.equal(boss.children.length,3);
 const pick=pm.children[1].children.at(-1);
 assert.deepEqual(pick.children.map(o=>o.value),['c1|standard','c1|senior','c2|standard','c2|senior']);
 pick.value='c2|senior';
 pick.onchange();
 assert.deepEqual(JSON.parse(calls.at(-1)[1].body),{action:'update',id:'pm',provider:'c2',tier:'senior'});
 await settle();
 ctx.confirm=()=>true;
 pm.children.at(-1).onclick();
 assert.deepEqual(JSON.parse(calls.at(-1)[1].body),{action:'remove',id:'pm'});
 console.log('live UI render, decision, model picker and removal passed');
});
