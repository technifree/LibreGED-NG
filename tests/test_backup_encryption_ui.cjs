'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
class FakeElement {
  constructor(tag,css='',text=''){this.tag=tag;this.className=css;this.textContent=text;this.children=[];this.listeners={};this.attributes={};this.value='';this.classList={add:()=>{}};}
  append(...items){this.children.push(...items);}
  replaceChildren(...items){this.children=items;}
  addEventListener(name,fn){this.listeners[name]=fn;}
  setAttribute(name,val){this.attributes[name]=val;}
  removeAttribute(name){delete this.attributes[name];}
  contains(child){return walk(this).includes(child);}
}
function walk(root){return [root,...root.children.flatMap(walk)];}
function boot(locked=false,activation=false){
  const code=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
  const src=code.slice(code.indexOf('async function showBackups()'),code.indexOf('async function showLogs()'));
  const cfg={directory:'/backups',enabled:true,frequency:'daily',hour:'22:00',retention:7,encrypted:locked};
  let result={config:cfg,unlocked:!locked,crypto_available:true,activation_available:activation,status:{state:locked?'locked':'idle',message:'',done:0,total:0},history:[]};
  let modalRoot;let interval;let reloads=0;const saved=[];const messages=[];const modal=new FakeElement('dialog');modal.open=true;
  let confirmation=false;const context={state:{lang:'fr'},askModal:async()=>confirmation,el:(...a)=>new FakeElement(...a),$:()=>modal,
    contentModal:(title,fn)=>{modalRoot=new FakeElement('div');fn(modalRoot);},
    api:async(route,opts)=>{assert.equal(route,'backups');if(opts){saved.push(opts.json);if(opts.json.action==='unlock'){if(opts.json.password!=='correct-current-password')throw new Error('Mot de passe de sauvegarde incorrect');result={...result,unlocked:true,status:{state:opts.json.start?'running':'idle',message:'',done:0,total:0}};}if(opts.json.action==='configure'){if(result.config.encrypted&&!result.unlocked&&opts.json.password!=='correct-current-password')throw new Error('Mot de passe de sauvegarde incorrect');result={...result,config:{...cfg,encrypted:opts.json.encrypted},unlocked:true,status:{state:'idle',message:'',done:0,total:0}};}}return result;},
    toast:(msg,error)=>messages.push([msg,error]),window:{confirm:()=>false,location:{reload:()=>{reloads++;}}},setInterval:fn=>{interval=fn;return 1;},clearInterval:()=>{}};
  vm.runInNewContext(src+'\nthis.open=showBackups;',context);
  return {context,saved,messages,confirm:v=>{confirmation=v;},nodes:()=>walk(modalRoot),setResult:r=>{result={...result,...r};},poll:()=>interval(),reloads:()=>reloads};
}
function input(nodes,label){return nodes.find(n=>n.tag==='label'&&n.children[0].textContent===label).children[1];}
function button(nodes,label){return nodes.find(n=>n.tag==='button'&&n.textContent===label);}

test('la protection exige une confirmation et efface les mots de passe après enregistrement',async()=>{
  const h=boot();await h.context.open();const n=h.nodes();button(n,'Paramètres de sauvegarde').listeners.click();
  const enc=input(n,'Chiffrer toutes les nouvelles sauvegardes (AES-256)');const pw=input(n,'Mot de passe de sauvegarde (12 caractères minimum)');const confirm=input(n,'Confirmer le mot de passe');const save=button(n,'Enregistrer les paramètres');
  assert.equal(pw.type,'password');assert.equal(pw.disabled,true);enc.checked=true;enc.listeners.change();assert.equal(pw.disabled,false);
  pw.value='password-test-123';confirm.value='other';await save.listeners.click();assert.equal(h.saved.length,0);assert.match(h.messages[0][0],/diffèrent/);
  confirm.value=pw.value;await save.listeners.click();assert.equal(h.saved.length,1);assert.equal(h.saved[0].encrypted,true);assert.equal(h.saved[0].password,'password-test-123');assert.equal(pw.value,'');assert.equal(confirm.value,'');
});
test('la désactivation du chiffrement requiert une confirmation explicite',async()=>{
  const h=boot(true);await h.context.open();const n=h.nodes();
  assert.ok(n.some(e=>e.textContent.includes('Protection verrouillée')));button(n,'Paramètres de sauvegarde').listeners.click();
  const enc=input(n,'Chiffrer toutes les nouvelles sauvegardes (AES-256)');enc.checked=false;enc.listeners.change();await button(n,'Enregistrer les paramètres').listeners.click();assert.equal(h.saved.length,0);
});
test('le tableau de bord masque les réglages et sauvegarde sans modifier la configuration',async()=>{
  const h=boot();await h.context.open();const n=h.nodes();
  assert.equal(n.find(e=>e.tag==='section'&&e.children[0].textContent==='Emplacement des sauvegardes').hidden,true);
  await button(n,'Sauvegarder maintenant').listeners.click();assert.equal(h.saved.length,1);assert.equal(h.saved[0].action,'start');
});
test('la restauration guidée masque les chemins et le mot de passe si inutile',async()=>{
  const h=boot();await h.context.open();const n=h.nodes();button(n,'Restaurer mes documents').listeners.click();
  const label=t=>n.find(e=>e.tag==='label'&&e.children[0].textContent===t);
  assert.equal(label('Chemin absolu de l’archive ZIP ou LGBAK').hidden,true);
  assert.equal(label('Mot de passe de l’archive (si chiffrée)').hidden,true);
  button(n,'Sur le serveur…').listeners.click();const archive=input(n,'Chemin absolu de l’archive ZIP ou LGBAK');const pw=input(n,'Mot de passe de l’archive (si chiffrée)');
  archive.value='/backup/archive.lgbak';archive.listeners.input();assert.equal(label('Mot de passe de l’archive (si chiffrée)').hidden,false);
  button(n,'Continuer').listeners.click();assert.equal(h.saved.length,0);assert.match(h.messages.at(-1)[0],/mot de passe/);
  pw.value='example-password';button(n,'Continuer').listeners.click();button(n,'Continuer').listeners.click();
  await button(n,'Restaurer la sauvegarde').listeners.click();assert.equal(h.saved[0].action,'restore');assert.equal(h.saved[0].auto_destination,true);assert.equal(h.saved[0].password,'example-password');assert.equal(pw.value,'');
});
test('le remplacement exige le parcours complet et recharge après activation',async()=>{
  const h=boot(false,true);await h.context.open();const n=h.nodes();button(n,'Restaurer mes documents').listeners.click();
  const mode=input(n,'Mode de restauration');assert.equal(mode.value,'activate');assert.equal(mode.disabled,false);
  button(n,'Sur le serveur…').listeners.click();const archive=input(n,'Chemin absolu de l’archive ZIP ou LGBAK');archive.value='/backup/archive.zip';archive.listeners.input();input(n,'Nouveau dossier de récupération (inexistant)').value='/recovered';
  const activate=button(n,'Restaurer et ouvrir');await activate.listeners.click();assert.equal(h.saved.length,0);
  button(n,'Continuer').listeners.click();button(n,'Continuer').listeners.click();await activate.listeners.click();assert.equal(h.saved[0].action,'activate');assert.equal(h.saved[0].destination,'/recovered');assert.equal(h.saved[0].auto_destination,false);
  h.setResult({recovery:{state:'success',message:'activated',destination:'/recovered'}});await h.poll();assert.equal(h.reloads(),1);
});
test('le remplacement est bloqué si la protection des sauvegardes est verrouillée',async()=>{
  const h=boot(true,true);await h.context.open();const n=h.nodes();button(n,'Restaurer mes documents').listeners.click();const mode=input(n,'Mode de restauration');mode.value='activate';mode.listeners.change();assert.equal(button(n,'Restaurer et ouvrir').disabled,true);
  assert.equal(button(n,'Déverrouiller et sauvegarder').disabled,false);
});

test('déverrouillage contextuel sans perdre les choix ni le mot de passe de l’archive',async()=>{
  const h=boot(true,true);await h.context.open();const n=h.nodes();button(n,'Restaurer mes documents').listeners.click();button(n,'Sur le serveur…').listeners.click();
  const archive=input(n,'Chemin absolu de l’archive ZIP ou LGBAK');archive.value='/backup/archive.lgbak';archive.listeners.input();const old=input(n,'Mot de passe de l’archive (si chiffrée)');old.value='old-archive-password';await button(n,'Continuer').listeners.click();
  const box=n.find(e=>e.className==='backup-inline-unlock');const pw=input(n,'Mot de passe de la protection actuelle');assert.equal(box.hidden,false);assert.equal(button(n,'Continuer').disabled,false);
  await button(n,'Continuer').listeners.click();assert.equal(h.saved.length,0);assert.match(walk(box).find(e=>e.className==='backup-unlock-error').textContent,/Saisissez/);
  pw.value='incorrect';await button(n,'Continuer').listeners.click();assert.match(walk(box).find(e=>e.className==='backup-unlock-error').textContent,/incorrect/);assert.equal(pw.value,'');assert.equal(box.hidden,false);
  pw.value='correct-current-password';await button(n,'Continuer').listeners.click();assert.equal(box.hidden,true);assert.equal(pw.value,'');assert.equal(old.value,'old-archive-password');assert.equal(archive.value,'/backup/archive.lgbak');assert.equal(button(n,'Restaurer et ouvrir').hidden,false);await button(n,'Restaurer et ouvrir').listeners.click();assert.equal(h.saved.at(-1).action,'activate');assert.equal(h.saved.at(-1).password,'old-archive-password');assert.equal(h.saved.at(-2).change_password,false);
});
test('une copie indépendante ne demande pas le déverrouillage de la protection actuelle',async()=>{
  const h=boot(true,true);await h.context.open();const n=h.nodes();button(n,'Restaurer mes documents').listeners.click();button(n,'Sur le serveur…').listeners.click();const a=input(n,'Chemin absolu de l’archive ZIP ou LGBAK');a.value='/backup/archive.zip';a.listeners.input();await button(n,'Continuer').listeners.click();button(n,'Créer une copie indépendante').listeners.click();assert.equal(n.find(e=>e.className==='backup-inline-unlock').hidden,true);await button(n,'Continuer').listeners.click();await button(n,'Restaurer la sauvegarde').listeners.click();assert.equal(h.saved.length,1);assert.equal(h.saved[0].action,'restore');
});

test('la progression de copie utilise les compteurs du moteur, sans pourcentage inventé',async()=>{
  const h=boot();await h.context.open();h.setResult({status:{state:'running',message:'copy',done:3,total:10}});await h.poll();
  const nodes=h.nodes();const progress=nodes.find(n=>n.tag==='progress');assert.equal(progress.value,3);assert.equal(progress.max,10);assert.ok(nodes.some(n=>n.textContent.includes('30 %')));
  h.setResult({status:{state:'running',message:'verify',done:10,total:10}});await h.poll();assert.equal(progress.hidden,false);assert.equal(progress.attributes.value,undefined);
});
test('les étapes de sauvegarde et de restauration portent un numéro et un état accessible',async()=>{
  const h=boot();await h.context.open();const n=h.nodes();button(n,'Restaurer mes documents').listeners.click();const steps=n.filter(e=>e.className==='backup-numbered-steps')[1];assert.equal(steps.children.length,3);assert.equal(steps.children[0].attributes['aria-current'],'step');assert.equal(steps.children[0].children[0].textContent,'1');
  button(n,'Sur le serveur…').listeners.click();const a=input(n,'Chemin absolu de l’archive ZIP ou LGBAK');a.value='/backup/archive.zip';a.listeners.input();await button(n,'Continuer').listeners.click();assert.equal(steps.children[1].attributes['aria-current'],'step');
});

test('la sauvegarde verrouillée est visible et démarre après déverrouillage correct',async()=>{
  const h=boot(true);await h.context.open();const n=h.nodes();const start=button(n,'Déverrouiller et sauvegarder');assert.equal(start.disabled,false);assert.equal(start.attributes['data-locked'],'true');assert.ok(button(n,'Sauvegarde automatique suspendue'));
  start.listeners.click();const box=n.find(e=>e.className==='backup-inline-unlock backup-manual-unlock');assert.equal(box.hidden,false);const pw=input(n,'Mot de passe de sauvegarde');const go=button(walk(box),'Déverrouiller et sauvegarder');const error=walk(box).find(e=>e.className==='backup-unlock-error');
  await go.listeners.click();assert.equal(h.saved.length,0);assert.match(error.textContent,/Saisissez/);
  pw.value='incorrect';await go.listeners.click();assert.match(error.textContent,/incorrect/);assert.equal(pw.value,'');assert.equal(h.saved.filter(x=>x.action==='start').length,0);
  pw.value='correct-current-password';await go.listeners.click();assert.deepEqual(h.saved.map(x=>x.action),['unlock','unlock']);assert.equal(h.saved[1].start,true);assert.equal(h.saved[1].encrypted,undefined);assert.equal(box.hidden,true);assert.equal(pw.value,'');assert.equal(start.textContent,'Sauvegarder maintenant');assert.equal(start.attributes['data-locked'],'false');assert.ok(button(n,'Sauvegarde automatique'));
});
test('annuler le déverrouillage efface le secret et ne sauvegarde pas',async()=>{
  const h=boot(true);await h.context.open();const n=h.nodes();button(n,'Déverrouiller et sauvegarder').listeners.click();const pw=input(n,'Mot de passe de sauvegarde');pw.value='secret';button(n,'Annuler').listeners.click();assert.equal(pw.value,'');assert.equal(h.saved.length,0);assert.equal(button(n,'Déverrouiller et sauvegarder').disabled,false);
});
test('déverrouiller uniquement ne lance pas une sauvegarde manuelle',async()=>{
  const h=boot(true);await h.context.open();const n=h.nodes();button(n,'Déverrouiller la protection').listeners.click();const box=n.find(e=>e.className==='backup-inline-unlock backup-manual-unlock');input(n,'Mot de passe de sauvegarde').value='correct-current-password';await button(walk(box),'Déverrouiller la protection').listeners.click();assert.deepEqual(h.saved.map(x=>x.action),['unlock']);assert.equal(h.saved[0].start,false);assert.equal(box.hidden,true);
});
