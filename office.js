/* Map renderer uses room configuration and the shared company-flow engine. */
'use strict';
const f=CompanyFlow, catalog=OfficeRooms, $=id=>document.getElementById(id);
const staffQuery=new URLSearchParams(location.search).get('staff');
let state=staffQuery==='99'||staffQuery==='100'?f.start(+staffQuery):null;
let selected=state?'ceo':'hr';
const tiles=new Map();
const colors=['#ad7051','#efbb87','#d9a872','#e5b28e','#8d5c48'];
function elem(tag,txt='',cls=''){const n=document.createElement(tag);n.textContent=txt;if(cls)n.className=cls;return n;}
function control(txt,action){const n=elem('button',txt,'ctl');n.onclick=action;return n;}
function link(txt,url){const n=elem('a',txt,'ctl');n.href=url;return n;}
function icon(i,color){
  const n=elem('span','','sprite');
  n.setAttribute('aria-hidden','true');
  n.innerHTML='<svg viewBox="0 0 14 15" shape-rendering="crispEdges"><path fill="#333d42" d="M3 12h3v3H3zm5 0h3v3H8z"/><path fill="'+color+'" d="M2 14v-4h2V9h6v1h2v4H9v-2H5v2z"/><path fill="'+colors[i%5]+'" d="M3 3h8v5h-1v2H4V8H3Z"/><path fill="'+['#333234','#6a4939','#363b49','#7f523d'][i%4]+'" d="M2 6V3h1V2h2V1h4v1h2v1h1v3h-2V4H5v2Z"/><path fill="#2d3031" d="M5 6h1v1H5zm3 0h1v1H8z"/></svg>';
  return n;
}
function select(id,scroll=false) {
 selected=id;render();
 if(scroll && typeof matchMedia==='function' && matchMedia('(max-width: 920px)').matches){
   $('inspector').scrollIntoView({block:'nearest'});
 }
}
function change(a){state=f.apply(state,a);render();}
for(const [i,r] of catalog.rooms.entries()){
 const tile=elem('button','','room'),top=elem('span'),people=elem('span','','people'),status=elem('span','','room-state');
 tile.type='button';tile.style.setProperty('--accent',r.color);
 top.append(elem('strong',r.label),elem('span',r.en,'en'),elem('i','','decor '+r.props));
 tile.append(top,people,status);tile.onclick=()=>select(r.id,true);
 tiles.set(r.id,{tile,people,status,index:i,lastCount:null});
 $(r.band===0?'north':'south').append(tile);
}
$('board').onclick=()=>select('ceo',true);
function save(){
 const a=elem('a');const u=URL.createObjectURL(new Blob([f.markdown(state)],{type:'text/markdown'}));
 a.href=u;a.download='pokemongpt-release.md';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);
}
function render(){
 let total=0;
 for(const r of catalog.rooms){
   const v=catalog.view(f,state,r),t=tiles.get(r.id);total+=v.count;
   t.tile.setAttribute('aria-pressed',String(selected===r.id));
   t.tile.setAttribute('aria-label',r.label+'，'+v.count+' 人，'+v.status);
   if(t.lastCount!==v.count){
     t.people.replaceChildren(...Array.from({length:10},(_,i)=>i<v.count?icon(i+t.index*10,r.color):elem('span','+','vacancy')));
     t.lastCount=v.count;
   }
   t.status.className='room-state '+v.tone;t.status.textContent=v.status;
 }
 $('headcount').textContent=total+'/100 员工';
 $('board').setAttribute('aria-pressed',String(selected==='ceo'));
 const p=$('inspector'), controls=elem('div','','controls');
 const room=catalog.rooms.find(r=>r.id===selected);
 const roomView=room&&catalog.view(f,state,room);
 p.replaceChildren(elem('span',room?room.en:'CEO DESK','tag'),
  elem('h2',room?room.label+'办公室':'老板，请拍板'),
  elem('p',room?(roomView.count+' 人 · 负责人：'+(room.id==='product'&&state?.hired?'林栀':room.lead)+' · '+roomView.status):'每个阶段只处理需要你的决定。','muted'));
 if(room){
   p.append(elem('p',room.role));
   if(roomView.act){
     const fix=roomView.act.startsWith('fix:');
     controls.append(control(fix?'提交修订稿':'查看审核结论',()=>change(roomView.act)));
   }
   if(!state&&['hr','finance','product'].includes(room.id))controls.append(link('查看增员申请 →','./hire.html'));
   if(state?.phase==='scope' && ['product','finance','ops'].includes(room.id))controls.append(control('去 CEO 桌看两案',()=>select('ceo')));
   if(state&&room.review&&f.result(state,room.review)==='revise'){
     const nextRoom=room.id==='qa'?'eng':'ops';
     p.append(elem('p',f.specs[room.review].fail,'muted'));
     controls.append(control('前往'+catalog.rooms.find(x=>x.id===nextRoom).label+'办公室',()=>select(nextRoom)));
   }
 }else if(!state){
   p.append(elem('p','产品部还有一个空位。先看招聘申请，或用现有团队直接开工。'));
   controls.append(link('查看增员申请 →','./hire.html'),control('先用原团队开工',()=>{state=f.start(99);render();}));
 }else if(state.phase==='scope'){
   p.append(elem('p','运营临时提议加版本对比。基础版占满本周 4 点；要加功能，就多 3 点并改交期。'));
   for(const [key,value] of Object.entries(f.options))controls.append(control(value.label,()=>change('scope:'+key)));
 }else if(state.phase==='paused'){
   p.append(elem('p','你暂缓了发布。签字和记录仍在。'));controls.append(control('恢复审核',()=>change('resume')));
 }else if(state.phase==='shipped'){
   p.append(elem('p','你已批准模拟发布。没有真正上线、发帖或付费。'));controls.append(control('下载发布档案 ↓',save));
 }else if(f.ready(state)){
   p.append(elem('p','四项签字到齐，现在可以放行。'));controls.append(control('批准模拟发布',()=>change('approve')),control('暂缓',()=>change('pause')));
 }else{
   p.append(elem('p','先去地图上标蓝的办公室审核，或去标黄的办公室修订。签字没齐，不能放行。'));
 }
 p.append(controls);
 if(state){
   const trail=elem('div','','trail'),ul=elem('ul');
   const rows=state.timeline.slice(-3).reverse();
   ul.append(...rows.map(e=>elem('li',e.who+'：'+e.text)));
   trail.append(elem('b','最近交接'),ul);p.append(trail);
 }else if(selected!=='ceo'){
   p.append(control('去 CEO 决策台',()=>select('ceo')));
 }
}
render();
