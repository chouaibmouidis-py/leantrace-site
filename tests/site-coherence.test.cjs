const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process');
const root=path.resolve(__dirname,'..');
const tracked=new Set(cp.execFileSync('git',['ls-files'],{cwd:root,encoding:'utf8'}).trim().split('\n'));
const read=file=>fs.readFileSync(path.join(root,file),'utf8');
const pages=[...tracked].filter(file=>file.endsWith('.html')&&read(file).includes('<footer>'));
const decode=value=>value.replace(/&amp;/g,'&').replace(/&nbsp;/g,' ');
const text=value=>decode(value.replace(/<[^>]*>/g,' ')).replace(/\s+/g,' ').trim();

test('public pages have valid internal links, assets and fragment targets',()=>{
 const problems=[];
 for(const file of pages){
  const html=read(file),ids=[...html.matchAll(/\bid=["']([^"']+)["']/g)].map(m=>m[1]);
  if(new Set(ids).size!==ids.length)problems.push(file+': duplicate id');
  for(const match of html.matchAll(/\b(?:href|src|poster)=["']([^"']+)["']/g)){
   const href=decode(match[1]);if(/^(?:mailto:|tel:|data:|javascript:)/i.test(href))continue;
   const url=new URL(href,'https://leantrace.org/'+file);if(url.origin!=='https://leantrace.org')continue;
   let target=decodeURIComponent(url.pathname).replace(/^\//,'');if(!target||target.endsWith('/'))target+='index.html';
   if(!tracked.has(target)){problems.push(file+': unpublished target '+href);continue;}
   if(!fs.existsSync(path.join(root,target))){problems.push(file+': missing file '+href);continue;}
   if(url.hash&&target.endsWith('.html')){
    const fragment=decodeURIComponent(url.hash.slice(1));const source=read(target);
    if(!source.includes('id="'+fragment+'"')&&!source.includes("id='"+fragment+"'"))problems.push(file+': missing fragment '+href);
   }
  }
 }
 assert.deepEqual(problems,[]);
});

test('canonical pages, navigation and sitemap agree on Partners',()=>{
 const sitemap=read('sitemap.xml');
 for(const file of pages){
  const html=read(file),canonical=file==='index.html'?'https://leantrace.org/':'https://leantrace.org/'+file;
  assert.ok(html.includes('href="'+canonical+'"'),file+' canonical');
  assert.ok(sitemap.includes('<loc>'+canonical+'</loc>'),file+' sitemap');
  assert.ok(html.includes('href="partners.html"'),file+' Partners link');
  const current=[...html.matchAll(/<a\b([^>]*aria-current="page"[^>]*)>/g)];
  const destination=file==='index.html'?'./':file;
  const nav=html.match(/<nav aria-label="Main navigation">([\s\S]*?)<\/nav>/)[1];
  const listed=nav.includes('href="'+destination+'"');
  assert.equal(current.length,listed?1:0,file+' current navigation');
  if(listed)assert.ok(current[0][1].includes('href="'+destination+'"'),file+' active page');
 }
});

test('referral amounts match annualized public prices and the advertised rates',()=>{
 const offers=JSON.parse(read('pricing.html').match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]).offers;
 const table=read('partners.html').match(/<tbody\b[^>]*>([\s\S]*?)<\/tbody>/)[1];
 const rows=[...table.matchAll(/<tr\b[^>]*>([\s\S]*?)<\/tr>/g)].map(row=>[...row[1].matchAll(/<(?:th|td)\b[^>]*>([\s\S]*?)<\/(?:th|td)>/g)].map(cell=>text(cell[1])));
 const rates={Starter:10,Team:10,Growth:7,Enterprise:5};
 assert.equal(rows.length,4);
 for(const [plan,annual,rate,commission] of rows){
  const price=Number(offers.find(offer=>offer.name===plan).price)*12;
  const amount=value=>Number(value.replace(/[^\d.]/g,''));
  assert.equal(amount(annual),price,plan+' annual price');
  assert.equal(amount(rate),rates[plan],plan+' rate');
  assert.equal(amount(commission),price*rates[plan]/100,plan+' commission');
  assert.ok(read('llms.txt').includes(annual.replace('From ','')),plan+' public summary');
 }
});

test('compact commission labels retain the exact table column meaning',()=>{
 const html=read('partners.html');
 const headings=[...html.match(/<thead\b[^>]*>([\s\S]*?)<\/thead>/)[1].matchAll(/<th\b[^>]*>([\s\S]*?)<\/th>/g)].map(m=>text(m[1]));
 const rows=[...html.match(/<tbody\b[^>]*>([\s\S]*?)<\/tbody>/)[1].matchAll(/<tr\b[^>]*>([\s\S]*?)<\/tr>/g)];
 for(const row of rows){
  const labels=[...row[1].matchAll(/<td\b[^>]*data-label="([^"]+)"[^>]*>/g)].map(m=>m[1]);
  assert.deepEqual(labels,headings.slice(1));
 }
});

test('FAQ page, search index and structured answers describe the same published knowledge',()=>{
 const faq=read('faq.html'),index=JSON.parse(read('faq-index.json')).entries;
 const structured=[...faq.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)]
  .map(m=>JSON.parse(m[1])).find(document=>document['@type']==='FAQPage').mainEntity;
 assert.equal(index.length,structured.length);
 for(const entry of index){
  assert.ok(faq.includes('<details id="'+entry.id+'"'),entry.question+' anchor');
  const question=structured.find(item=>item.name===entry.question);
  assert.ok(question,entry.question+' structured answer');
  assert.equal(question.acceptedAnswer.text,entry.answer,entry.question+' exact answer');
 }
 const topics=JSON.parse(read('scripts/faq-topics.json'));
 assert.deepEqual(Object.keys(topics).sort(),index.map(entry=>entry.question).sort());
});

test('every public page loads the same FAQ assistant and keeps one main heading',()=>{
 for(const file of pages){
  const html=read(file);
  assert.match(html,/<script type="module" src="assistant\.mjs"><\/script>/,file+' FAQ assistant');
  assert.match(html,/<link rel="stylesheet" href="assistant\.css">/,file+' FAQ styles');
  assert.equal([...html.matchAll(/<h1\b/g)].length,1,file+' main heading');
 }
});

test('security links reach the security recording and old walkthroughs identify their layout',()=>{
 assert.ok(read('index.html').includes('href="demo.html#security-walkthrough">Watch the security video'));
 const demo=read('demo.html');
 assert.match(demo, /id="security-walkthrough"[\s\S]*?youtube-nocookie\.com\/embed\/ou8KEH0dpXg/);
 assert.equal((demo.match(/For CRM collection/g)||[]).length,1);
 assert.match(demo,/This recording shows an earlier interface/);
 assert.match(read('getting-started.html'),/earlier workspace layout/);
});

test('machine-readable service scope follows the current public FAQ',()=>{
 const faq=read('faq.html');
 const structured=[...faq.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)]
  .map(m=>JSON.parse(m[1])).find(document=>document['@type']==='FAQPage').mainEntity;
 const scope=structured.find(item=>item.name==='What does LeanTrace cover?');
 assert.ok(scope,'current scope question');
 assert.ok(read('llms.txt').includes(scope.acceptedAnswer.text),'same published scope in llms.txt');
 assert.doesNotMatch(read('llms.txt'),/## What LeanTrace is not|Not a general-purpose DAG orchestrator|Not a data warehouse/);
});

test('layer access guide and product video document administrator-controlled durations',()=>{
 const guide=read('user-guide.html');
 for(const id of ['access-raw-and-silver','choose-layer-access','change-layer-access']) assert.ok(guide.includes('id="'+id+'"'),id);
 for(const label of ['No access','24 hours','48 hours','72 hours','Without expiration','Load current access','Restart duration']) assert.ok(guide.includes(label),label);
 assert.doesNotMatch(guide,/Consumers see the Gold workspace\.|Consumers arrive in this workspace\.|Consumers work with published Gold data\./);
 assert.ok(read('demo.html').includes('youtube-nocookie.com/embed/bJxgkiisVYA'));
 assert.ok(read('llms.txt').includes('24, 48 or 72 hours'));
});

test('new access video preserves its widescreen aspect ratio',()=>{
 const frame=read('demo.html').match(/<iframe[^>]+bJxgkiisVYA[^>]*>/)?.[0];
 assert.ok(frame);
 assert.match(frame,/aspect-ratio:16\/9/);
});
