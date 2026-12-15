/* Room definitions contain display data and bindings, not workflow logic. */
(function(root, factory) {
  const api=factory();
  if(typeof module==='object' && module.exports)module.exports=api;
  else root.OfficeRooms=api;
})(globalThis, function(){
  const rooms=[
    {id:'product',label:'产品',en:'PRODUCT',color:'#d59b46',lead:'周澄',role:'决定先做什么，写验收标准。',props:'board',band:0},
    {id:'eng',label:'工程',en:'ENGINEERING',color:'#72a3cd',lead:'安澄',role:'把价格历史做成可用的图表。',props:'terminal',fix:'qa',band:0},
    {id:'design',label:'设计',en:'DESIGN',color:'#a68bc9',lead:'星澄',role:'确保手机上也看得清日期和缺失状态。',props:'board',review:'design',band:0},
    {id:'data',label:'数据',en:'DATA',color:'#6aafab',lead:'陆澄',role:'核对卡片版本、币种和快照日期。',props:'terminal',review:'data',band:0},
    {id:'qa',label:'测试',en:'QA LAB',color:'#b59c69',lead:'林澄',role:'独立复测；没有期初价就不能显示涨幅 0%。',props:'lab',review:'qa',band:0},
    {id:'hr',label:'人事',en:'PEOPLE',color:'#c48288',lead:'白澄',role:'发现产品部积压，向 CEO 提出增员。',props:'plant',band:1},
    {id:'finance',label:'财务',en:'FINANCE',color:'#76a264',lead:'陈澄',role:'算招聘成本，说明增加范围需要多少工作量。',props:'terminal',band:1},
    {id:'ops',label:'运营',en:'OPERATIONS',color:'#a4a96e',lead:'黎澄',role:'准备发布文案，把用户建议转给产品。',props:'board',fix:'legal',band:1},
    {id:'legal',label:'法务',en:'LEGAL',color:'#ac8e79',lead:'朱澄',role:'复核对外措辞，不让「市场价快照」变成「实时价格」。',props:'lab',review:'legal',band:1},
    {id:'admin',label:'行政',en:'ADMIN',color:'#85a8b5',lead:'许澄',role:'保管交接记录，等所有必需签字后通知 CEO。',props:'plant',band:1},
  ];
  function view(f, state, room) {
    const actions = state ? f.actions(state) : [];
    let status='待命',tone='idle',act=null;
    if(!state){
      if(room.id==='hr'){status='有增员申请';tone='warn';}
      if(room.id==='product'){status='岗位空缺';tone='warn';}
    }else if(room.fix && actions.includes('fix:'+room.fix)){
      status='需要修订';tone='warn';act='fix:'+room.fix;
    }else if(room.review){
      const r=f.result(state,room.review);
      if(r==='pass'){status='已签字';tone='pass';}
      if(r==='revise'){status='已退回';tone='warn';}
      if(actions.includes('review:'+room.review)){status='待审核';tone='work';act='review:'+room.review;}
    }else if(room.id==='product'){
      status=state.phase==='scope'?'等待范围决定':'已交付需求';tone='work';
    }else if(room.id==='admin' && f.ready(state)){
      status='签字齐全';tone='pass';
    }
    return {status,tone,act,count:room.id==='product' && !state?.hired ? 9 : 10};
  }
  return {rooms,view};
});
