const assert = require('node:assert/strict');
const vm = require('node:vm');
const html = require('node:fs').readFileSync('docs/index.html','utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
assert.doesNotMatch(html,/<script src|<link |<iframe|fetch\(|localStorage|XMLHttpRequest/);
class Element {
  constructor(){this.children=[]}
  append(x){this.children.push(x)}
  replaceChildren(){this.children=[]}
  focus(){}
  click(){this.onclick?.()}
}
async function run(story,hire,language){
  const nodes = Object.fromEntries([...html.matchAll(/ id="([^"]+)"/g)].map(m=>[m[1],new Element()]));
  const document = {documentElement:{},createElement:()=>new Element(),
      getElementById:id=>nodes[id],querySelectorAll:()=>[new Element(),new Element(),new Element()]};
  let saved;
  vm.runInNewContext(script,{document,Blob,navigator:{language},location:{origin:'null'},
    URL:{createObjectURL:b=>{saved=b;return 'blob:test'}},setTimeout(){}});
  const text = ()=>nodes.draft.children.map(x=>x.textContent).join('\n');
  const choose = yes=>nodes[yes?'yes':'no'].click();
  assert.equal(document.documentElement.lang, language);
  assert.match(text(),language==='zh-CN'?/向我申请招人/:/second editor/);
  choose(story);
  nodes.lang.click();
  assert.notEqual(document.documentElement.lang,language);
  assert.equal(text().includes('second editor'),story);
  choose(!hire);
  choose(false); // Revisit the staffing choice.
  choose(hire);
  assert.equal(text().includes('Alternative opening'),hire);
  assert.equal(text().includes('备选标题'),hire);
  assert.match(nodes.meta.textContent,hire?/^5 /:/^4 /);
  choose(true);
  assert.equal(saved,undefined);
  choose(true);
  const file=await saved.text();
  assert.equal(file.includes('second editor'),story);
  assert.equal(file.includes('备选标题'),hire);
  choose(false);
  assert.match(nodes.step.textContent,/01 \/ 03/);
  choose(true);nodes.back.click();assert.match(nodes.step.textContent,/01 \/ 03/);
  choose(true);choose(true);nodes.reset.click();assert.match(nodes.step.textContent,/01 \/ 03/);
  return file;
}
(async()=>{
  const docs=new Set();
  for(const lang of ['zh-CN','en'])for(const story of [true,false])for(const hire of [true,false])
    docs.add(await run(story,hire,lang));
  assert.equal(docs.size,4);
  console.log('Standalone sample: 4 outcomes × 2 languages, back, revise, accept and export passed');
})().catch(e=>{console.error(e);process.exitCode=1});
