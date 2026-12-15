const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const flow = require('./company-flow.js');
class Node {
  constructor() {this.children=[];}
  append(...items) {this.children.push(...items);}
  replaceChildren(...items) {this.children=items;}
  click() {this.onclick?.();}
}
const source=fs.readFileSync(path.join(__dirname,'release.html'),'utf8').split('<script>')[1].split('</script>')[0];
for(const staff of ['99','100']){
  for(const choice of [0,1]){
    const nodes={},get=k=>nodes[k]??=new Node();
    vm.runInNewContext(source,{
      CompanyFlow:flow, URLSearchParams, location:{search:'?staff='+staff},
      document:{getElementById:get,createElement:()=>new Node(),createTextNode:t=>t},
    });
    assert.equal(get('reviewsPanel').hidden,true);
    assert.equal(get('ceoActions').children.length,0);
    get('scopeActions').children[choice].click();
    assert.equal(get('reviewsPanel').hidden,false);
    assert.match(get('scopeBrief').children[0].textContent,choice===0?/周五/:/延期/);
    assert.match(get('owner').textContent,staff==='99'?/周澄/:/林栀/);
    let steps=0;
    while(!get('next').hidden && steps++ < 10)get('next').click();
    assert.ok(steps<10);
    assert.match(get('counter').textContent,/4\/4/);
    get('ceoActions').children[0].click();
    assert.match(get('decision').textContent,/批准模拟发布/);
    get('restart').click();
    assert.equal(get('reviewsPanel').hidden,true);
  }
}
console.log('Offline UI: all four hire/scope combinations reach the CEO gate, then reset');
