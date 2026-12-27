'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
function section(start,end){const first=app.indexOf(start),last=app.indexOf(end,first+start.length);assert.ok(first>=0&&last>first);return app.slice(first,last);}

const sync=section('async function synchronizeIndexedView','function watchIndex');
const watch=section('function watchIndex','function askModal');
const manual=section('async function refreshIndex','async function showTrash');
function fakeElement(path){return {dataset:{path},classList:{add(x){this.added=x;}},scrollTop:0};}
function mkSync({selected={path:'Compta/2026/facture.pdf',folder:false,size:12,modified:33},search=false,updated=null,selectedItem=true}={}){
 const requests=[];const tree=fakeElement('tree');tree.scrollTop=137;
 const input={value:search?'facture + 2026':''};
 const tag={value:search?'compta':''};
 const located=fakeElement('Compta/2026/facture.pdf');
 const row=fakeElement('Compta/2026/facture.pdf');
 const state={search,selected,previewSeq:20,navigationSeq:1,lang:'fr',mainTab:'preview',opened:new Set(['','Compta','Compta/2026']),cache:new Map()};
 const context={state,document:{querySelectorAll:s=>s.includes('located-item')?[located]:[row]},$:id=>id==='tree'?tree:id==='search'?input:tag,
   refreshTags:async()=>requests.push('tags'),
   refreshTree:async()=>requests.push('tree'),
   performSearch:async()=>requests.push('search'),
   requestList:async folder=>{requests.push('list:'+folder);return updated===null?[selectedItem?selected:null].filter(Boolean):[updated].filter(Boolean);},
   parentOf:path=>path.split('/').slice(0,-1).join('/'),
   resetPreviewAfterSearch:()=>{requests.push('resetPreview');state.selected=null;state.previewSeq++;},
   setCrumbs:path=>requests.push('crumb:'+path),
   toast:m=>requests.push('toast:'+m),
   selectItem:async item=>{requests.push('select:'+item.path);state.selected=item;state.previewSeq++;},
   previewFolder:async()=>requests.push('previewFolder'),
   console:{warn:()=>{}},
 };
 vm.runInNewContext(sync+'\nthis.sync=synchronizeIndexedView;',context);
 return {context,state,requests,tree,input,tag,row};
}

test('Fin d’indexation conserve dossier, branches, fichier sélectionné, scroll et repérage',async()=>{
 const {context,state,tree,requests,row}=mkSync();
 await context.sync();
 assert.deepEqual(requests,['tags','tree','list:Compta/2026']);
 assert.equal(state.selected.path,'Compta/2026/facture.pdf');
 assert.deepEqual([...state.opened],['','Compta','Compta/2026']);
 assert.equal(tree.scrollTop,137);
 assert.equal(row.classList.added,'located-item');
});

test('Fin d’indexation conserve recherche et filtre, puis actualise les résultats',async()=>{
 const {context,state,input,tag,requests}=mkSync({search:true});
 await context.sync();
 assert.equal(state.search,true);
 assert.equal(input.value,'facture + 2026');
 assert.equal(tag.value,'compta');
 assert.deepEqual(requests,['tags','search','list:Compta/2026']);
});

test('Le document changé est rechargé pour éviter un ancien aperçu',async()=>{
 const updated={path:'Compta/2026/facture.pdf',folder:false,size:18,modified:34};
 const {context,state,requests}=mkSync({updated});
 await context.sync();
 assert.equal(state.selected.size,18);
 assert.ok(requests.includes('select:Compta/2026/facture.pdf'));
 assert.ok(!requests.includes('resetPreview'));
});

test('Un document réellement disparu n’est pas laissé dans l’aperçu',async()=>{
 const {context,state,requests}=mkSync({selectedItem:false});
 await context.sync();
 assert.equal(state.selected,null);
 assert.ok(requests.includes('resetPreview'));
 assert.ok(requests.some(x=>x.startsWith('toast:')));
});

test('La commande explicite Réindexer n’appelle pas la RAZ',async()=>{
 const state={indexSyncPending:false};const calls=[];
 const context={state,activeProgress:new Map(),beginProgress:()=>({finish:()=>calls.push('finish')}),api:async route=>{calls.push(route);return {started:true};},toast:m=>calls.push(m)};
 vm.runInNewContext(manual+'\nthis.reindex=refreshIndex;',context);
 await context.reindex();
 assert.equal(state.indexSyncPending,true);
 assert.ok(calls.includes('reindex'));
 assert.ok(calls.some(c=>c.includes('dossier reste ouvert')));
});

test('Le suivi d’indexation ne remet pas la vue à zéro au démarrage ou à la fin',async()=>{
 const jobs=[{running:true,phase:'processing',count:2,done:1,message:'Indexation'},{running:false,phase:'done',count:2,done:2,message:'Terminé',errors:0}];
 const calls=[];
 const state={jobTimer:null,jobPolling:false,indexSyncPending:false,lastIndexedCount:0,wasIndexing:false,lang:'fr'};
 const elements={'index-status':{textContent:''},'state-dot':{classList:{toggle:()=>{}}}};
 const context={state,$:id=>elements[id],api:async()=>({job:jobs.shift()||{running:false,done:2,count:2,message:'Terminé',errors:0}}),
   activeProgress:{get:()=>null},beginProgress:()=>({update:()=>calls.push('progress'),finish:()=>calls.push('done')}),
   synchronizeIndexedView:async()=>calls.push('sync'),setInterval:f=>{context.poll=f;return 101;},clearInterval:()=>{},console};
 vm.runInNewContext(watch+'\nthis.watch=watchIndex;',context);
 context.watch();
 await new Promise(resolve=>setImmediate(resolve));
 assert.ok(calls.includes('progress'));
 assert.ok(!calls.includes('sync'));
 await context.poll();
 assert.equal(calls.filter(x=>x==='sync').length,1);
 assert.equal(state.wasIndexing,false);
});
