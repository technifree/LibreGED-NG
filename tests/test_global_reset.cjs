'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');

function section(start,end){const first=app.indexOf(start),last=app.indexOf(end,first+start.length);assert.ok(first>=0&&last>first);return app.slice(first,last);}

test('Rafraîchir et Réindexer ont des boutons ronds et des icônes distinctes',()=>{
 assert.match(html,/<button class="icon-btn direct-refresh" id="btn-reset-view"[^>]+Rafraîchir/);
 assert.match(html,/<button class="icon-btn" id="btn-reindex"[^>]+Réindexer/);
 assert.match(html,/<symbol id="i-reindex"/);
 assert.match(html,/<div class="top-actions">[\s\S]*?id="btn-reset-view"/);
 assert.equal((html.match(/id="btn-reset-view"/g)||[]).length,1);
 assert.match(html,/<button class="icon-btn direct-refresh" id="btn-reset-view"[^>]*><svg><use href="#i-refresh"/);
 assert.match(html,/<button class="icon-btn" id="btn-reindex"[^>]*><svg><use href="#i-reindex"/);
 assert.match(app,/\$\('btn-reset-view'\)\.addEventListener\('click',[\s\S]*resetWorkspaceView/);
});

test('Seul Rafraîchir efface recherches, filtres, sélection et prévisualisation',()=>{
 const source=section('async function resetWorkspaceView','function setActions');
 assert.match(source,/clearTimeout\(state\.searchTimer\)/);
 assert.match(source,/\$\('search'\)\.value=''/);
 assert.match(source,/\$\('tag-filter'\)\.value=''/);
 assert.match(source,/state\.opened=new Set\(\[''\]\)/);
 assert.match(source,/resetPreviewAfterSearch\(\)/);
 assert.match(source,/refreshTags\(\)/);
 assert.match(source,/refreshTree\(\{keepSearch:false\}\)/);
});

test('Réindexer conserve la sélection et déclenche une synchronisation sans RAZ',()=>{
 const manual=section('async function refreshIndex','async function showTrash');
 const watcher=section('function watchIndex','function askModal');
 const sync=section('async function synchronizeIndexedView','function watchIndex');
 assert.match(manual,/state\.indexSyncPending=true/);
 assert.match(manual,/api\('reindex'/);
 assert.doesNotMatch(manual,/resetWorkspaceView\(/);
 assert.doesNotMatch(watcher,/resetWorkspaceView\(/);
 assert.match(watcher,/synchronizeIndexedView\(/);
 assert.match(sync,/refreshTags\(\)/);
 assert.match(sync,/refreshTree\(\{keepSearch:false\}\)/);
 assert.doesNotMatch(sync,/state\.opened=new Set/);
 assert.doesNotMatch(sync,/\$\('search'\)\.value=''/);
});

test('Indexation automatique après import reste active sans imposer de RAZ',()=>{
 const upload=section('async function uploadFiles','async function refreshIndex');
 assert.match(upload,/state\.indexSyncPending=true;await api\('reindex'/);
 assert.match(upload,/openFolderInTree\(parentOf\(lastUploaded\.path\),lastUploaded\.path,\{preserveOpened:true\}\)/);
 assert.doesNotMatch(upload,/resetWorkspaceView\(/);
});
