'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../web/macos.css'),'utf8');

function calc(scrollWidth,clientWidth){
  const classes=new Set();const vars={};
  const label={
    querySelector:sel=>sel==='.filename-rest'?{scrollWidth,clientWidth}:null,
    classList:{toggle:(name,on)=>{if(on)classes.add(name);else classes.delete(name)}},
    style:{setProperty:(name,value)=>vars[name]=value},
  };
  const code=app.slice(app.indexOf('function updateFilenameMarquee('),app.indexOf('const filenameMarqueeObserver='));
  assert.ok(code.startsWith('function updateFilenameMarquee('));
  const context={};vm.runInNewContext(code+'\nthis.measure=updateFilenameMarquee;',context);
  context.measure(label);
  return {classes,vars};
}

test('Un nom court reste tronqué normalement et ne déclenche aucune animation',()=>{
  const {classes,vars}=calc(120,250);
  assert.ok(!classes.has('filename-overflow'));
  assert.equal(vars['--filename-travel'],undefined);
});
test('Un nom long défile exactement de sa largeur excédentaire',()=>{
  const {classes,vars}=calc(670,230);
  assert.ok(classes.has('filename-overflow'));
  assert.equal(vars['--filename-travel'],'440px');
  assert.ok(Number.parseFloat(vars['--filename-duration'])>=5);
});
test('Le seuil de 2 pixels évite une animation pour un dépassement négligeable',()=>{
  assert.ok(!calc(252,250).classes.has('filename-overflow'));
  assert.ok(calc(260,250).classes.has('filename-overflow'));
});
test('Arborescence et résultats de recherche utilisent la même fonction de nom',()=>{
  assert.match(app,/row\.append\(item\.folder\?el\('span','filename',item\.name\):makeFilename\(item\.name\)\)/);
  assert.match(app,/row\.append\(makeFilename\(item\.name,item\.path\)\)/);
  assert.match(app,/filenameMarqueeObserver\.observe\(label\)/);
});
test('Animation accessible : ellipsis, focus clavier et réduction des mouvements',()=>{
  assert.match(css,/\.filename-marquee \.filename-rest\s*\{[^}]*text-overflow:ellipsis/s);
  assert.match(css,/\.tree-row:focus-within \.filename-marquee\.filename-overflow \.filename-moving/);
  assert.match(css,/@media \(prefers-reduced-motion:reduce\)/);
  assert.match(css,/animation:none;/);
  assert.match(app,/moving\.setAttribute\('aria-hidden','true'\)/);
});
