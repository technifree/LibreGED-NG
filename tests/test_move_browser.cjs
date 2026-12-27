'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const src=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');
const start=src.indexOf('function moveTargetProblem('),end=src.indexOf('function moveSelected()',start);
assert.ok(start>0&&end>start);
const {moveTargetProblem}=(()=>{const ctx={parentOf:p=>p.includes('/')?p.slice(0,p.lastIndexOf('/')):''};vm.runInNewContext(src.slice(start,end)+';this.fn=moveTargetProblem',ctx);return {moveTargetProblem:ctx.fn};})();
test('la destination ne peut pas être le dossier d’origine',()=>{
 assert.match(moveTargetProblem({name:'facture.pdf',path:'Compta/2026/facture.pdf',folder:false},'Compta/2026'),/déjà/);
 assert.equal(moveTargetProblem({name:'facture.pdf',path:'Compta/2026/facture.pdf',folder:false},'Archives'),'');
 assert.equal(moveTargetProblem({name:'facture.pdf',path:'facture.pdf',folder:false},'Archives'),'');
});
test('le déplacement de dossier refuse le dossier source et ses descendants',()=>{
 const item={name:'2026',path:'Compta/2026',folder:true};
 for(const forbidden of ['Compta/2026','Compta/2026/Sous-dossier','Compta/2026/Sous-dossier/Autre'])
  assert.match(moveTargetProblem(item,forbidden),/Impossible/);
 assert.equal(moveTargetProblem(item,'Compta/20260'),'');
 assert.equal(moveTargetProblem(item,'Archives'),'');
});
test('la destination est choisie par une arborescence et non saisie au clavier',()=>{
 const block=src.slice(src.indexOf('function moveSelected(){'),src.indexOf('async function doMove(',src.indexOf('function moveSelected(){')));
 assert.match(block,/contentModal\('Déplacer un élément'/);
 assert.match(block,/move-tree-browser/);
 assert.match(block,/api\('list\?path='/);
 assert.match(block,/folderAncestorPaths\(origin\)/);
 assert.match(block,/Déplacer ici/);
 assert.match(block,/confirm\.disabled=busy\|\|!!problem/);
 assert.match(block,/doMove\(item\.path,join\(destination,item\.name\)\)/);
 assert.doesNotMatch(block,/askModal\(/);
 assert.match(css,/\.move-tree-entry\.selected/);
 assert.match(css,/\.move-tree-entry:disabled/);
});
