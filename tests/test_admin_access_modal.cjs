'use strict';
// Test navigateur simulé limité à la modale de droits : admin affiché mais jamais sérialisé.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

class FakeElement {
  constructor(tag,css='',text=''){
    this.tag=tag;this.className=css;this.textContent=text;
    this.children=[];this.listeners={};this.attributes={};this.hidden=false;
  }
  append(...items){this.children.push(...items);}
  addEventListener(name,cb){this.listeners[name]=cb;}
  setAttribute(name,val){this.attributes[name]=val;}
}
function walk(root){return [root,...root.children.flatMap(walk)];}

test('modale des droits : admin est toujours coché et non modifiable, sans modification du payload',async()=>{
  const code=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
  const start=code.indexOf('async function showFolderAccess(');
  const end=code.indexOf('async function showAccounts()',start);
  assert.ok(start>=0&&end>start);
  const saved=[];let modalRoot;
  const ctx={
    state:{user:{username:'admin',admin:true}},
    el:(tag,css='',text='')=>new FakeElement(tag,css,text),
    api:async(route,opts)=>{
      if(route==='users')return {users:[{username:'famille',role:'contributor'}]};
      if(route.startsWith('folder-access?'))return {access:{restricted:true,users:[],inherited_restrictions:[]}};
      if(route==='folder-access'&&opts?.method==='POST'){saved.push(opts.json);return {ok:true};}
      throw Error('Endpoint inattendu : '+route);
    },
    contentModal:(title,fn)=>{assert.equal(title,'Accès au dossier');modalRoot=new FakeElement('div');fn(modalRoot);},
    $:()=>({close:()=>{}}),
    refreshTree:async()=>{},toast:()=>{}
  };
  vm.runInNewContext(code.slice(start,end)+'\nthis.openAccess=showFolderAccess;',ctx);
  await ctx.openAccess({folder:true,path:'00-COMPTA',name:'00-COMPTA'});
  assert.ok(modalRoot);
  const nodes=walk(modalRoot);
  const adminLabel=nodes.find(n=>n.className.includes('access-check-admin'));
  assert.ok(adminLabel,'la ligne admin doit être visible');
  const adminCheckbox=walk(adminLabel).find(n=>n.tag==='input');
  assert.equal(adminCheckbox.checked,true);
  assert.equal(adminCheckbox.disabled,true);
  assert.ok(nodes.some(n=>n.textContent==='Accès permanent'));
  assert.ok(nodes.some(n=>n.textContent.includes('admin dispose toujours d’un accès permanent')));
  const familyCheckbox=nodes.find(n=>n.tag==='input'&&n.value==='famille');
  assert.ok(familyCheckbox);
  familyCheckbox.checked=true;
  const save=nodes.find(n=>n.tag==='button'&&n.textContent==='Enregistrer les droits');
  assert.ok(save?.listeners.click);
  await save.listeners.click();
  assert.equal(saved.length,1);
  assert.equal(saved[0].restricted,true);
  assert.equal(saved[0].path,'00-COMPTA');
  assert.deepEqual([...saved[0].users],['famille']);
  assert.ok(!saved[0].users.includes('admin'),'admin ne doit jamais être écrit dans la liste ACL');
});
