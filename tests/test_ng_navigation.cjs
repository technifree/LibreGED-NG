'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
function section(start,end){const first=app.indexOf(start),last=app.indexOf(end,first+start.length);assert.ok(first>=0&&last>first);return app.slice(first,last);}

class FakeNode{
  constructor(path,kind='tree-row'){
    this.dataset={path};this.classes=new Set([kind]);
    this.classList={add:name=>this.classes.add(name),contains:name=>this.classes.has(name)};
    this.scrolled=false;
  }
  scrollIntoView(){this.scrolled=true;}
}
function prepare({folder='Famille/2023',file='Famille/2023/certificat.pdf',search=true,permissions=true}={}){
  const query={search:{value:'Certificat + toto + 2023'},'tag-filter':{value:'scolarité'}};
  const treeFolder=new FakeNode(folder);
  const treeFile=new FakeNode(file);
  const card=new FakeNode(file,'file-card');
  const state={search,searchCount:2,searchSeq:15,navigationSeq:0,lang:'fr',tagStats:[1],opened:new Set()};
  const calls=[];let lastError='';
  const context={state,document:{
    querySelectorAll:selector=>selector.startsWith('#tree')?[treeFolder,treeFile,card]:[],
  },$:id=>query[id],parentOf:p=>p.split('/').slice(0,-1).join('/'),
  api:async route=>{calls.push(route);if(!permissions)return {items:[]};return {items:[{path:file,name:'certificat.pdf',folder:false},{path:folder+'/autre.pdf',name:'autre.pdf',folder:false}]};},
  renderTagCloud:()=>{calls.push('tags');},join:(a,b)=>a?a+'/'+b:b,
  refreshTree:async()=>{
    calls.push('refresh');assert.equal(state.search,false);
    for(const ancestor of ['Famille','Famille/2023'].filter(a=>folder.startsWith(a)))assert.ok(state.opened.has(ancestor),'le parent '+ancestor+' doit être développé');
  },
  selectItem:async item=>{calls.push('select:'+item.path);assert.equal(item.folder,true);},
  t:()=> 'Documents',setStatus:x=>calls.push('status:'+x),toast:e=>{lastError=e;},
  };
  vm.runInNewContext(section('function folderAncestorPaths(', 'function showContextMenu(')+'\nthis.openFolder=openFolderInTree;this.reveal=showContainingFolder;this.ancestors=folderAncestorPaths;',context);
  return {context,state,calls,query,treeFolder,treeFile,card,getError:()=>lastError};
}

test('Ouvrir le dossier du résultat déplie tous ses parents et repère le fichier',async()=>{
  const {context,state,calls,query,treeFolder,treeFile,card}=prepare();
  await context.reveal({path:'Famille/2023/certificat.pdf',folder:false});
  assert.equal(query.search.value,'');assert.equal(query['tag-filter'].value,'');
  assert.equal(state.searchSeq,16);assert.equal(state.search,false);
  assert.deepEqual(calls.slice(0,4),['list?path=Famille%2F2023','tags','refresh','select:Famille/2023']);
  assert.ok(card.classes.has('located-item'));
  assert.ok(treeFile.classes.has('located-item'));
  assert.ok(treeFolder.scrolled);assert.ok(card.scrolled);
});

test('Navigation directe vers un dossier du fil d’Ariane déplie la hiérarchie et y défile',async()=>{
  const {context,state,calls,treeFolder,treeFile}=prepare();
  await context.openFolder('Famille/2023');
  assert.ok(state.opened.has('Famille'));assert.ok(state.opened.has('Famille/2023'));
  assert.ok(treeFolder.scrolled);
  assert.ok(!treeFile.classes.has('located-item'));
  assert.deepEqual(calls.slice(0,4),['list?path=Famille%2F2023','tags','refresh','select:Famille/2023']);
});

test('Une navigation refusée par le serveur conserve la recherche et ne divulgue rien',async()=>{
  const {context,state,query,calls,getError}=prepare({permissions:false});
  await context.reveal({path:'Famille/2023/certificat.pdf',folder:false});
  assert.equal(state.search,true);assert.equal(query.search.value,'Certificat + toto + 2023');
  assert.equal(calls.length,1);assert.match(getError(),/plus accessible/);
});

test('Calcul des ancêtres de dossiers sans inclure les frères ni dupliquer le dossier',()=>{
  const {context}=prepare();
  assert.deepEqual(Array.from(context.ancestors('15-SCOLAIRE/15.3-LORIS/ETUDE SUP/BEAUX ARTS')),
    ['15-SCOLAIRE','15-SCOLAIRE/15.3-LORIS','15-SCOLAIRE/15.3-LORIS/ETUDE SUP','15-SCOLAIRE/15.3-LORIS/ETUDE SUP/BEAUX ARTS']);
  assert.deepEqual(Array.from(context.ancestors('')),[]);
});

test('Le fil d’Ariane lance la navigation commune et prend en charge le clavier',()=>{
  const crumbs=section('function addCrumb(', 'function setCrumbs(');
  assert.match(crumbs,/openFolderInTree\(path\)/);
  assert.match(crumbs,/keydown/);
  assert.doesNotMatch(crumbs,/refreshTree\(/);
});

test('Chaque résultat possède un bouton « dossier » en plus du clic droit',()=>{
  const results=section('async function performSearch(', 'function watchIndex(');
  assert.match(results,/search-open-folder/);
  assert.match(results,/showContainingFolder\(\{\.\.\.item,folder:false\}\)/);
  assert.match(results,/event\.stopPropagation\(\)/);
  assert.match(results,/row\.addEventListener\('contextmenu'/);
  const contextMenu=section('function showContextMenu(', 'async function showFolderAccess(');
  assert.match(contextMenu,/Afficher le dossier contenant/);
  assert.match(contextMenu,/if\(!item\.folder\)action/);
  assert.match(contextMenu,/if\(admin\)/);
  assert.match(contextMenu,/if\(contributor\|\|admin\)/);
  assert.match(contextMenu,/Copier le chemin/);
});

test('Une recherche lancée pendant une navigation annule la sélection obsolète',async()=>{
  const {context,state,calls}=prepare();
  context.refreshTree=async()=>{calls.push('refresh');state.search=true;state.navigationSeq++;};
  await context.openFolder('Famille/2023');
  assert.ok(calls.includes('refresh'));
  assert.ok(!calls.some(call=>call.startsWith('select:')));
});

test('Après un dépôt, la navigation préserve les autres branches déjà déployées',async()=>{
  const {context,state}=prepare({search:false});
  state.opened.add('Autres/Photos');
  await context.openFolder('Famille/2023','Famille/2023/certificat.pdf',{preserveOpened:true});
  assert.ok(state.opened.has('Autres/Photos'));
  assert.ok(state.opened.has('Famille/2023'));
});

test('Une navigation ordinaire ne conserve pas systématiquement les branches hors contexte',async()=>{
  const {context,state}=prepare({search:false});
  state.opened.add('Autres/Photos');
  await context.openFolder('Famille/2023');
  assert.ok(!state.opened.has('Autres/Photos'));
});
