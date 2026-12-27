'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const a=source.indexOf('async function newFolder(');
const b=source.indexOf('const folderColorChoices',a);
assert.ok(a>=0&&b>a);
const snippet=source.slice(a,b);
function setup({selected={folder:true,path:'19-TRESOR_PUBLIC/19.2-IMPOTS REVENU'},name='2026',contributor=false,failure=null}={}){
  const calls=[];
  const state={selected,user:{admin:!contributor,role:contributor?'contributor':'admin'},opened:new Set(['Divers'])};
  const context={state,askModal:async(title,detail)=>{calls.push('modal:'+detail);return name;},
    parentOf:path=>path.includes('/')?path.slice(0,path.lastIndexOf('/')):'',
    api:async (route,init)=>{
      calls.push('api:'+route+':'+JSON.stringify(init.json));
      if(failure)throw Error(failure);
      return {item:{path:(init.json.parent?init.json.parent+'/':'')+init.json.name,folder:true,name:init.json.name}};
    },
    runAction:async (_key,_title,_detail,fn)=>fn(),
    openFolderInTree:async(folder,highlight,options)=>{
      calls.push('open:'+folder);
      assert.equal(highlight,'');assert.equal(options.preserveOpened,true);
    },
    toast:(message,red)=>calls.push('toast:'+message+(red?':error':'')),
    setStatus:(message,red)=>calls.push('status:'+message+(red?':error':'')),
  };
  vm.runInNewContext(snippet+'\nthis.newFolder=newFolder',context);
  return {calls,state,invoke:()=>context.newFolder()};
}
test('Créer dans le dossier sélectionné et l’ouvrir immédiatement',async()=>{
  const x=setup();await x.invoke();
  assert.ok(x.calls.some(c=>c.includes('api:mkdir:{"parent":"19-TRESOR_PUBLIC/19.2-IMPOTS REVENU","name":"2026"}')));
  assert.ok(x.calls.includes('open:19-TRESOR_PUBLIC/19.2-IMPOTS REVENU/2026'));
  assert.ok(x.calls.some(c=>c.startsWith('status:Dossier créé')));
  assert.ok(!x.calls.some(c=>c.includes('refreshTree')));
});
test('Créer à côté du fichier sélectionné, pas dedans ou à la racine',async()=>{
  const x=setup({selected:{folder:false,path:'Famille/Contrats/test.pdf'},name:'Archives'});await x.invoke();
  assert.ok(x.calls.some(c=>c.includes('"parent":"Famille/Contrats"')));
  assert.ok(x.calls.includes('open:Famille/Contrats/Archives'));
});
test('Un Contributeur peut créer dans un dossier autorisé',async()=>{
  const x=setup({contributor:true});await x.invoke();
  assert.ok(x.calls.includes('open:19-TRESOR_PUBLIC/19.2-IMPOTS REVENU/2026'));
});
test('Refus SMB: message d’erreur persistant et aucune fausse confirmation',async()=>{
  const x=setup({failure:'Le stockage refuse la création de sous-dossiers ici.'});await x.invoke();
  assert.ok(x.calls.some(c=>c.startsWith('status:Création du dossier impossible')&&c.endsWith(':error')));
  assert.ok(x.calls.some(c=>c.startsWith('toast:Création du dossier impossible')&&c.endsWith(':error')));
  assert.ok(!x.calls.some(c=>c.startsWith('open:')));
  assert.ok(!x.calls.some(c=>c.startsWith('status:Dossier créé')));
});
test('Annulation: aucune requête envoyée',async()=>{
  const x=setup({name:null});await x.invoke();assert.ok(!x.calls.some(c=>c.startsWith('api:')));
});
