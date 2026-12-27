const fs=require('node:fs'),assert=require('node:assert/strict'),test=require('node:test');
const path=require('node:path'),root=path.resolve(__dirname,'..');
for(const [lang,file] of [['en','user-guide.html'],['fr','fr/user-guide.html'],['ar','ar/user-guide.html']])test(`${lang}: administrator manifest example is navigable and connects all three layers`,()=>{
 const html=fs.readFileSync(path.join(root,file),'utf8');
 assert.ok(html.includes('href="#read-run-manifests"'));
 const section=html.split('<h2 id="read-run-manifests">')[1]?.split('<h2 ')[0];assert.ok(section);
 for(const token of ['class="manifest-chain"','source_run_id','source_manifest_sha256','source_data_sha256','raw_run_id','failed_rule_ids','source_row_base','publication_actor','dimensional_model.inputs','dir="ltr"'])assert.ok(section.includes(token),token);
 const digests=[...section.split('</figure>')[0].matchAll(/[a-f0-9]{64}/g)].map(m=>m[0]);assert.ok(digests.length===4);assert.equal(digests[0],digests[1]);assert.equal(digests[2],digests[3]);
 const hash=v=>require("node:crypto").createHash("sha256").update(v).digest("hex");assert.equal(digests[0],hash('{"order_id":"ORD-DEMO-01","total":125}\n'));assert.equal(digests[2],hash("order_id,total\nORD-DEMO-01,125.00\n"));
 if(lang==='ar')assert.match(section,/البيانات|المصدر/);
});
