const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const code=fs.readFileSync(require('node:path').join(__dirname,'../analytics.js'),'utf8');
function setup(saved=null,host='leantrace.org') {
 const listeners={}, buttons=['accepted','refused'].map(choice=>({dataset:{choice},addEventListener(_,fn){this.click=fn},focus(){}}));
 const nodes=[],scripts=[],data=new Map(saved?[['leantrace-analytics-choice-v1',JSON.stringify({value:saved,at:Date.now()})]]:[]);
 const banner={setAttribute(){},querySelectorAll(){return buttons},querySelector(){return buttons[0]}};
 const settings={addEventListener(_,fn){this.click=fn}};
 const document={cookie:'',activeElement:null,head:{append(x){scripts.push(x)}},body:{append(x){nodes.push(x)}},createElement(tag){return tag==='section'?banner:tag==='button'?settings:{}},querySelector(){return {append(){}}},addEventListener(name,fn){listeners[name]=fn}};
 const window={addEventListener(){}};let reloads=0;
 const location={hostname:host,origin:'https://'+host,pathname:'/contact.html',reload(){reloads++}};
 vm.runInNewContext(code,{window,document,location,localStorage:{getItem:k=>data.get(k)||null,setItem:(k,v)=>data.set(k,v)},Date,JSON,Number});
 return {window,buttons,scripts,banner,settings,success:()=>listeners['leantrace:contact-success'](),reloads:()=>reloads};
}
test('nothing loads before consent or after refusal; contact success remains untracked',()=>{
 const x=setup();x.success();assert.equal(x.scripts.length,0);x.buttons[1].click();x.success();assert.equal(x.scripts.length,0);assert.equal(x.window.dataLayer,undefined);
});
test('acceptance loads once, strips URL details and counts only the success signal',()=>{
 const x=setup();x.buttons[0].click();assert.equal(x.scripts.length,1);
 let commands=x.window.dataLayer.map(x=>Array.from(x));
 assert.equal(commands.filter(x=>x[0]==='event'&&x[1]==='generate_lead').length,0);
 x.success();commands=x.window.dataLayer.map(x=>Array.from(x));
 const lead=commands.find(x=>x[1]==='generate_lead');
 assert.deepEqual(Object.keys(lead[2]).sort(),['form_id','page_location','page_referrer']);
 assert.equal(lead[2].page_location,'https://leantrace.org/contact.html');
 x.buttons[0].click();assert.equal(x.scripts.length,1);
 x.buttons[1].click();assert.equal(x.reloads(),1);const before=x.window.dataLayer.length;x.success();assert.equal(x.window.dataLayer.length,before);
});
test('remembered choices and local previews respect consent',()=>{
 assert.equal(setup('accepted').scripts.length,1);assert.equal(setup('refused').scripts.length,0);
 const x=setup(null,'127.0.0.1');x.buttons[0].click();x.success();assert.equal(x.scripts.length,0);
});
test('every public page includes local consent assets, and contact success follows HTTP acceptance',()=>{
 const root=require('node:path').join(__dirname,'..');
 for(const f of fs.readdirSync(root).filter(f=>f.endsWith('.html'))){const text=fs.readFileSync(root+'/'+f,'utf8');if(text.includes('<footer>')){assert.ok(text.includes('analytics.js?v=2'),f);assert.ok(text.includes('analytics.css?v=1'),f)}}
 const contact=fs.readFileSync(root+'/contact.js','utf8');assert.ok(contact.indexOf('if (!response.ok) throw')<contact.indexOf("dispatchEvent(new Event('leantrace:contact-success'))"));
});
