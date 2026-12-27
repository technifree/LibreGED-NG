const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');

test('la barre de prévisualisation propose une ouverture native avec icône et libellé accessible',()=>{
 assert.match(app,/function nativeOpenButton\(item,compact=true\)/);
 assert.match(app,/svg\('app-window'\)/);
 assert.match(app,/Ouvrir dans l’application native/);
 assert.match(app,/\.xlsm/);
 assert.match(html,/<symbol id="i-app-window"/);
 assert.match(css,/button\.native-open-btn[\s\S]*border-radius:50%/);
});

test('les modes copie et modification sont présentés explicitement',()=>{
 assert.match(app,/Ouvrir une copie locale/);
 assert.match(app,/Modifier le document dans la GED/);
 assert.match(app,/state\.user\.admin/);
 assert.match(app,/edit\.disabled=true/);
 assert.match(app,/api\('native\/ticket'/);
 assert.match(app,/api\/native\/companion-package/);
});

test('le lien de protocole ne contient ni chemin ni identifiant utilisateur',()=>{
 const start=app.indexOf('async function openNativeDocument');
 const end=app.indexOf('async function showNativeHistory',start);
 const source=app.slice(start,end);
 assert.match(source,/api\('native\/ticket'/);
 assert.match(source,/link\.href=uri/);
 assert.doesNotMatch(source,/username|password|filesystem|localPath/);
});

test('le bouton natif est proposé dans les aperçus PDF, images, texte et non pris en charge',()=>{
 assert.match(app,/nativeOpenButton\(item,false\)/);
 assert.match(app,/nativeOpenButton\(item,true\)/);
 assert.match(app,/renderOfficeText\(stage,data,item\)/);
 assert.match(app,/const actions=el\('div','native-preview-actions'\)/);
});

test('l’historique permet de restaurer une version avec confirmation',()=>{
 assert.match(app,/api\('native\/versions\?path='/);
 assert.match(app,/api\('native\/restore'/);
 assert.match(html,/<symbol id="i-history"/);
});


test('les classeurs XLSM affichent un avertissement explicite sur les macros',()=>{
 assert.match(app,/MACRO_ENABLED_EXTS=new Set\(\['\.xlsm'\]\)/);
 assert.match(app,/Classeur avec macros/);
 assert.match(app,/n’activez pas les macros sans les avoir vérifiées/);
 assert.match(html,/<symbol id="i-alert"/);
 assert.match(css,/native-macro-warning/);
});

test('l’ouverture intégrée ne nécessite pas de gestionnaire de protocole et le réseau propose un lien explicite',()=>{
 assert.match(app,/launch_local:!!state\.features\.native_local_launch/);
 assert.match(app,/if\(launched\)/);
 assert.match(app,/Ouvrir le document maintenant/);
 assert.match(app,/Nouveau lien/);
 assert.match(app,/Ouvrir dans une application locale…/);
});
