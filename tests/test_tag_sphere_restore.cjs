'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
const script=source.split('function initializeTagPanel(){')[1].split('/** Tous les ancêtres')[0];
function executeWith(stored, layout='list'){
  const values=new Map(Object.entries(stored));
  const store={getItem:k=>values.has(k)?values.get(k):null,setItem:(k,v)=>values.set(k,String(v))};
  const classes=new Set(stored['libreged-ng-tags-expanded']==='0'?['tags-collapsed']:[]);
  const attrs={};let handler;
  const panel={classList:{toggle:(name,on)=>on?classes.add(name):classes.delete(name),contains:name=>classes.has(name)}};
  const button={setAttribute:(k,v)=>attrs[k]=v,getAttribute:k=>attrs[k],addEventListener:(name,fn)=>{if(name==='click')handler=fn;},title:''};
  const valuesObj={uiPrefs:{tagLayout:layout},tagCloudMode:layout,localStorage:store,
    tagSphere:null,state:{tagStats:[{tag:'Factures',count:3}]},saveUIPreferences:()=>{},renderTagCloud:()=>{valuesObj.rendered=(valuesObj.rendered||0)+1;},
    $:id=>id==='tag-cloud-panel'?panel:button};
  vm.createContext(valuesObj);
  vm.runInContext('function initializeTagPanel(){'+script,valuesObj);
  vm.runInContext('initializeTagPanel()',valuesObj);
  return {values,classes,attrs,button,click:()=>handler(),context:valuesObj};
}
test('la sphère est visible au premier affichage même si la v0.1.51 était repliée',()=>{
  assert.match(html,/class="tag-cloud-panel"/);
  const r=executeWith({'libreged-ng-tags-expanded':'0'},'list');
  assert.equal(r.attrs['aria-expanded'],'true');
  assert.ok(!r.classes.has('tags-collapsed'));
  assert.equal(r.context.tagCloudMode,'sphere');
  assert.equal(r.context.uiPrefs.tagLayout,'sphere');
  assert.equal(r.context.rendered,1);
  assert.equal(r.values.get('libreged-ng-tags-restored-v0152'),'1');
  assert.equal(r.values.get('libreged-ng-tags-expanded'),'1');
});
test('les préférences explicites sont conservées après le premier rétablissement',()=>{
  const r=executeWith({'libreged-ng-tags-restored-v0152':'1','libreged-ng-tags-expanded':'0'},'list');
  assert.equal(r.attrs['aria-expanded'],'false');
  assert.equal(r.context.tagCloudMode,'list');
  assert.ok(r.classes.has('tags-collapsed'));
  r.click();
  assert.equal(r.attrs['aria-expanded'],'true');
  assert.equal(r.values.get('libreged-ng-tags-expanded'),'1');
});
