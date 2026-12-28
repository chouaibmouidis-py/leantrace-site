const fs=require('node:fs'),path=require('node:path'),test=require('node:test'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..'),read=f=>fs.readFileSync(path.join(root,f),'utf8');
for(const lang of ['en','fr','ar'])test(`${lang}: site evidence follows current Silver and access policy`,()=>{
 const prefix=lang==='en'?'':lang+'/';
 const evidence=read(prefix+'verified-behavior.html');
 for(const id of ['current-operating-evidence','contract-accountability','silver-preparation-evidence','administrator-access-evidence'])assert.ok(evidence.includes('id="'+id+'"'),id);
 for(const term of ['created_by','activated_by','activation_id','configured_by','24','48','72'])assert.ok(evidence.includes(term),term);
 assert.ok(evidence.includes('user-guide.html#contract-decision-trail'));
 assert.ok(!evidence.includes('src="'+(lang==='en'?'':'../')+'prepare-silver.png"'));
 assert.ok(evidence.includes('13-silver-data.'+lang+'.jpg'));
 const guide=read(prefix+'user-guide.html');assert.ok(!guide.includes('11-run-silver.'+lang+'.jpg'));assert.ok(guide.includes('id="clean-standardize-normalize"'));
 const index=JSON.parse(read(lang==='en'?'faq-index.json':`faq-index-${lang}.json`));const reject=index.entries.find(e=>e.id==='faq-what-happens-when-records-fail-validation');assert.ok(reject);assert.ok(!/explicit retry|réessai explicite|إعادة المحاولة صراحة/.test(reject.answer));
});
test('English public product descriptions have no legacy missing-key retry or Gold-only consumer policy',()=>{
 for(const file of ['verified-behavior.html','user-guide.html','faq.html','about.html','llms.txt']){
 const html=read(file);assert.doesNotMatch(html,/Without an active business contract, missing primary keys block|missing primary keys require an explicit retry|Missing primary keys without an active contract require an explicit retry|consumers use authorized Gold datasets|Not a replacement for/);
 }
});
