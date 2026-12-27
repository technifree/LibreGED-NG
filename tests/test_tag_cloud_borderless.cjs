'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const css=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
function block(selector){
  const pos=css.indexOf(selector+'{');
  assert.notEqual(pos,-1,`CSS absent : ${selector}`);
  return css.slice(pos+selector.length+1,css.indexOf('}',pos));
}
test('la zone des tags n’est plus une carte à fond distinct',()=>{
  const panel=block('.tag-cloud-panel');
  assert.match(panel,/border:\s*0\s*;/);
  assert.match(panel,/background:\s*transparent\s*;/);
  assert.match(panel,/box-shadow:\s*none\s*;/);
  assert.match(panel,/position:\s*relative/);
});
test('le bouton de vue reste disponible, mais sans cercle décoratif',()=>{
  const button=block('.tag-cloud-header .tag-cloud-reset');
  assert.match(button,/background:\s*transparent/);
  assert.match(button,/border:\s*0/);
  assert.match(html,/id="btn-tag-display"/);
  assert.match(html,/id="btn-clear-tag-cloud"/);
  assert.match(css,/\.tag-cloud-panel \.tag-cloud-header\{[\s\S]*?position:absolute/);
});
test('la sphère et les réglages de réduction du mouvement sont conservés',()=>{
  assert.match(css,/\.tag-cloud-sphere::before\{content:none;display:none;\}/);
  assert.match(css,/\.tag-cloud\.tag-cloud-sphere\{[\s\S]*?background:transparent/);
  assert.match(css,/@media\(prefers-reduced-motion:reduce\)/);
  assert.match(app,/tagSphere=createTagSphere\(root,nodes,key\)/);
  assert.match(app,/function createTagSphere\(root,nodes,key\)/);
  assert.match(css,/\.tag-cloud\.tag-cloud-list\{[^}]*padding:32px/);
});
