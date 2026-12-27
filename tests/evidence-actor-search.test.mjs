import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import {searchFaq} from '../faq-search.mjs';
for(const [lang,q] of [['en','Who created and activated the contract?'],['fr','Qui a créé et activé le contrat ?'],['ar','من أنشأ العقد ومن فعّله؟']])test(`${lang}: contract responsibility reaches its recorded evidence`,()=>{
 const {entries}=JSON.parse(fs.readFileSync(new URL('../'+(lang==='en'?'faq-index.json':`faq-index-${lang}.json`),import.meta.url),'utf8'));
 const result=searchFaq(q,entries)[0];assert.equal(result?.entry.id,'faq-what-does-the-audit-trail-record');assert.ok(result.entry.answer.includes('created_by'));assert.ok(result.entry.answer.includes('activated_by'));
});
