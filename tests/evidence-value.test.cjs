const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),test=require('node:test');
const root=path.resolve(__dirname,'..'),read=p=>fs.readFileSync(path.join(root,p),'utf8');
for(const [lang,prefix,title] of [['en','','Clean data for your reports.'],['fr','fr/','Des données fiables pour vos rapports.'],['ar','ar/','بيانات نظيفة وموثوقة لتقاريرك.']])test(`${lang}: value proposition connects file evidence, decisions and investigation`,()=>{
 const home=read(prefix+'index.html');assert.ok(home.match(/<h1>[\s\S]*?<\/h1>/)[0].includes(title));
 for(const file of ['index.html','solution.html']){
  const html=read(prefix+file),section=html.match(/<section class="evidence" id="account-for-your-data">([\s\S]*?)<\/section>/)?.[1];assert.ok(section,file);
  for(const id of ['verify-files','attribute-decisions','investigate-incidents','prepare-audits'])assert.ok(section.includes('id="'+id+'"'),id);
  assert.ok(section.includes('user-guide.html#contract-decision-trail'));assert.ok(section.includes('SHA-256'));
 }
 const faq=read(prefix+'faq.html'),index=JSON.parse(read(lang==='en'?'faq-index.json':`faq-index-${lang}.json`));
 const entry=index.entries.find(e=>e.id==='faq-is-there-an-audit-trail');assert.ok(entry.answer.includes('SHA-256'));assert.ok(faq.includes('user-guide.html#contract-decision-trail'));
});
test('machine-readable summary includes contract accountability',()=>{assert.ok(read('llms.txt').includes('Account for your data, with evidence.'));assert.ok(read('llms.txt').includes('created_by'));assert.ok(read('llms.txt').includes('activated_by'));});
