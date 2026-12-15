const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
class Node {
 constructor(){this.children=[]}
 append(...a){this.children.push(...a)}
 replaceChildren(...a){this.children=a}
 setAttribute(k,v){this[k]=v}
 click(){return this.onclick?.()}
}
const ids={}, get=k=>ids[k]??=new Node();
const data=fs.readFileSync(require('node:path').join(__dirname,'hire.html'),'utf8').split('<script>')[1].split('</script>')[0];
let calls=0, timers=[];
const globals={document:{getElementById:get,createElement:()=>new Node()},setTimeout:f=>timers.push(f),fetch:()=>{calls++;throw Error('unexpected');}};
(async()=>{
 vm.runInNewContext(data,globals);
 assert.equal(get('floor').children.length,100);
 assert.equal(get('count').textContent,99);
 get('no').click();
 assert.match(get('desk').innerHTML,/99/);
 get('again').click();
 let before=get('bill').innerHTML;
 get('tier').onchange({target:{value:'mini'}});
 get('salary').onchange({target:{value:'1024'}});
 assert.notEqual(get('bill').innerHTML,before);
 get('yes').click();
 assert.equal(get('count').textContent,100);
 await timers.shift()();
 assert.match(get('doc').textContent,/验收草案/);
 assert.match(get('usage').textContent,/未调用模型/);
 get('floor').children.at(-1).click();
 assert.match(get('detail').textContent,/林栀/);
 assert.equal(calls,0);
 console.log('UI logic: 100 seats, reject, approve, salary/price, hire, handoff, no API');
})().catch(e=>{console.error(e);process.exit(1)});
