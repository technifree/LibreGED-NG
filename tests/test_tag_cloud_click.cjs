'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
const code=source.slice(source.indexOf('function applyTagFilter('),source.indexOf('function setStatus('));
function setup(n=1){
  function target(){const handlers={};return {handlers,addEventListener:(k,fn)=>handlers[k]=fn,removeEventListener:k=>delete handlers[k]};}
  const root={...target(),clientWidth:280,clientHeight:220};
  const nodes=Array.from({length:n},()=>({style:{}}));
  const window=target(),document={...target(),hidden:false};
  const filter={value:'',options:[{value:''}],append(option){this.options.push(option);}};
  const calls=[];
  const context={window,document,root,nodes,uiPrefs:{animations:true},reduceTagMotion:{...target(),matches:true},requestAnimationFrame:()=>1,cancelAnimationFrame:()=>{},clearTimeout:()=>{},state:{tagStats:[],searchTimer:null},$:()=>filter,el:()=>({}),performSearch:()=>calls.push(filter.value)};
  vm.createContext(context);vm.runInContext(code,context);
  context.renderTagCloud=()=>{};
  vm.runInContext('createTagSphere(root,nodes,"test")',context);
  return {root,nodes,window,filter,calls,context};
}
function pointer(x,y){return {button:0,pointerId:1,clientX:x,clientY:y};}
function click(root,detail=1){let stopped=false;root.handlers.click({detail,preventDefault(){},stopImmediatePropagation(){stopped=true;}});return stopped;}
test('un tag unique est centré et toujours cliquable',()=>{
  const {nodes}=setup();assert.equal(nodes[0].style.left,'140px');assert.equal(nodes[0].style.top,'110px');assert.equal(nodes[0].style.opacity,'1');assert.equal(nodes[0].style.pointerEvents,'auto');
});
test('les tags visibles à l’arrière sont également cliquables',()=>{
  const {nodes}=setup(12);assert.ok(nodes.some(n=>Number(n.style.opacity)<.55));assert.ok(nodes.every(n=>n.style.pointerEvents==='auto'));
});
test('petit mouvement du pointeur : le clic reste actif ; glissement : pas de filtre',()=>{
  const {root,window}=setup(8);
  root.handlers.pointerdown(pointer(20,20));window.handlers.pointermove(pointer(23,22));window.handlers.pointerup(pointer(23,22));assert.equal(click(root),false);
  root.handlers.pointerdown(pointer(20,20));window.handlers.pointermove(pointer(31,20));window.handlers.pointerup(pointer(31,20));assert.equal(click(root),true);
  root.handlers.pointerdown(pointer(31,20));window.handlers.pointerup(pointer(31,20));assert.equal(click(root),false);
});
test('un glissement annulé ou sans clic ne bloque pas la sélection suivante',()=>{
  const {root,window}=setup(8);
  root.handlers.pointerdown(pointer(20,20));window.handlers.pointermove(pointer(40,20));window.handlers.pointercancel(pointer(40,20));assert.equal(click(root),false);
  root.handlers.pointerdown(pointer(20,20));window.handlers.pointermove(pointer(40,20));window.handlers.pointerup(pointer(40,20));assert.equal(click(root,0),false);
  root.handlers.pointerdown(pointer(40,20));window.handlers.pointerup(pointer(40,20));assert.equal(click(root),false);
});
test('le clic sur un nouveau tag synchronise le filtre même si son option manque',()=>{
  const {context,filter,calls}=setup();vm.runInContext('applyTagFilter("photo");applyTagFilter("")',context);
  assert.equal(filter.options[1].value,'photo');assert.deepEqual(calls,['photo','']);assert.equal(filter.value,'');
});
