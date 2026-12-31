const assert=require('node:assert/strict');
const test=require('node:test').test;
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process');
const root=path.resolve(__dirname,'..');
const tracked=new Set(cp.execFileSync('git',['ls-files'],{cwd:root,encoding:'utf8'}).trim().split('\n'));
const read=file=>fs.readFileSync(path.join(root,file),'utf8');
const rootPages=[...tracked].filter(file=>file.endsWith('.html')&&!file.includes('/')&&read(file).includes('<footer>'));
const localizedPages=rootPages.flatMap(file=>['fr','ar'].map(lang=>`${lang}/${file}`));
const expectedTargets=new Set([...tracked,...localizedPages,'lang-switcher.css','lang-switcher.js']);
const decode=value=>value.replace(/&amp;/g,'&').replace(/&nbsp;/g,' ');
const text=value=>decode(value.replace(/<[^>]*>/g,' ')).replace(/\s+/g,' ').trim();

test('All four plan explanations stay aligned across pricing, FAQ and localized assistant answers',()=>{
 for(const lang of ['en','fr','ar']){
  const prefix=lang==='en'?'':lang+'/';
  const pricing=read(prefix+'pricing.html');
  const guidance=pricing.match(/<section class="evidence" id="plan-scope">([\s\S]*?)<\/section>/)?.[1];
  assert.ok(guidance,lang+' plan choice guidance');
  for(const plan of ['Starter','Team','Growth','Enterprise'])assert.ok(guidance.includes(plan),lang+' '+plan+' explanation');
  const faq=read(prefix+'faq.html');
  const body=faq.match(/<details id="faq-which-plan-should-we-choose"><summary>[\s\S]*?<\/summary>([\s\S]*?)<\/details>/)[1];
  const answer=[...body.matchAll(/<p[^>]*>([\s\S]*?)<\/p>/g)].map(m=>text(m[1])).join('\n\n');
  const index=JSON.parse(read(lang==='en'?'faq-index.json':`faq-index-${lang}.json`));
  const entry=index.entries.find(entry=>entry.id==='faq-which-plan-should-we-choose');
  assert.equal(entry.answer,answer,lang+' assistant matches visible answer');
  const structured=[...faq.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map(m=>JSON.parse(m[1])).find(doc=>doc['@type']==='FAQPage');
  assert.equal(structured.mainEntity.find(item=>item.name===entry.question).acceptedAnswer.text,answer,lang+' structured answer');
 }
});

test('all public prices show the annual payment and ingestion guidance follows the agreed policy',()=>{
 const expected={
  en:{annual:['$24,000','$54,000','$84,000'],thresholds:['50%','75%','100%'],continuous:/Ingestions continue/,period:/activation anniversary/},
  fr:{annual:['24 000 $','54 000 $','84 000 $'],thresholds:['50 %','75 %','100 %'],continuous:/Les ingestions continuent/,period:/date anniversaire d’activation/},
  ar:{annual:['$24,000','$54,000','$84,000'],thresholds:['50%','75%','100%'],continuous:/يستمر إدخال البيانات/,period:/تاريخ التفعيل/},
 };
 for(const [lang,values] of Object.entries(expected)){
  const html=read((lang==='en'?'':lang+'/')+'pricing.html');
  const home=read((lang==='en'?'':lang+'/')+'index.html');
  for(const [i,plan] of ['starter','team','growth'].entries()){
   const card=html.match(new RegExp('<article class="plan-card" id="'+plan+'">([\\s\\S]*?)<\\/article>'))[1];
   assert.ok(card.includes(values.annual[i]),lang+' '+plan+' annual commitment');
   const title=plan[0].toUpperCase()+plan.slice(1);
   const homeCard=home.match(new RegExp('<article class="plan-card"><h3>'+title+'<\\/h3>([\\s\\S]*?)<\\/article>'))[1];
   assert.ok(homeCard.includes(values.annual[i]),lang+' '+plan+' annual commitment on home');
  }
  const guidance=html.match(/<section class="evidence" id="ingestion-allowance">([\s\S]*?)<\/section>/)[1];
  for(const threshold of values.thresholds)assert.ok(guidance.includes(threshold),lang+' usage alert '+threshold);
  assert.match(text(guidance),values.continuous,lang+' continued ingestion');
  assert.match(text(guidance),values.period,lang+' subscription period');
  assert.match(text(guidance),/Raw/,lang+' metered stage');
  assert.match(text(guidance),lang==='ar'?/Silver.*Gold.*ذكاء الأعمال/:/Silver.*Gold.*BI/,lang+' downstream stages distinguished');
 }
});

test('public pages have valid internal links, assets and fragment targets',()=>{
 const problems=[];
 for(const file of [...rootPages,...localizedPages]){
  const html=read(file),ids=[...html.matchAll(/\bid=["']([^"']+)["']/g)].map(m=>m[1]);
  if(new Set(ids).size!==ids.length)problems.push(file+': duplicate id');
  for(const match of html.matchAll(/\b(?:href|src|poster)=["']([^"']+)["']/g)){
   const href=decode(match[1]);if(/^(?:mailto:|tel:|data:|javascript:)/i.test(href))continue;
   const url=new URL(href,'https://leantrace.org/'+file);if(url.origin!=='https://leantrace.org')continue;
   let target=decodeURIComponent(url.pathname).replace(/^\//,'');if(!target||target.endsWith('/'))target+='index.html';
   if(!expectedTargets.has(target)){problems.push(file+': unpublished target '+href);continue;}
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
 for(const file of rootPages){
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

test('French and Arabic versions exist for every public page and stay self-consistent',()=>{
 const sitemap=read('sitemap.xml');
 for(const source of rootPages){
  for(const lang of ['fr','ar']){
   const file=`${lang}/${source}`;
   assert.ok(fs.existsSync(path.join(root,file)),file+' exists');
   const html=read(file);
   assert.ok(html.includes(`<html lang="${lang}"`),file+' language');
   if(lang==='ar')assert.ok(html.includes('<html lang="ar" dir="rtl">'),file+' RTL direction');
   const canonical=source==='index.html'?`https://leantrace.org/${lang}/`:`https://leantrace.org/${lang}/${source}`;
   assert.ok(html.includes('href="'+canonical+'"'),file+' canonical');
   assert.ok(sitemap.includes('<loc>'+canonical+'</loc>'),file+' localized sitemap');
   assert.ok(html.includes('class="lang-switcher"'),file+' language switcher');
   assert.ok(html.includes('href="../lang-switcher.css"'),file+' switcher styles');
   assert.ok(html.includes('src="../lang-switcher.js"'),file+' switcher script');
   assert.ok(html.includes('hreflang="en"')&&html.includes('hreflang="fr"')&&html.includes('hreflang="ar"')&&html.includes('hreflang="x-default"'),file+' hreflang set');
   assert.ok(html.includes('src="../assistant.mjs')&&html.includes('href="../assistant.css'),file+' localized assistant assets');
   const menuListed=(()=>{const sourceHtml=read(source);const nav=sourceHtml.match(/<nav aria-label="Main navigation">([\s\S]*?)<\/nav>/)?.[1]||'';return nav.includes('href="'+(source==='index.html'?'./':source)+'"');})();
   assert.equal((html.match(/aria-current="page"/g)||[]).length,menuListed?1:0,file+' current navigation entry');
  }
 }
});

test('localized FAQ indexes match the English anchors and carry translated answers',()=>{
 const english=JSON.parse(read('faq-index.json')).entries;
 for(const lang of ['fr','ar']){
  const localized=JSON.parse(read(`faq-index-${lang}.json`));
  assert.equal(localized.language,lang);
  assert.deepEqual(localized.entries.map(entry=>entry.id),english.map(entry=>entry.id),lang+' FAQ anchors');
  assert.equal(localized.entries.length,english.length,lang+' FAQ count');
  for(const entry of localized.entries){
   assert.ok(entry.question.trim(),entry.id+' translated question');
   assert.ok(entry.answer.trim(),entry.id+' translated answer');
   assert.equal(entry.source,`${lang}/faq.html#${entry.id}`,entry.id+' source');
  }
  if(lang==='ar')assert.doesNotMatch(JSON.stringify(localized),/لينتريس/,lang+' product name');
 }
});

test('shared language switcher covers every published page and both directions',()=>{
 const script=read('lang-switcher.js'),styles=read('lang-switcher.css');
 for(const source of rootPages){
  assert.ok(script.includes("'"+source+"'")||source==='index.html'||script.includes(source.replace('.html','')),source+' switcher mapping');
 }
 for(const label of ['English','Français','العربية'])assert.ok(script.includes(label),label+' switcher language');
 assert.ok(styles.includes('[dir="rtl"]'),'RTL presentation rules');
 assert.ok(styles.includes('.lang-dropdown'),'switcher dropdown rules');
});

test('language switcher sits immediately before the Menu button at the right of the header',()=>{
 for(const file of [...rootPages,...localizedPages]){
  const header=read(file).match(/<div class="header-end">([\s\S]*?)<\/div>\s*<\/header>/);
  assert.ok(header,file+' header end group');
  const inner=header[1];
  const switcher=inner.indexOf('class="lang-switcher"'),menu=inner.indexOf('class="menu-trigger"');
  assert.ok(switcher>=0&&menu>=0&&switcher<menu,file+' switcher before menu');
 }
});

test('referral amounts match annualized public prices and the advertised rates',()=>{
 const offers=JSON.parse(read('pricing.html').match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]).offers;
 const table=read('partners.html').match(/<tbody\b[^>]*>([\s\S]*?)<\/tbody>/)[1];
 const rows=[...table.matchAll(/<tr\b[^>]*>([\s\S]*?)<\/tr>/g)].map(row=>[...row[1].matchAll(/<(?:th|td)\b[^>]*>([\s\S]*?)<\/(?:th|td)>/g)].map(cell=>text(cell[1])));
 const rates={Starter:10,Team:10,Growth:7,Enterprise:5};
 assert.equal(rows.length,4);
 for(const [plan,annual,rate,commission] of rows){
  const amount=value=>Number(value.replace(/[^\d.]/g,''));
  if(plan==='Enterprise'){
   // Enterprise is priced on a tailored quote: no published price, only the rate.
   assert.equal(offers.find(offer=>offer.name===plan).price,undefined,'Enterprise has no published price');
   assert.equal(annual,'Agreed in the contract');
   assert.equal(amount(rate),rates[plan],plan+' rate');
   assert.equal(commission,'5% of the signed subscription');
   assert.ok(read('llms.txt').includes('Enterprise 5% (on the annual subscription agreed with the customer).'),plan+' public summary');
   continue;
  }
  const price=Number(offers.find(offer=>offer.name===plan).price)*12;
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
 for(const file of rootPages){
  const html=read(file);
  assert.match(html,/<script type="module" src="assistant\.mjs(\?v=[\w.-]+)?"><\/script>/,file+' FAQ assistant');
  assert.match(html,/<link rel="stylesheet" href="assistant\.css(\?v=[\w.-]+)?">/,file+' FAQ styles');
  assert.equal([...html.matchAll(/<h1\b/g)].length,1,file+' main heading');
 }
});

test('security links reach the security recording and old walkthroughs identify their layout',()=>{
 assert.ok(read('index.html').includes('href="demo.html#security-walkthrough">Watch the security video'));
 const demo=read('demo.html');
 assert.match(demo, /id="security-walkthrough"[\s\S]*?youtube-nocookie\.com\/embed\/ou8KEH0dpXg/);
 assert.equal((demo.match(/For CRM collection/g)||[]).length,1);
 assert.match(read('getting-started.html'),/earlier workspace layout/);
});

test('full journey video replaces the older source-to-Gold walkthroughs in each language',()=>{
 const videos={'demo.html':'H6LXGxex3rM','fr/demo.html':'hNpSGNkZmY8','ar/demo.html':'V0IWXk0CCpc'};
 for(const [file,id] of Object.entries(videos)){
  const demo=read(file);
  assert.match(demo,new RegExp('id="full-journey"[\\s\\S]*?youtube-nocookie\\.com/embed/'+id),file+' journey video');
  for(const old of ['MURyA4HrJh8','TbRIWUgPMa0'])assert.ok(!demo.includes(old),file+' still embeds '+old);
  for(const other of Object.values(videos).filter(v=>v!==id))assert.ok(!demo.includes(other),file+' embeds another language');
  assert.ok(demo.includes('youtube-nocookie.com/embed/ou8KEH0dpXg'),file+' keeps the security video');
 }
 for(const file of ['user-guide.html','fr/user-guide.html','ar/user-guide.html']){
  const guide=read(file);
  for(const id of ['source-to-bi-example','sign-in','extract-to-raw','connect-storage','display-in-bi','going-further'])assert.ok(guide.includes('id="'+id+'"'),file+' '+id);
  assert.doesNotMatch(guide,/current-orders-|orders_by_region/,file+' old orders exercise');
 }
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

test('storage and groups video and guide appear in each language',()=>{
 const videos={'':'N58bWP6kSrU','fr/':'64ZCaEcuUl0','ar/':'ArOPuIj-sk4'};
 for(const [prefix,id] of Object.entries(videos)){
  assert.match(read(prefix+'demo.html'),new RegExp('id="storage-and-groups"[\\s\\S]*?youtube-nocookie\\.com/embed/'+id+'[\\s\\S]*?youtu\\.be/'+id),prefix+'demo video');
  const guide=read(prefix+'user-guide.html');
  assert.match(guide,/href="#share-data-with-groups"/,prefix+'guide navigation');
  assert.match(guide,/id="share-data-with-groups"[\s\S]*?id="send-a-group-view-to-bi"/,prefix+'groups and BI steps');
 }
});

test('streaming video, stress test and EC2 date appear in each language, with no test counts',()=>{
 const videos={'':'AS-YqKcbY4g','fr/':'oGOsXxGvLhQ','ar/':'9tzXEpNN9Nc'};
 for(const [prefix,id] of Object.entries(videos)){
  assert.match(read(prefix+'demo.html'),new RegExp('id="streaming"[\\s\\S]*?youtube-nocookie\\.com/embed/'+id+'[\\s\\S]*?youtu\\.be/'+id),prefix+'demo video');
  assert.match(read(prefix+'index.html'),/id="home-streaming"[\s\S]*?href="demo\.html#streaming"/,prefix+'home streaming');
  assert.match(read(prefix+'verified-behavior.html'),/id="streaming-qualification"[\s\S]*?332[, ]767/,prefix+'stress evidence');
  const paper=read(prefix+'engineering.html');
  assert.match(paper,/href="#streaming-stress"[\s\S]*?id="streaming-stress"[\s\S]*?127[, ]403/,prefix+'paper section');
  for(const page of ['index.html','verified-behavior.html','engineering.html'])assert.match(read(prefix+page),/EC2/,prefix+page+' EC2');
  assert.doesNotMatch(paper,/1[, ]135|automated tests|tests automatisés|اختبارًا آليًا/,prefix+'no test counts');
 }
});
