// The flow diagram is drawn from a real snapshot of the offline scheduler.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const Flow = require('../opencompany/web/flow.js');
const s = JSON.parse(execFileSync('python3',['-B','-c',`
from opencompany.runtime import Company
from tempfile import TemporaryDirectory
import json
with TemporaryDirectory() as root:
    company = Company(root+'/test.db', background=False)
    company.sample()
    for choice in [True, True, True, True, False, False, True]:
        while company.tick():
            pass
        company.decide(company.state['inbox'][-1]['id'], choice, '' if choice else '改标题')
    print(json.dumps(company.snapshot(),ensure_ascii=False))
`],{encoding:'utf8'}));
const {nodes,width,height,focus} = Flow.layout(s);
assert.ok(focus>width/2, 'the finished project focuses its last step');
const at = new Map(nodes.map(n=>[n.id,n]));
assert.equal(nodes.length, s.tasks.length+s.inbox.length);
assert.equal(nodes.filter(n=>n.kind==='ceo').length, 7);
for(const n of nodes){
  assert.ok(n.x>=0 && n.x<width && n.y>=0 && n.y<height, n.title);
  for(const id of n.links)assert.ok(at.get(id).x<n.x, 'work flows left to right: '+n.title);
}
// The direction decision gates its branch, and the rejected final leads to a revision.
const gated = s.tasks.find(t=>t.gate);
assert.ok(at.get(gated.id).links.includes('d:'+gated.gate));
const revised = s.tasks.find(t=>t.supersedes && t.final);
assert.equal(at.get(revised.supersedes).status, 'superseded');
assert.ok(nodes.every(n=>n.links.length<=n.deps.length));
assert.ok(nodes.reduce((sum,n)=>sum+n.links.length,0) < nodes.reduce((sum,n)=>sum+n.deps.length,0));
s.tasks[1].title = '<img src=x onerror=alert(1)> "quoted"';
const svg = Flow.svg(s, x=>x);
assert.doesNotMatch(svg, /<img/);
assert.match(svg, /&lt;img/);
assert.equal((svg.match(/class="node /g)||[]).length, nodes.length);
console.log('Decision flow: '+nodes.length+' nodes, gates, rework and escaping passed');

const legal=Flow.layout({
  agents:[],
  tasks:[
    {id:'deliver',agent:'author',deps:[]},
    {id:'proof',review:true,agent:'qa',deps:['deliver']},
    {id:'policy',review:true,agent:'legal',deps:['deliver']}
  ],
  inbox:[{id:'sign',kind:'acceptance',source:'deliver',check:'proof',status:'pending'}]
});
assert.deepEqual(legal.nodes.find(n=>n.id==='policy').links,['proof']);
assert.deepEqual(legal.nodes.find(n=>n.id==='d:sign').links,['policy']);
