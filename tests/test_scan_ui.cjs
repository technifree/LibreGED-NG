'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const styles=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');
const start=app.indexOf('async function showScanDialog()');
const end=app.indexOf('// Stable theme keys in localStorage;',start);
const dialog=app.slice(start,end);
test('numérisation : choix de dossier avec navigation API sur dossiers visibles',()=>{
 assert.match(dialog,/api\('list\?path='/);
 assert.match(dialog,/\.filter\(item=>item\.folder\)/);
 assert.match(dialog,/scanTargetFolder=browsePath/);
 assert.match(dialog,/scanTargetFolder\|\|'Documents'/);
 assert.match(styles,/\.scan-folder-picker/);
});
test('numérisation : ADF multipage et options explicites côté client',()=>{
 for(const name of ['pages:count','source:source.value','mode:color.value','output:format.value','resolution:Number(resolution.value)','folder,device:selector.value'])assert.ok(dialog.includes(name),name);
 assert.match(dialog,/count>1&&\(source.value!=='adf'\|\|format.value!=='pdf'\)/);
 assert.match(dialog,/\['gray'/);
 assert.match(dialog,/\['flatbed'/);
 assert.match(dialog,/\[600,'600 dpi'\]/);
 assert.match(dialog,/const folder=scanTargetFolder;/);
});
