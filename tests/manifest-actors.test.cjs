const fs=require('node:fs'),assert=require('node:assert/strict'),test=require('node:test'),path=require('node:path'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..');
for(const file of ['user-guide.html','fr/user-guide.html','ar/user-guide.html'])test(`${file}: contract authorship and activation travel unchanged from Silver to Gold`,()=>{
 const html=fs.readFileSync(path.join(root,file),'utf8');
 const extract=id=>{const m=html.match(new RegExp('<pre id="'+id+'"[^>]*><code>([\\s\\S]*?)<\\/code><\\/pre>'));assert.ok(m,id);return JSON.parse(m[1].replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&'));};
 const silver=extract('silver-contract-audit'),gold=extract('gold-contract-audit'),audit=silver.provenance.business_contract;
 assert.deepEqual(gold.business_contract,audit);
 for(const field of ['created_by','created_at','activated_by','activated_at','activation_id','sha256'])assert.ok(audit[field],field);
 assert.notEqual(audit.created_by,audit.activated_by);assert.equal(audit.contract.version,2);
 assert.equal(audit.sha256,crypto.createHash('sha256').update(JSON.stringify(audit.contract)).digest('hex'));
 assert.equal(silver.provenance.standardization.configured_by,'cleaning-admin-demo');
 assert.ok(silver.provenance.standardization.configured_at);assert.ok(gold.publication_actor);
 assert.ok(html.includes('href="#contract-decision-trail"'));
});
