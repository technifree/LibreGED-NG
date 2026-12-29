'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const start=app.indexOf('async function showLegal('),end=app.indexOf('async function restoreMetadata',start);
function mock(lang){
 let body,title,back=0;
 function el(tag,className,text){return {tag,className,textContent:text,children:[],events:{},append(...nodes){this.children.push(...nodes)},setAttribute(){},addEventListener(name,fn){this.events[name]=fn}};}
 const calls=[];
 const context={state:{lang},el,showInfo:()=>back++,contentModal(t,build){title=t;body=el('body');build(body)},api:async route=>{
  calls.push(route);
  if(route==='legal')return {documents:[{id:0,title:'LICENSE'},{id:1,title:'THIRD_PARTY_NOTICES.md'},{id:2,title:'sample/1-LICENSE'}]};
  return {text:route.endsWith('id=0')?'MIT License':route.endsWith('id=1')?'Third-party notes':'<not HTML> notice'};
 }};
 vm.runInNewContext(app.slice(start,end)+'\nthis.view=showLegal;',context);
 return {context,calls,body:()=>body,title:()=>title,back:()=>back};
}
test('MIT license can be read locally in FR and EN',async()=>{
 for(const lang of ['fr','en']){
  const m=mock(lang);await m.context.view(false);
  const [back,select,text]=m.body().children[0].children;
  assert.equal(m.title(),lang==='fr'?'Licence MIT':'MIT license');
  assert.equal(select.hidden,true);assert.equal(text.textContent,'MIT License');
  assert.deepEqual(m.calls,['legal','legal/document?id=0']);back.events.click();assert.equal(m.back(),1);
 }
});
test('third-party notices select actual files and render plain text',async()=>{
 const m=mock('en');await m.context.view(true);
 const [,select,text]=m.body().children[0].children;
 assert.equal(select.hidden,false);assert.equal(select.children.length,2);assert.equal(text.textContent,'Third-party notes');
 select.value='2';select.events.change();await new Promise(resolve=>setImmediate(resolve));
 assert.equal(text.textContent,'<not HTML> notice');assert.equal(m.calls.at(-1),'legal/document?id=2');
});
