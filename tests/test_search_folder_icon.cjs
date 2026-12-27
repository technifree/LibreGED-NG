'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');

function block(name){
  const mark=name+'{';const p=css.indexOf(mark);
  assert.ok(p>=0,'règle CSS manquante: '+name);
  return css.slice(p+mark.length,css.indexOf('}',p));
}

test('la recherche fabrique un bouton icône sans texte',()=>{
  const search=app.slice(app.indexOf('async function performSearch('),app.indexOf('function watchIndex('));
  assert.match(search,/el\('button','icon-btn search-open-folder'\)/);
  assert.match(search,/folderButton\.append\(svg\('folder-open'\)\)/);
  assert.doesNotMatch(search,/el\('button','search-open-folder',/);
  assert.match(html,/id="i-folder-open"/);
});
test('le bouton garde son infobulle, son libellé accessible et la navigation existante',()=>{
  const search=app.slice(app.indexOf('async function performSearch('),app.indexOf('function watchIndex('));
  assert.match(search,/folderButton\.title=state\.lang==='en'\?'Show containing folder':'Afficher le dossier contenant'/);
  assert.match(search,/folderButton\.setAttribute\('aria-label',folderButton\.title\+' : '\+item\.name\)/);
  assert.match(search,/event\.stopPropagation\(\);void showContainingFolder\(\{\.\.\.item,folder:false\}\)/);
});
test('bouton 100% rond, 32px, svg compact, hover et focus clavier visibles',()=>{
  const cssButton=block('.tree-row .search-open-folder');
  assert.match(cssButton,/width:32px;height:32px/);
  assert.match(cssButton,/border-radius:50%/);
  assert.match(cssButton,/flex:0 0 32px/);
  assert.match(block('.tree-row .search-open-folder svg'),/width:17px;height:17px/);
  assert.match(block('.tree-row .search-open-folder:hover'),/background:var\(--hover\)/);
  assert.match(block('.tree-row .search-open-folder:focus-visible'),/outline:2px solid var\(--accent\)/);
});
