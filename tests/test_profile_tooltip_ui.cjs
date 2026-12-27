'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const src=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');
test('les infobulles restent dans la fenêtre et ne dépendent plus du défilement de la modale',()=>{
  assert.match(src,/button\.closest\('dialog\[open\]'\)\|\|document\.body/);
  assert.match(src,/button\.getBoundingClientRect\(\)/);
  assert.match(src,/window\.innerWidth-margin-width/);
  assert.match(src,/window\.innerHeight-margin-height/);
  assert.match(css,/\.app-help-tooltip\s*\{/);
  assert.match(css,/position:fixed/);
});
test('l’avatar possède une commande discrète et ouvre des options repliées',()=>{
  assert.match(src,/avatar-edit-button/);
  assert.match(src,/panel\.hidden=true/);
  assert.match(src,/panel\.hidden=!panel\.hidden/);
  assert.match(src,/uploadButton\.addEventListener\('click',\(\)=>upload\.click\(\)\)/);
  assert.match(src,/upload\.hidden=true/);
  assert.match(css,/\.avatar-edit-button\s*\{/);
});
test('le profil administrateur ne présente plus de pavé de sécurité redondant',()=>{
  const profile=src.split('async function showProfile()')[1].split('async function showAccountEditor')[0];
  assert.match(profile,/if\(admin_password_external\)\{[\s\S]*profile-security-hint/);
  assert.match(profile,/\}\s*else\s*\{\s*const section=el\('section','profile-password-section/);
  assert.doesNotMatch(profile,/Mot de passe administrateur principal géré côté serveur\./);
});
