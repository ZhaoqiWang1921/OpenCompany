const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const e=()=>({children:[],append(...n){this.children.push(...n)},replaceChildren(...n){this.children=n}});
const els={};
const el=id=>els[id]??=e();
const state={run:{goal:'卡价',status:'needs_key',budget:250000,spent:200,held:100},agents:[{id:'pm',name:'阿林',tier:'standard',department:'产品'}],tasks:[],inbox:[{id:'i',kind:'external_spend',title:'广告',detail:'建议',status:'pending',amount:300000}],artifacts:[],events:[],ledger:[]};
const calls=[];
const ctx=vm.createContext({document:{getElementById:el,createElement:e},setInterval(){},fetch:async(url,opt)=>{calls.push([url,opt]);return {ok:true,json:async()=>state}}});
vm.runInContext(fs.readFileSync('opencompany/web/app.js','utf8'),ctx);
setImmediate(async()=>{
 assert.equal(el('run-goal').textContent,'卡价 · 需要 API Key');
 assert.equal(el('resume').hidden,false);
 assert.ok(el('totals').textContent.includes('$0.25'));
 const item=el('inbox').children[0];
 assert.match(item.children[1].textContent,/不会发帖、发布或付款/);
 assert.match(item.children[1].textContent,/\$0.30/);
 item.children[2].children[0].onclick();
 assert.deepEqual(JSON.parse(calls.at(-1)[1].body),{id:'i',approve:true});
 console.log('live UI render and decision passed');
});
