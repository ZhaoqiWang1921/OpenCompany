/* Shared state machine. Runs offline in the browser and in Node tests. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CompanyFlow = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  const specs = {
    qa: {who:'QA｜测试', owner:'工程', file:'图表行为', fail:'没有期初价，界面却显示「涨幅 0%」。退回工程。', pass:'无期初价时显示「暂无变化率」；有效数据仍可显示涨跌。'},
    legal: {who:'法务', owner:'运营', file:'发布文案', fail:'文案写了「实时价格」，但团队只能证明有带日期的快照。退回运营。', pass:'文案改为「显示有日期的市场价快照」，未承诺实时更新。'},
    design: {who:'设计', owner:'设计', file:'展示规范', pass:'桌面和手机都保留价格日期及「暂无数据」状态。'},
    data: {who:'数据', owner:'数据', file:'样本说明', pass:'核对卡号、版本和币种；演练用固定样本，不查询线上。'}
  };
  const options = {
    core:{label:'保住周五：只上一年价格历史', effort:4, plan:4, date:'周五', deferred:'同图对比多个印刷版本', rationale:'在原定工作量内先交付基础功能；版本对比另开待办。'},
    extend:{label:'延期两天：加入版本对比', effort:7, plan:7, date:'下周二', deferred:null, rationale:'明确增加 3 个演示工作量点，并把交付移到下周二；增加独立验收。'}
  };
  function event(s, who, text) {
    s.timeline.push({seq:s.timeline.length + 1, who, text});
  }
  function start(staff) {
    const hired = staff === 100;
    const owner = hired ? '林栀 · 新产品经理' : '周澄 · 现有产品经理';
    const s = {
      phase:'scope', hired, owner, copy:'实时价格', baseline:'0%', policy:null,
      artifacts:{qa:1,legal:1,design:1,data:1}, signatures:{}, timeline:[],
      handoffs:{qa:0,legal:0}, decision:null, scope:'仅查价和走势；不预测，不自动发布'
    };
    event(s,'HR',hired?'100 号员工林栀已接手验收清单。':'增员未获批。现有 PM 重新排队，把非关键需求挪到下周。');
    event(s,owner,'发出验收清单：选对卡片版本；注明价格日期；无期初价就不计算涨幅。');
    event(s,'运营','有用户想在一张图上比较不同印刷版本。本周要一起上吗？');
    event(s,'工程 + 财务','基础版 4 个工作量点，刚好用完本周额度；对比功能再加 3 点。需要调整范围或日期。');
    event(s,owner,'汇总两案，请 CEO 决定。本次的工作量点是演示估算，与 API 费用无关。');
    return s;
  }
  const result = (s, k) => s.signatures[k]?.rev === s.artifacts[k] ? s.signatures[k].status : 'pending';
  function ready(s) {return Boolean(s.decision) && Object.keys(specs).every(k=>result(s,k)==='pass');}
  function actions(s) {
    if (s.phase==='shipped') return [];
    if (s.phase==='paused') return ['resume'];
    if (s.phase==='scope') return Object.keys(options).map(k=>'scope:'+k);
    const list = [];
    for (const k of Object.keys(specs)) {
      if (result(s,k)==='pending') list.push('review:'+k);
      if (result(s,k)==='revise') list.push('fix:'+k);
    }
    if (ready(s)) list.push('approve','pause');
    return list;
  }
  function apply(before, action) {
    if (!actions(before).includes(action)) throw new Error('Action not allowed in this state');
    const s = JSON.parse(JSON.stringify(before));
    const [type,k] = action.split(':');
    const spec = specs[k];
    if (type==='scope') {
      const chosen = options[k];
      s.phase='review';
      s.decision={id:'SCOPE-01', option:k, driver:s.owner, approver:'CEO', contributors:['工程','财务'], informed:['设计','数据','QA','法务','运营','行政'], ...chosen};
      s.scope += k==='extend'?'；同图对比分开的印刷版本':'；版本对比进下期';
      event(s,'CEO',chosen.label+'。'+chosen.rationale);
      event(s,'行政','通知相关部门：新范围、验收要求和交付日已记录。');
      event(s,'设计 + 数据','提交展示规范和固定样本：有期初价、无期初价。'+(k==='extend'?'另附两个版本及各自的快照日期。':''));
      event(s,'工程 + 运营','提交图表和发布文案初稿，请 QA 与法务分别审核。');
    } else if (type==='review') {
      const fails = k==='qa' ? s.baseline==='0%' : k==='legal' ? s.copy==='实时价格' : false;
      s.signatures[k] = {rev:s.artifacts[k],status:fails?'revise':'pass'};
      const extra = !fails && k==='qa' && s.decision.option==='extend'
        ? ' 模拟复测：印刷版本分线，缺失期初价不影响另一版本。' : '';
      s.signatures[k].decisionId = s.decision.id;
      event(s,spec.who,(fails?spec.fail:spec.pass)+extra+'（'+spec.file+' v'+s.artifacts[k]+'）');
      if (ready(s)) event(s,'行政','四项签字齐全：现在请 CEO 决定是否放行模拟发布。');
    } else if (type==='fix') {
      s.artifacts[k]++;
      s.handoffs[k]++;
      if(k==='qa')s.baseline='暂无变化率';
      if(k==='legal')s.copy='带日期的市场价快照';
      event(s,spec.owner,'提交'+spec.file+' v'+s.artifacts[k]+'。只重新审核修改过的材料。');
    } else if (type==='approve') {
      s.phase='shipped';s.policy='CEO 批准模拟发布';
      event(s,'CEO','批准本次模拟发布。没有部署、发帖或付费操作。');
    } else if (type==='pause') {
      s.phase='paused';s.policy='CEO 暂缓';
      event(s,'CEO','暂缓发布，保留本轮签字与交接记录。');
    } else if (type==='resume') {
      s.phase='review';s.policy=null;
      event(s,'行政','恢复发布待办。材料没有变更，既有签字仍有效。');
    }
    return s;
  }
  function markdown(s) {
    const phases = {scope:'待定发布范围',shipped:'CEO 已批准模拟发布',paused:'CEO 暂缓',review:'审核中，尚未发布'};
    return [
      '# PokémonGPT｜价格历史发布档案', '', phases[s.phase], '',
      '产品负责人：'+s.owner, '范围：'+s.scope, '文案：'+s.copy, '无期初价时：'+s.baseline, '',
      '## 范围决定',
      ...(s.decision ? [s.decision.id+'：'+s.decision.label,
        '牵头：'+s.decision.driver+'；拍板：'+s.decision.approver+'；征询：'+s.decision.contributors.join('、')+'；通知：'+s.decision.informed.join('、'),
        '工作量：'+s.decision.effort+' 点（原上限 4；本案上限 '+s.decision.plan+'）；目标日期：'+s.decision.date+'；'+s.decision.rationale,
        ...(s.decision.deferred?['延后事项：'+s.decision.deferred]:[])] : ['尚未决定；原计划 4 个工作量点。']),
      '', '## 当前版本与签字',
      ...Object.keys(specs).map(k => '- '+specs[k].file+' v'+s.artifacts[k]+' / '+specs[k].who+'：'+({pending:'待审',revise:'退件',pass:'通过'})[result(s,k)]),
      '', '## 交接记录', ...s.timeline.map(e => e.seq+'. '+e.who+'：'+e.text), '',
      '演练记录，不代表真实软件通过测试或已发布。'
    ].join('\n');
  }
  // Live decisions and status transitions remain server-owned. This UI projection
  // never runs the simulation state machine or invents employee activity.
  function liveOffice(s) {
    const active = new Map(s.tasks.filter(t => t.status === 'running').map(t => [t.agent,t]));
    const waiting = new Set(s.inbox.filter(i => i.status === 'pending')
      .map(i => s.tasks.find(t => t.id === i.source)?.agent).filter(Boolean));
    return s.agents.map(a => {
      const t=active.get(a.id);
      const review=t && s.events.some(e => e.task===t.id && e.kind==='review');
      return {...a, activity: t ? (review ? 'review' : 'working') :
        waiting.has(a.id) ? 'approval' : 'idle', assignment:t?.title};
    });
  }
  return {specs,options,start,actions,apply,ready,result,markdown,liveOffice};
});
