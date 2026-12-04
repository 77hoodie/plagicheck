// Teste de lógica de apresentação sem navegador; execute com Node.js (opcional).
const assert=require('node:assert/strict');const fs=require('node:fs');const vm=require('node:vm');
class El{constructor(tag){this.tagName=tag;this.children=[];this.value='';this.disabled=false;this.style={};this.classList={toggle(){},add(){},remove(){}};this.textContent='';}append(...items){this.children.push(...items);}replaceChildren(...items){this.children=items;}addEventListener(){}scrollIntoView(){}}
const html=fs.readFileSync('api/templates/index.html','utf8'),ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(x=>x[1]);assert.equal(ids.length,new Set(ids).size);const elements=new Map(ids.map(id=>[id,new El(id)]));
const document={getElementById:id=>{assert(elements.has(id),`ID ausente: ${id}`);return elements.get(id);},createElement:tag=>new El(tag),createTextNode:x=>String(x),createDocumentFragment:()=>new El('fragment')};
const context=vm.createContext({document,Intl,Date,Map,Set,Math,Number,Array,String,JSON,Promise,console,setTimeout,clearTimeout,AbortController,fetch:async()=>({ok:true,json:async()=>({environment:'local'})})});
vm.runInContext(fs.readFileSync('api/static/app.js','utf8'),context);
vm.runInContext(`
const example={job_id:'a'.repeat(32),created:'2026-12-03T12:00:00Z',state:'completed',documents:3,total_batches:2,done_batches:2,total_pairs:3,done_pairs:3,batches:[{batch_id:'0000',worker:'worker-a',pid:'8',count:'2',finished:'2026-12-03T12:00:02Z'},{batch_id:'0001',worker:'worker-b',pid:'9',count:'1',finished:'2026-12-03T12:00:04Z'}],active:[]};renderStatus(example);
rows=[{a:'01.txt',b:'02.txt',similarity:100},{a:'01.txt',b:'03.txt',similarity:70},{a:'02.txt',b:'03.txt',similarity:0}];hasResults=true;$('threshold').value='100';renderResults();
`,context);
assert.equal(elements.get('percent').textContent,'100%');assert.equal(elements.get('metric-batches').textContent,'2/2');assert.equal(elements.get('metric-time').textContent,'4,00 s');assert.equal(elements.get('hosts').children.length,2);assert.equal(elements.get('result-count').textContent,'3');assert.equal(elements.get('results').children[0].children.length,1);assert.match(elements.get('page-info').textContent,/de 1/);
vm.runInContext(`$('search').value='inexistente';renderResults();`,context);assert.match(elements.get('page-info').textContent,/Nenhum par/);
vm.runInContext(`$('search').value='';$('threshold').value='0';rows=Array.from({length:60},(_,i)=>({a:'x'+i,b:'y',similarity:i}));renderResults();$('next').onclick();`,context);assert.match(elements.get('page-info').textContent,/26–50 de 60/);assert.equal(elements.get('results').children[0].children.length,25);
console.log('OK: IDs HTML, métricas reais derivadas do estado, distribuição por worker, duração, filtros e paginação. DOM simulado; não valida renderização no navegador.');
