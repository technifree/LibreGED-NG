'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
const js=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');
test('password: œil en superposition, libellés accessibles, pas de bouton textuel',()=>{
  assert.match(html,/<symbol id="i-eye"/);assert.match(html,/<symbol id="i-eye-off"/);
  const body=js.split('function enhancePasswordInput(')[1].split('function prettySize')[0];
  assert.match(body,/svg\('eye'\)/);assert.match(body,/toggle\.setAttribute\('aria-label'/);
  assert.match(body,/input\.type=input\.type==='password'\?'text':'password'/);
  assert.doesNotMatch(body,/toggle\.textContent=/);
  assert.match(css,/\.password-field \.password-toggle\{[\s\S]*position:absolute/);
});
test('profil: fond configurable par pastilles pour initiales, avatars et photos',()=>{
  const body=js.split('function avatarPicker(user){')[1].split('function formField')[0];
  assert.match(body,/avatar-color-swatches/);assert.match(body,/avatar-color-swatch/);
  assert.match(body,/choice\.dataset\.color=key/);
  assert.match(body,/choice\.addEventListener\('click'/);
  assert.doesNotMatch(body,/bottom\.hidden=style==='photo'/);
  assert.match(body,/avatar_color:color/);
});
test('rafraîchir en barre supérieure, non dupliqué dans menu ni délégués',()=>{
  assert.equal((html.match(/id="btn-reset-view"/g)||[]).length,1);
  const top=html.split('<div class="top-actions">')[1].split('class="command-delegates"')[0];
  assert.match(top,/id="btn-reset-view"/);
  assert.match(top,/id="btn-global-menu"/);
  const menu=js.split('function showToolbarMenu(kind,button){')[1].split('function initializeTagPanel()')[0];
  assert.doesNotMatch(menu,/btn-reset-view/);
  assert.match(menu,/btn-reindex/);
  assert.match(js,/\$\('btn-reset-view'\)\.addEventListener\('click',[\s\S]*?resetWorkspaceView/);
});

test('menus et profil : trois boutons ronds et avatar seul pour la session',()=>{
  const top=html.split('<div class="top-actions">')[1].split('class="command-delegates"')[0];
  assert.match(top,/id="btn-reset-view"/);
  assert.match(top,/<button class="[^"]*round-trigger[^"]*" id="btn-global-menu"/);
  assert.match(top,/id="btn-session"/);
  assert.match(html,/<button class="[^"]*round-trigger[^"]*" id="btn-add"/);
  assert.match(html,/<button class="[^"]*round-trigger[^"]*" id="btn-more"/);
  assert.match(css,/\.session-button\{[\s\S]*?border:0/);
  assert.match(css,/\.toolbar-trigger\.round-trigger\{/);
});
