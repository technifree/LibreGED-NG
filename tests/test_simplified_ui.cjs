'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
const js=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');

test('la surface visuelle conserve trois points d’entrée et tous les délégués existants',()=>{
 for(const id of ['btn-global-menu','btn-add','btn-more','toolbar-menu','file-context-menu','btn-toggle-tags'])assert.match(html,new RegExp('id="'+id+'"'));
 for(const id of ['btn-create','btn-import','btn-folder-import','btn-scan','btn-reindex','btn-reset-view','btn-stats','btn-trash','btn-logs','btn-options','btn-accounts','btn-info','btn-info-library','btn-copy','btn-rename','btn-move','btn-delete','btn-folder-color','btn-print','btn-download'])assert.match(html,new RegExp('id="'+id+'"'),id);
 assert.match(html,/class="command-delegates"/);
 assert.match(css,/\.command-delegates\{display:none!important\}/);
 assert.match(js,/function showToolbarMenu\(kind,button\)/);
});
test('l’ajout regroupe création, importation de fichiers et dossier, numérisation',()=>{
 const body=js.split('function showToolbarMenu(kind,button){')[1].split('function initializeTagPanel(){')[0];
 for(const id of ['btn-create','btn-import','btn-folder-import','btn-scan'])assert.ok(body.includes("'"+id+"'"),id);
 assert.match(body,/if\(!\(admin\|\|state\.user\.role==='contributor'\)\)return/);
});
test('Rafraîchir est direct et Réindexer reste dans le menu général',()=>{
 const body=js.split('function showToolbarMenu(kind,button){')[1].split('function initializeTagPanel(){')[0];
 for(const id of ['btn-reindex','btn-stats','btn-trash','btn-logs','btn-options','btn-info','btn-accounts'])assert.ok(body.includes("'"+id+"'"),id);
 assert.ok(!body.includes("'btn-reset-view'"),'Rafraîchir ne doit pas être dupliqué dans le menu');
 assert.match(html,/<div class="top-actions">[\s\S]*?id="btn-reset-view"/);
 assert.match(body,/if\(admin\)\{/);
 assert.match(js,/\$\('btn-reset-view'\)\.addEventListener\('click',[\s\S]*?resetWorkspaceView/);
 assert.match(js,/\$\('btn-reindex'\)\.addEventListener\('click',refreshIndex\)/);
});
test('actions adaptées au type documentaire et aux permissions',()=>{
 const body=js.split('function showContextMenu(x,y,item=state.selected){')[1].split('async function showFolderAccess')[0];
 for(const label of ['Copier le chemin','Afficher le dossier contenant','Ouvrir pour impression','Télécharger','Renommer','Déplacer','Couleur du dossier','Gérer les accès','Mettre à la corbeille','Importer des fichiers ici','Créer un sous-dossier'])assert.ok(body.includes(label),label);
 assert.match(body,/if\(!item\.folder\)/);
 assert.match(body,/if\(admin\)/);
 assert.match(body,/if\(contributor\|\|admin\)/);
 assert.match(body,/download\.href='\/api\/file\?path=/);
});
test('volet tags ouvert par défaut, repliable et animation suspendue lorsque masquée',()=>{
 assert.match(html,/class="tag-cloud-panel"/);
 assert.match(js,/libreged-ng-tags-restored-v0152/);
 assert.match(js,/function initializeTagPanel\(\)/);
 assert.match(js,/tagSphere\.destroy\(\)/);
 assert.match(js,/if\(\$\('tag-cloud-panel'\)\?\.classList\.contains\('tags-collapsed'\)\)return;/);
 assert.match(css,/\.tag-cloud-panel\.tags-collapsed \.tag-cloud/);
});
