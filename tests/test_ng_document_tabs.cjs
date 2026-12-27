'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');

test('trois onglets dans une seule barre au-dessus des panneaux',()=>{
 for(const name of ['preview','details','metadata']){
  assert.match(html,new RegExp('id="tab-'+name+'"'));
  assert.match(html,new RegExp('aria-labelledby="tab-'+name+'"'));
 }
 assert.equal((html.match(/class="document-tabs"/g)||[]).length,1);
 assert.equal((html.match(/id="metadata" role="tabpanel"/g)||[]).length,1);
 assert.doesNotMatch(html,/id="btn-toggle-meta"/);
 assert.doesNotMatch(html,/class="meta-header"/);
 assert.ok(html.indexOf('id="tab-metadata"')<html.indexOf('id="metadata"'));
});
test('la sélection d\'onglet synchronise ARIA et masque les autres panneaux',()=>{
 const start=app.indexOf('function setDocumentTab(tab){'),end=app.indexOf('function wireTabs(',start);
 assert.ok(start>=0&&end>start);
 const ids=['preview','details','metadata'];
 const dom={};
 for(const name of ids){
  dom['tab-'+name]={classList:{toggle:(k,v)=>{dom['tab-'+name].active=v}},setAttribute:(k,v)=>{dom['tab-'+name][k]=v}};
  dom[name==='metadata'?'metadata':name+'-stage']={hidden:name!=='preview'};
 }
 let detail=0,hiddenTags=0;
 const state={mainTab:'preview'};
 const ctx={state,$:id=>dom[id],renderFileDetails:()=>detail++,hideTagSuggestions:()=>hiddenTags++};
 vm.runInNewContext(app.slice(start,end)+';this.openTab=setDocumentTab;',ctx);
 for(const name of ids){
  ctx.openTab(name);
  assert.equal(state.mainTab,name);
  for(const entry of ids){
   assert.equal(dom['tab-'+entry].active,entry===name);
   assert.equal(dom['tab-'+entry]['aria-selected'],String(entry===name));
   assert.equal(dom[entry==='metadata'?'metadata':entry+'-stage'].hidden,entry!==name);
  }
 }
 assert.equal(detail,1);
 assert.equal(hiddenTags,2);
});
test('l\'onglet métadonnées s\'étend dans la zone principale et respecte les petites fenêtres',()=>{
 assert.match(css,/\.main > #metadata\s*\{/);
 assert.match(css,/flex:1 1 auto/);
 assert.match(css,/\.main > #metadata\[hidden\]/);
 assert.match(css,/@media \(max-width:820px\)/);
 assert.match(css,/prefers-reduced-motion:reduce/);
});
