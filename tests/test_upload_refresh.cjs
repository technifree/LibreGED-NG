'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const snippet=app.slice(app.indexOf('async function uploadFiles('),app.indexOf('async function refreshIndex('));
assert.ok(snippet.includes('async function uploadFiles('));

async function scenario({files=[{name:'test.pdf',size:10}],folder='Famille/2023',preservePath=false,search=false,contributor=false,failNames=[]}={}){
  const commands=[];
  const state={user:{admin:!contributor,role:contributor?'contributor':'admin'},opened:new Set(['Autre/dossier','Famille']),search};
  const context={state,commands,busyActions:new Set(),
    beginProgress:()=>({update:()=>{},finish:(success)=>commands.push('finish:'+success)}),
    setStatus:s=>commands.push('status:'+s),
    prettySize:n=>String(n),
    toast:(message,err=false)=>commands.push('toast:'+message+(err?':error':'')),
    uploadRequest:async (file,to)=>{
      commands.push('upload:'+to+'/'+file.name);
      if(failNames.includes(file.name))throw Error('Échec simulé');
      return {item:{path:to+'/'+file.name,folder:false}};
    },
    api:async(action)=>{commands.push('api:'+action);return {};},
    join:(a,b)=>a?a+'/'+b:b,
    parentOf:p=>p.split('/').slice(0,-1).join('/'),
    refreshTree:async()=>commands.push('refreshTree'),
    openFolderInTree:async (to,highlight,options)=>{
      commands.push('openFolder:'+to+':'+highlight);
      assert.equal(options.preserveOpened,true);
    },
  };
  vm.runInNewContext(snippet+'\nthis.uploadFiles=uploadFiles;',context);
  await context.uploadFiles(files,folder,preservePath);
  return {commands,state};
}

test('dépôt sur un dossier: montrer immédiatement le document via la navigation et conserver les dossiers ouverts',async()=>{
  const {commands,state}=await scenario();
  assert.ok(commands.includes('upload:Famille/2023/test.pdf'));
  assert.ok(commands.includes('openFolder:Famille/2023:Famille/2023/test.pdf'));
  assert.ok(!commands.includes('refreshTree'),'le simple rechargement ne permettait pas de montrer le dossier cible');
  assert.ok(state.opened.has('Autre/dossier'));
  assert.ok(commands.indexOf('openFolder:Famille/2023:Famille/2023/test.pdf')>commands.indexOf('api:reindex'));
});

test('dépôt pendant une recherche: naviguer vers le répertoire plutôt que relancer un filtre encore non indexé',async()=>{
  const {commands}=await scenario({search:true,folder:'Documents/2023'});
  assert.ok(commands.includes('openFolder:Documents/2023:Documents/2023/test.pdf'));
});

test('plusieurs fichiers: sélectionner le dernier succès et mentionner les erreurs partielles',async()=>{
  const {commands}=await scenario({files:[{name:'ok.pdf',size:3},{name:'ko.pdf',size:4},{name:'second.pdf',size:5}],failNames:['ko.pdf']});
  assert.ok(commands.includes('openFolder:Famille/2023:Famille/2023/second.pdf'));
  assert.ok(commands.includes('finish:false'));
  assert.ok(commands.some(c=>c.includes('ko.pdf : Échec simulé:error')));
});

test('compte contributeur: dépôt possible et même navigation immédiate, sans réindexation admin',async()=>{
  const {commands}=await scenario({contributor:true});
  assert.ok(commands.includes('openFolder:Famille/2023:Famille/2023/test.pdf'));
  assert.ok(!commands.includes('api:reindex'));
});

test('import de dossier: destination calculée depuis le chemin du fichier, pas seulement le dossier initial',async()=>{
  const {commands}=await scenario({folder:'Famille',preservePath:true,files:[{name:'scan.pdf',size:5,webkitRelativePath:'2023/Etudes/scan.pdf'}]});
  assert.deepEqual(commands.filter(c=>c.startsWith('api:mkdir')).length,2);
  assert.ok(commands.includes('upload:Famille/2023/Etudes/scan.pdf'));
  assert.ok(commands.includes('openFolder:Famille/2023/Etudes:Famille/2023/Etudes/scan.pdf'));
});

test('tout échoue: ne pas tenter de repérer un document inexistant',async()=>{
  const {commands}=await scenario({failNames:['test.pdf']});
  assert.ok(commands.includes('refreshTree'));
  assert.ok(!commands.some(c=>c.startsWith('openFolder:')));
});
