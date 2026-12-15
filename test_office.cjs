const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const f=require('./company-flow.js');
const rooms=require('./office-rooms.js');
class Node {
  constructor(){this.children=[];this.style={setProperty(){}};}
  append(...items){this.children.push(...items);}
  replaceChildren(...items){this.children=items;}
  setAttribute(key,value){this[key]=value;}
  click(){return this.onclick?.();}
}
const js=fs.readFileSync(path.join(__dirname,'office.js'),'utf8');
function mount(query){
 const nodes={},get=k=>nodes[k]??=new Node();
 vm.runInNewContext(js,{Map,URLSearchParams,location:{search:query},CompanyFlow:f,OfficeRooms:rooms,
   document:{getElementById:get,createElement:()=>new Node()}});
 return get;
}
const get=mount('');
assert.equal(get('north').children.length+get('south').children.length,10);
assert.equal(get('headcount').textContent,'99/100 员工');
assert.match(get('inspector').children[1].textContent,/人事/);
assert.equal(get('inspector').children.find(n=>n.className==='controls').children[0].href,'./hire.html');
get('board').click();
get('inspector').children.find(n=>n.className==='controls').children[1].click();
assert.equal(get('headcount').textContent,'99/100 员工');
for(const branch of ['99','100']){
  const get=mount('?staff='+branch);
  const open=(section,index)=>get(section).children[index].click();
  const ctl=(i=0)=>get('inspector').children.find(n=>n.className==='controls').children[i];
  assert.equal(get('headcount').textContent,branch+'/100 员工');
  ctl().click(); // Decide scope.
  open('north',4);ctl().click(); // QA rejects.
  assert.match(get('north').children[4]['aria-label'],/已退回/);
  assert.match(get('north').children[1]['aria-label'],/需要修订/);
  ctl().click();ctl().click(); // Go to engineering and submit.
  open('north',4);ctl().click();
  open('north',3);ctl().click();
  open('north',2);ctl().click();
  open('south',3);ctl().click(); // Legal rejects.
  ctl().click();ctl().click(); // Ops submits.
  open('south',3);ctl().click();
  get('board').click();ctl().click();
  assert.match(get('inspector').children[3].textContent,/批准模拟发布/);
}
console.log('Office: ten rooms, 99/100 headcount, navigation, QA and Legal rework, CEO release pass');
