'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const js=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
const helper=js.slice(js.indexOf('const folderColorChoices='),js.indexOf('function hideContextMenu()',js.indexOf('const folderColorChoices=')));
const context=vm.createContext({});
vm.runInContext(helper+'\nthis.getHex=folderColorHex;this.paint=paintFolderIcon;',context);

test('couleur hexadécimale strictement validée côté interface et canonicalisée',()=>{
  assert.equal(context.getHex('#AAbb00'),'#aabb00');
  for(const unsafe of ['#abcdef; color: red','red','var(--accent)','#123','#12345678','#12345g',' #123456',null,{},'default']){
    assert.equal(context.getHex(unsafe),null,String(unsafe));
  }
});
test('dossiers custom: valeur transmise par variable CSS et jamais par classe arbitraire',()=>{
  const classes=[];const values=[];
  const element={classList:{add(x){classes.push(x)}},style:{setProperty(k,v){values.push([k,v])}}};
  context.paint(element,'#FFAABB');
  assert.deepEqual(classes,['folder-color-custom']);
  assert.deepEqual(values,[['--folder-custom-color','#ffaabb']]);
  const named=[];
  context.paint({classList:{add(x){named.push(x)}},style:{setProperty(){throw Error('unexpected custom style')}}},'purple');
  assert.deepEqual(named,['folder-color-purple']);
  const invalid=[];
  context.paint({classList:{add(x){invalid.push(x)}},style:{setProperty(){throw Error('unexpected custom style')}}},'background:url(javascript:1)');
  assert.deepEqual(invalid,['folder-color-default']);
});
test('palette compacte : aperçu, boutons miniatures, custom natif, enregistrer et réinitialiser',()=>{
  const code=js.slice(js.indexOf('function showFolderColors(){'),js.indexOf('async function renameSelected()'));
  for(const term of ['folder-palette-preview','folder-color-dots','folder-custom-color','picker.type=\'color\'','Réinitialiser','Enregistrer','folder-color'])assert.ok(code.includes(term),term);
  assert.match(code,/item\.path,color:chosen/);
  assert.match(css,/\.folder-color-dot\{/);
  assert.match(css,/\.folder-color-custom\{/);
  assert.match(html,/<symbol id="i-palette"/);
  assert.doesNotMatch(code,/folder-color-choice/);
});
