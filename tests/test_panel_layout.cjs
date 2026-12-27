'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');
const js=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const layout=css.split('/* v0.1.54 — Panneaux arrondis indépendants')[1];
test('la Bibliothèque possède quatre coins arrondis et une bordure complète',()=>{
  assert.match(layout,/\.sidebar\s*\{[^}]*border:1px solid var\(--line\)/);
  assert.match(layout,/\.sidebar\s*\{[^}]*border-radius:var\(--mac-radius\)/);
  assert.match(layout,/\.sidebar\s*\{[^}]*overflow:hidden/);
});
test('en-tête indépendant et onglets raccordés au panneau de contenu',()=>{
  assert.match(layout,/\.main\s*\{[^}]*gap:12px/);
  assert.match(layout,/\.main > \.preview-head\s*\{[^}]*border-radius:var\(--mac-radius\)/);
  assert.match(layout,/\.main > \.document-tabs\s*\{[^}]*margin-bottom:-12px/);
  assert.match(layout,/\.main > \.document-tabs\s*\{[^}]*border-radius:var\(--mac-radius\) var\(--mac-radius\) 0 0/);
  assert.match(layout,/\.main > \.preview-stage,[\s\S]*?\.main > #metadata\s*\{[^}]*border-radius:0 0 var\(--mac-radius\) var\(--mac-radius\)/);
  assert.match(html,/class="document-tabs" role="tablist"/);
  assert.match(html,/id="preview-stage" role="tabpanel"/);
  assert.match(html,/id="details-stage" role="tabpanel"/);
  assert.match(html,/id="metadata" role="tabpanel"/);
});
test('séparateur redimensionnable et mobile empilé avec défilement',()=>{
  assert.match(html,/id="splitter" role="separator"/);
  assert.match(js,/function installResizer\(/);
  assert.match(layout,/\.splitter\s*\{[^}]*flex:0 0 16px/);
  assert.match(layout,/@media \(max-width:720px\)\s*\{[\s\S]*?overflow-y:auto/);
  assert.match(layout,/@media \(max-width:720px\)\s*\{[\s\S]*?\.splitter\{display:none\}/);
  assert.match(layout,/height:clamp\(470px,70vh,600px\)/);
});
