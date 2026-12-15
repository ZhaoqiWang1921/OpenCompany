'use strict';
const $ = id => document.getElementById(id);
const labels = {
  running:'运行中', paused:'已暂停', waiting:'等待决策', needs_key:'需要 API Key',
  completed:'已完成', failed:'失败', queued:'待执行', done:'已完成', cancelled:'已取消',
  skipped:'已跳过', stopped:'已结束', pending:'待批', approved:'已批准', rejected:'已拒绝',
  accepted:'已验收', superseded:'已替换', draft:'工作稿', acceptance:'验收',
  direction:'方向', design:'设计', hire:'招聘', budget:'模型预算', publish:'发布',
  external_spend:'外部支出', standard:'常规', senior:'资深', idle:'待命', working:'工作中',
  review:'审核中', approval:'等你决定', reserved:'已预留', uncertain:'费用待确认', settled:'已结算',
  product:'产品', engineering:'工程', qa:'测试', data:'数据', legal:'法务', finance:'财务',
  marketing:'市场', hr:'人事', ops:'运营'
};
const label = x => labels[x] || x || '—';
const usd = x => Number.isFinite(x) ? '$'+(x/1e6).toFixed(6).replace(/(\.[0-9]{2}.*?)0+$/,'$1') : '—';
const closed = run => ['completed','failed','stopped'].includes(run.status);
let busy=false, version=0, snapshot='', archive='', creating=false, platforms={};
const notes = new Map();

function elem(tag, text='', cls='') {
  const n=document.createElement(tag);
  n.textContent=text;
  n.className=cls;
  return n;
}
function button(caption, click, cls='') {
  const b=elem('button',caption,cls);
  b.type='button';
  b.onclick=click;
  return b;
}
function row(title, body) {
  const n=elem('div','','lineitem');
  n.append(elem('strong',title),elem('p',body));
  return n;
}
function list(id,items,project,empty) {
  $(id).replaceChildren(...(items.length ? items.map(project) : [elem('p',empty,'muted')]));
}
function downloadMarkdown(text, name) {
  const href=URL.createObjectURL(new Blob([text],{type:'text/markdown;charset=utf-8'}));
  const link=elem('a');
  link.href=href;
  link.download=name;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(href),2000);
}
function documentView(a, expanded=false) {
  const d=elem(expanded?'div':'details','','lineitem');
  d.append(elem(expanded?'strong':'summary',a.title+' · v'+(a.version||1)+' · '+label(a.review_status)),
    elem('pre',a.text),button('下载文稿',()=>downloadMarkdown(a.text,'OpenCompany-'+a.task+'-v'+(a.version||1)+'.md')));
  return d;
}
// Only counts and amounts. Never interpolate project text, prompts, names or IDs.
function projectSummary(s) {
  const sample=s.run.mode==='sample';
  const decisions=s.inbox.filter(i=>!i.by&&['approved','rejected'].includes(i.status));
  const counts=[
    ['Team size',s.agents.filter(a=>a.status!=='removed'&&!a.office).length],
    ['Completed tasks',s.tasks.filter(t=>t.status==='done').length],
    ['CEO decisions (including sign-off)',decisions.length],
    ['Revision requests',s.events.filter(e=>e.kind==='rework').length],
    ['Estimated model spend',usd(s.run.spent)],
    ['Unconfirmed charges reserved',usd(s.run.held)]
  ];
  return ['# OpenCompany', sample?'Offline sample · Prewritten copy · No model calls':'Local text project · Accepted by the CEO',
          ...counts.map(([k,v])=>'- '+k+' — '+v),
          'No external publishing or payments were executed.'].join('\n');
}
function summaryView(s) {
  const d=elem('details','','lineitem');
  const text=projectSummary(s);
  d.append(elem('summary','项目摘要 · 英文'),elem('p','仅含统计和费用，不含正文。'),
           elem('pre',text),button('下载摘要',()=>downloadMarkdown(text,'OpenCompany-summary.md')));
  return d;
}
function decision(i,s) {
  const sample=s.run.mode==='sample';
  const final=i.kind==='acceptance';
  const source=s.artifacts.find(a=>a.task===i.source);
  const detail=[
    i.detail, i.instruction && '拟执行 · '+i.instruction,
    i.candidate && i.candidate.name+' · '+label(i.candidate.tier)+(sample?' · 示例不计费':' · 首项工作最多预留 '+usd(i.reserve)),
    Number.isFinite(i.amount) && '金额 '+usd(i.amount),
    i.legal && '法务 · '+i.legal,
    ['publish','external_spend'].includes(i.kind) && '仅记录决定，不会发帖、发布或付款。'
  ].filter(Boolean).join('\n');
  const requester=s.agents.find(a=>a.id===s.tasks.find(t=>t.id===i.source)?.agent);
  const from=requester?requester.name:i.kind==='legal'?'法务':i.plan?'财务':'';
  const n=row((from?from+' · ':'')+(from===label(i.kind)?'':label(i.kind)+' / ')+i.title,detail);
  const actions=elem('div','','actions');
  if(source) n.append(documentView(source,final));
  const comment=elem('textarea');
  comment.maxLength=800;
  comment.rows=2;
  comment.placeholder=final?'如需修改，请说明具体要求':'补充意见（可选）';
  comment.value=notes.get(i.id)||'';
  comment.oninput=()=>notes.set(i.id,comment.value);
  const captions={
    direction:['采用新方向','沿用原案'], design:['采用新方案','保留原设计'],
    hire:['批准增员','原团队继续'], budget:['批准增加 '+usd(i.amount),'不增加'],
    legal:i.blocking_task?['继续','停止项目']:['接受风险并继续','退回修改'],
    acceptance:['验收并完成','退回修改']
  }[i.kind] || ['批准','拒绝'];
  captions.forEach((caption,index)=>actions.append(button(caption,()=>{
    const body={id:i.id,approve:!index};
    const note=(comment.value||'').trim();
    if(note) body.comment=note;
    if(final && index && !note) {
      $('feedback').textContent='请先填写修改意见。';
      comment.focus();
      return;
    }
    action('/decision',body);
  },index?'':'primary')));
  if(!sample && ['direction','design'].includes(i.kind)){
    comment.placeholder='有其他想法？写下要求后点「按我的方案」';
    actions.append(button('按我的方案',()=>{
      const note=comment.value.trim();
      if(!note){comment.focus();return;}
      action('/decision',{id:i.id,approve:true,custom:true,comment:note});
    }));
  }
  if(source)n.append(comment,actions);
  else n.append(actions,comment);
  return n;
}
// One API account: platform, key, and for platforms without a price list, the model and its price.
function apiFields() {
  const node=elem('div','','api'), platform=elem('select'), key=elem('input'), url=elem('input'),
        model=elem('input'), input=elem('input'), output=elem('input'), prices=elem('p','','hint'),
        link=elem('a','官方价格');
  key.type='password';
  key.autocomplete='off';
  key.placeholder='API Key';
  url.placeholder='接口地址 https://…/v1';
  model.placeholder='模型 ID';
  input.placeholder='输入 $ / 百万 tokens';
  output.placeholder='输出 $ / 百万 tokens';
  link.target='_blank';
  link.rel='noreferrer';
  node.append(platform,key,url,model,input,output,prices);
  const current=()=>platforms[platform.value]||{models:[]};
  function show() {
    const p=current();
    key.hidden=!!p.free;
    url.hidden=!p.needs_url;
    model.hidden=!p.needs_model;
    input.hidden=output.hidden=!p.needs_model||!!p.free;
    link.href=p.pricing||'';
    prices.hidden=!p.pricing;
    prices.replaceChildren(p.models.map(m=>m.model+' $'+m.input+' / $'+m.output).join(' · ')+
      (p.models.length?' · 每百万 tokens　':''),link);
  }
  platform.onchange=show;
  return {
    node,
    fill() {
      const chosen=platform.value||'openai';
      platform.replaceChildren(...Object.entries(platforms).map(([id,p])=>{
        const o=elem('option',p.name);
        o.value=id;
        return o;
      }));
      platform.value=chosen;
      show();
    },
    read() {
      const p=current(), body={platform:platform.value||'openai',key:key.value.trim()};
      if(p.needs_url)body.base_url=url.value.trim();
      if(p.needs_model)body.model=model.value.trim();
      if(p.needs_model&&!p.free)Object.assign(body,{input_price:input.value.trim(),output_price:output.value.trim()});
      return body;
    },
    name:()=>current().name||'所选平台',
    clear() {key.value='';}
  };
}
const launchApi=apiFields(), linkApi=apiFields();
$('api').append(launchApi.node);
$('link-api').append(linkApi.node);
// A member's model is one of the project's API accounts at one of two levels.
function modelOptions(s,chosen) {
  return (s.run.connections||[]).flatMap(c=>['standard','senior'].map(tier=>{
    const o=elem('option',c.name+' · '+c.tiers[tier].model+(c.tiers.standard.model===c.tiers.senior.model?' · '+label(tier):''));
    o.value=c.id+'|'+tier;
    o.selected=o.value===chosen;
    return o;
  }));
}
// Server state decides everything. This only projects what each agent is doing.
function liveOffice(s) {
  const active=new Map(s.tasks.filter(t=>t.status==='running').map(t=>[t.agent,t]));
  const waiting=new Set(s.inbox.filter(i=>i.status==='pending')
    .map(i=>s.tasks.find(t=>t.id===i.source)?.agent).filter(Boolean));
  const failed=new Set(s.tasks.filter(t=>t.status==='failed').map(t=>t.agent));
  return s.agents.filter(a=>a.status!=='removed').map(a=>{
    const t=active.get(a.id);
    return {...a, activity:t?(t.review?'review':'working'):failed.has(a.id)?'failed':waiting.has(a.id)?'approval':'idle', assignment:t?.title};
  });
}
function render(s) {
  const r=s.run, key=JSON.stringify([s,archive,creating]);
  if(key===snapshot)return;
  snapshot=key;
  if(r && !closed(r)) creating=false;
  $('history-toggle').textContent=archive?'返回工作台':'项目记录';
  $('launch').hidden=!!r&&!creating;
  $('run').hidden=!r||creating;
  if(!r||creating)return;
  const sample=r.mode==='sample', active=!archive&&!closed(r)&&!r.stopping;
  const retry=!archive && r.status==='failed' && !r.halted &&
    s.tasks.some(t=>t.retryable) && s.tasks.every(t=>t.status!=='failed'||t.retryable);
  $('mode').textContent=(archive?'只读 · ':'')+(sample?'离线示例 · 意见仅作记录':r.staffing==='lean'?'精简团队':'自动组队');
  $('run-goal').textContent=r.goal+' · '+(r.stopping?'等待结算':label(r.status));
  $('totals').textContent=sample?'':'预算 '+usd(r.budget)+'　估算已用 '+usd(r.spent)+'　预留 '+usd(r.held)+'　可用 '+usd(r.budget-r.spent-r.held);
  const used=r.budget?(r.spent+r.held)/r.budget:0;
  $('meter').hidden=sample;
  $('meter').value=Math.min(used,1);
  $('meter').className=used>=.8?'warn':'';
  $('pause').hidden=!active||r.status!=='running';
  $('resume').hidden=!active||!['paused','needs_key'].includes(r.status);
  const inUse=new Set(s.agents.filter(a=>a.status!=='removed').map(a=>a.provider));
  const missing=sample?[]:r.connections?r.connections.filter(c=>inUse.has(c.id)&&!c.ready):[{id:'',name:'API'}];
  const asking=!archive&&(retry||!$('resume').hidden)?missing:[];
  // Rebuild only when the set of missing keys changes, so a half-typed key survives polling.
  if($('resume-keys').token!==JSON.stringify(asking)){
    $('resume-keys').token=JSON.stringify(asking);
    $('resume-keys').replaceChildren(...asking.map(c=>{
      const field=elem('label',c.name+' Key'), box=elem('input');
      box.type='password';
      box.autocomplete='off';
      box.connection=c.id;
      field.append(box);
      return field;
    }));
  }
  $('retry').hidden=!retry;
  $('stop').hidden=!active;
  $('new').hidden=!!archive||!closed(r);
  const staff=new Map(s.agents.map(a=>[a.id,a.name]));
  const title=id=>s.tasks.find(x=>x.id===id)?.title||id;
  const pending=s.inbox.filter(i=>i.status==='pending'&&active);
  const result=s.artifacts.find(a=>a.task===r.accepted);
  $('result-panel').hidden=!result;
  $('result').replaceChildren(...(result?[documentView(result,true),summaryView(s)]:[]));
  $('decision-panel').hidden=!!result;
  $('inbox-title').textContent=pending.length?'等你决定 · '+pending.length:label(r.status);
  const current=s.tasks.find(t=>t.status==='running');
  const status=current?staff.get(current.agent)+'正在处理「'+current.title+'」':
    r.status==='failed'?s.events.filter(e=>['failed','review_failed','refused','budget_conflict','interrupted'].includes(e.kind)&&e.task).at(-1)?.detail||'请查看任务记录':
    active?(r.status==='running'?'团队正在准备下一项工作。':'恢复后继续派发任务。'):'请在下方查看工作底稿与记录。';
  // Keep focus and partially written CEO feedback while unrelated jobs finish.
  const token=JSON.stringify([r.id,pending]);
  if(!pending.length||$('inbox').token!==token){
    list('inbox',pending,i=>decision(i,s),status);
    $('inbox').token=token;
  }
  const office=liveOffice(s), editable=active&&!sample;
  $('flow').hidden=s.tasks.length<2;
  const drawing=Flow.svg(s,label);
  if($('flow').drawing!==drawing){
    $('flow').drawing=$('flow').innerHTML=drawing;
    $('flow').scrollLeft=Flow.focus(s)-$('flow').clientWidth/2;
  }
  $('team-tools').hidden=!editable;
  $('staff-title').textContent='团队 · '+office.filter(a=>!a.office).length+' 人';
  const roster=JSON.stringify([office,r.connections,editable,s.ledger.length]);
  if($('agents').token===roster)return rest();
  $('agents').token=roster;
  $('hire-model').replaceChildren(...modelOptions(s));
  list('agents',office,a=>{
    const person=elem('div','','person');
    const details=elem('div',a.name);
    const spent=s.ledger.filter(l=>l.status==='settled'&&s.tasks.find(t=>t.id===l.task)?.agent===a.id)
      .reduce((total,l)=>total+l.cost,0);
    person.append(elem('b',a.name.slice(0,1)),details,elem('small',a.assignment||label(a.activity),a.activity==='idle'?'':a.activity==='failed'?'alert':'active'));
    const choosing=editable&&a.activity!=='working'&&a.activity!=='review';
    if(!sample)details.append(elem('small',(choosing?'':(a.model||label(a.tier))+' · ')+usd(spent)));
    if(choosing){
      const pick=elem('select');
      pick.append(...modelOptions(s,a.provider+'|'+a.tier));
      pick.setAttribute?.('aria-label',a.name+' 的模型');
      pick.onchange=()=>{
        const [provider,tier]=pick.value.split('|');
        action('/staff',{action:'update',id:a.id,provider,tier});
      };
      details.append(pick);
      if(a.id!=='coo'&&!a.office)person.append(button('移除',()=>{
        if(confirm('移除 '+a.name+'？未完成的任务会改派给其他成员。'))action('/staff',{action:'remove',id:a.id});
      },'quiet'));
    }
    return person;
  },'正在组队');
  rest();
  function rest() {
  const drafts=s.artifacts.filter(a=>a!==result), decided=s.inbox.filter(i=>i.status!=='pending'||!active);
  $('tasks-title').textContent='任务 · '+s.tasks.filter(t=>t.status==='done').length+'/'+s.tasks.length;
  $('artifacts-title').textContent='底稿 · '+drafts.length;
  $('decisions-title').textContent='决策 · '+decided.length;
  $('ledger-title').textContent='费用'+(sample?'':' · '+usd(r.spent));
  list('tasks',s.tasks,t=>row(t.title+' · '+label(t.status),staff.get(t.agent)||t.agent),'暂无任务');
  list('artifacts',drafts.reverse(),a=>documentView(a),'尚无文稿');
  list('decisions',decided.reverse(),
    i=>row(i.title+' · '+(i.superseded?'该版本已替换':i.custom?'采用 CEO 方案':i.by?label(i.by)+'决定':label(i.status)),[i.detail,i.proposed||i.instruction,Number.isFinite(i.amount)&&usd(i.amount),i.comment&&'CEO · '+i.comment].filter(Boolean).join('\n')),'尚无决定');
  list('memory',s.memory||[],m=>row(title(m.task),m.text),'暂无笔记');
  list('events',s.events.slice().reverse(),e=>row(e.at?.slice(11,19)+' UTC',e.detail),'暂无记录');
  list('ledger',s.ledger.slice().reverse(),l=>row(title(l.task)+' · '+label(l.status),
    (l.model?l.model+' · ':'')+'输入 '+(l.input??'—')+' / 输出 '+(l.output??'—')+' tokens · '+usd(l.cost)),'暂无费用');
  }
}
async function request(path,body) {
  const url=/^\/(history|platforms)/.test(path)?'/api'+path:'/api/company'+path;
  const res=await fetch(url,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const data=await res.json();
  if(!res.ok)throw Error(data.error||'请求失败');
  return data;
}
async function refresh(){
  const v=++version;
  try{
    const s=await request(archive?'/history/'+archive:'');
    if(v===version)render(s);
  }catch(e){if(v===version)$('feedback').textContent='读取项目失败：'+e.message;}
}
async function action(path,body,done){
  if(busy||archive)return;
  busy=true; ++version;
  $('feedback').textContent='正在提交…';
  try {
    await request(path,body);
    if(['/start','/sample'].includes(path)){creating=false;notes.clear();}
    if(body.id)notes.delete(body.id);
    done?.();
    $('feedback').textContent='';
  }catch(e){$('feedback').textContent=e.message;}
  finally{busy=false;await refresh();}
}
$('start').onsubmit=e=>{
  e.preventDefault();
  if(busy)return;
  const fields={goal:$('goal').value.trim(),budget:$('budget').value.trim(),staffing:$('staffing').value,office:true,...launchApi.read()};
  if(!confirm('将调用 '+launchApi.name()+'，预算上限 $'+fields.budget+'。确定启动？'))return;
  launchApi.clear();
  action('/start',fields);
};
$('hire').onsubmit=e=>{
  e.preventDefault();
  const [provider,tier]=$('hire-model').value.split('|');
  action('/staff',{action:'add',name:$('hire-name').value.trim(),department:$('hire-department').value,
    provider,tier,instruction:$('hire-task').value.trim()},()=>{$('hire-name').value=$('hire-task').value='';});
};
$('link').onsubmit=e=>{
  e.preventDefault();
  action('/connect',linkApi.read(),linkApi.clear);
};
$('sample').onclick=()=>{launchApi.clear();action('/sample',{});};
$('pause').onclick=()=>action('/control',{action:'pause'});
$('stop').onclick=()=>{
  if(confirm('结束后将停止派发，保留已有成果。在途调用仍会结算。'))action('/control',{action:'stop'});
};
for(const name of ['retry','resume'])$(name).onclick=()=>{
  if(name==='retry'&&!confirm('重试可能产生新费用。原来未确认的费用仍会保留。'))return;
  const body={action:name}, keys={};
  for(const field of $('resume-keys').children){
    const box=field.children[0], value=box.value.trim();
    box.value='';
    if(value&&box.connection)keys[box.connection]=value;
    else if(value)body.key=value;
  }
  if(Object.keys(keys).length)body.keys=keys;
  action('/control',body);
};
function navigate(id='',start=false){
  if(busy)return;
  archive=id;creating=start;
  $('history').hidden=true;
  $('history-toggle').setAttribute('aria-expanded','false');
  $('feedback').textContent='';
  launchApi.clear();
  snapshot='';
  refresh();
}
$('new').onclick=()=>{$('goal').value='';navigate('',true);};
$('back').onclick=()=>navigate();
$('history-toggle').onclick=async()=>{
  if(archive){navigate();return;}
  const panel=$('history');
  panel.hidden=!panel.hidden;
  $('history-toggle').setAttribute('aria-expanded',String(!panel.hidden));
  if(!panel.hidden){
    try{
      const runs=await request('/history');
      list('runs',runs,r=>button(r.opened.slice(0,10)+' · '+label(r.status)+' · '+r.goal.slice(0,65),()=>navigate(r.id)),'尚未创建项目');
    }catch(e){$('feedback').textContent=e.message;}
  }
};
$('hire-department').replaceChildren(...['product','engineering','design','qa','data','legal','finance','marketing','hr','ops'].map(d=>{
  const o=elem('option',label(d));
  o.value=d;
  return o;
}));
request('/platforms').then(all=>{
  platforms=Object.fromEntries(Object.entries(all).filter(([,p])=>p&&typeof p.name==='string'&&Array.isArray(p.models)));
  launchApi.fill();
  linkApi.fill();
}).catch(e=>{$('feedback').textContent='读取平台列表失败：'+e.message;});
refresh();
setInterval(()=>{if(!busy&&!archive)refresh();},1800);
