/** Tests sans dépendances de l'affichage du compteur par dossier. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const elements = new Map();
for (const id of ['file-count', 'library-title', 'search', 'btn-folder-import', 'selection-status']) {
  elements.set(id, {textContent:'',placeholder:'',value:''});
}
const context = vm.createContext({
  document:{getElementById:(id)=>elements.get(id), addEventListener:()=>{}, documentElement:{}},
  localStorage:{getItem:()=>null,setItem:()=>{}},
  setTimeout,clearTimeout,setInterval,clearInterval,
  console,
});
const src = fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
vm.runInContext(src,context,{filename:'app.js'});
const run=(src)=>vm.runInContext(src,context);
const deferred=()=>{let resolve,reject;const promise=new Promise((res,rej)=>{resolve=res;reject=rej;});return {promise,resolve,reject};};

(async()=>{
  assert.equal(run('formatFolderCount([])'), '0 dossiers · 0 fichiers');
  assert.equal(run("formatFolderCount([{folder:true},{folder:false},{folder:false}])"),'1 dossier · 2 fichiers');
  run("state.lang='en'");
  assert.equal(run("formatFolderCount([{folder:true},{folder:false}])"),'1 folder · 1 file');
  run("state.lang='fr'");
  const filesByPath={
    '':[ {folder:true,name:'A',path:'A'},{folder:true,name:'B',path:'B'},{folder:false,path:'document.pdf'}],
    A:[{folder:true,name:'Sous-dossier',path:'A/Sous-dossier'},{folder:false,name:'test.txt',path:'A/test.txt'}],
    B:[{folder:false,name:'unique.pdf',path:'B/unique.pdf'}]
  };
  context.listCall=async (p)=>({items:filesByPath[p]});
  run("api=async url=>listCall(decodeURIComponent(url.slice('list?path='.length)))");
  run("state.selected=null");
  await run('updateFolderCount()');
  assert.equal(elements.get('file-count').textContent,'2 dossiers · 1 fichier');
  run("state.selected={folder:true,path:'A'}");
  await run('updateFolderCount()');
  assert.equal(elements.get('file-count').textContent,'1 dossier · 1 fichier');
  run("state.selected={folder:false,path:'B/unique.pdf'}");
  await run('updateFolderCount()');
  assert.equal(elements.get('file-count').textContent,'0 dossiers · 1 fichier');

  // Un clic rapide A -> B ne doit pas afficher les anciens chiffres de A.
  const old=deferred();const next=deferred();
  context.listCall=(p)=>p==='A'?old.promise:next.promise;
  run('state.cache.clear(); state.selected={folder:true,path:"A"}');
  const oldCount=run('updateFolderCount()');
  run('state.selected={folder:true,path:"B"}');
  const nextCount=run('updateFolderCount()');
  next.resolve({items:[{folder:true},{folder:true},{folder:false}]});
  await nextCount;
  assert.equal(elements.get('file-count').textContent,'2 dossiers · 1 fichier');
  old.resolve({items:[{folder:false},{folder:false},{folder:false}]});
  await oldCount;
  assert.equal(elements.get('file-count').textContent,'2 dossiers · 1 fichier');

  // En mode recherche, ne jamais remplacer « N résultats » par un comptage local.
  run('state.search=true');
  elements.get('file-count').textContent='4 résultats';
  await run("updateFolderCount('B')");
  assert.equal(elements.get('file-count').textContent,'4 résultats');
  run('state.search=false');
  console.log('6 scénarios JavaScript de comptage : OK');
})().catch(err=>{console.error(err);process.exitCode=1;});
