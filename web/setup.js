'use strict';
const $=id=>document.getElementById(id);
const french={};
document.querySelectorAll('[data-t]').forEach(e=>{french[e.dataset.t]=e.textContent;});
const english={subtitle:'First-time setup',language:'Language',mode:'Mode',library:'Library',account:'Account',summary:'Review',welcome:'Welcome to LibreGED NG',chooseMode:'How would you like to use your document library?',local:'On this computer',localDesc:'Your documents stay on your computer. No Internet connection required.',network:'On my network',networkDesc:'Share your library with other devices using an HTTPS address.',netNote:'Network mode requires a network name and a preconfigured HTTPS certificate. If you do not have these, choose standalone mode for now.',chooseRoot:'Where are your documents?',rootDesc:'Select an existing folder or create a new library. Existing files are not moved.',rootLabel:'Document folder',browse:'Browse',create:'Create the folder if it does not exist',home:'Home folder',up:'Parent folder',close:'Close',selectFolder:'Choose this folder',adminTitle:'Your administrator account',adminUser:'Username: admin',localAccount:'In standalone mode, LibreGED recognises you automatically on this computer. Network access is disabled. Protect your operating system session.',passwordDesc:'Choose a password with at least 12 characters. It will not be stored in plain text.',password:'Password',confirm:'Confirm password',hostname:'Network name or private IPv4 address',certificate:'HTTPS certificate path (PEM)',key:'Private key path (unencrypted PEM)',certNote:'The certificate must be trusted by client devices and match the network name. Keep the private key outside the library. LibreGED checks that the pair can be loaded but does not configure DNS or certificate trust.',ready:'Your library is almost ready',review:'Review your configuration before continuing.',address:'Network address',extras:'Additional features',extrasDesc:'Missing tools do not prevent LibreGED from working. They can be added later.',finished:'Configuration accepted',finishedDesc:'LibreGED will open your library. If it does not open, use the link below.',cancelled:'Setup cancelled',cancelledDesc:'Start LibreGED again when you are ready. No profile has been saved.',cancel:'Cancel',back:'Back',next:'Continue'};
const token=location.hash.slice(1);
let lang=navigator.language.toLowerCase().startsWith('fr')?'fr':'en';
let step=0,info=null,current=null,busy=false,ended=false,heartbeatTimer=null,heartbeatError=null;
const tr=(fr,en)=>lang==='en'?en:fr;
const mode=()=>document.querySelector('[name=mode]:checked').value;
const showError=text=>{$('error').textContent=text;$('error').hidden=!text;};
function buttons(){for(const id of ['next','back','cancel','browse','selectFolder','home','up'])$(id).disabled=busy||!info||ended;}
async function api(path,body){
  const options={headers:{'X-LibreGED-Setup':token},cache:'no-store'};
  if(body!==undefined){options.method='POST';options.headers['Content-Type']='application/json';options.body=JSON.stringify(body);}
  let response,data;
  try { response=await fetch('/api/'+path,options);data=await response.json(); }
  catch(e){throw Error(tr('Connexion à l’assistant interrompue. Vérifiez que LibreGED est encore lancé, puis réessayez sans fermer cette page.','Connection to setup lost. Check that LibreGED is still running, then retry without closing this page.'));}
  if(!response.ok)throw Error(data.error||tr('Erreur de configuration','Setup error'));return data;
}
function translateError(error){
  const message=error.message||String(error);
  if(lang!=='en')return message;
  const pairs=[['Le mot de passe doit comporter entre 12 et 256 caractères.','Password must contain 12–256 characters.'],['Les deux mots de passe sont différents.','Passwords do not match.'],['Placez le certificat et la clé privée hors de la bibliothèque.','Keep the certificate and private key outside the library.'],['Certificat ou clé privée introuvable.','Certificate or private key not found.'],['Le certificat ou la clé privée PEM ne peut pas être chargé. Vérifiez la paire et le format.','Cannot load the PEM certificate or key. Check that the files match and use the correct format.'],['La bibliothèque doit être indépendante des données internes et du programme.','The library must be separate from internal data and program files.'],['Le chemin ne désigne pas un dossier.','The path is not a folder.'],['Ce dossier n’existe pas. Autorisez sa création.','This folder does not exist. Allow LibreGED to create it.'],['Nom réseau invalide (ex. ged.maison.example)','Invalid network name (e.g. ged.home.example).'],['Utilisez une adresse IPv4 privée du réseau local','Use a private IPv4 address on your local network.'],['Indiquez un chemin absolu','Enter an absolute path.'],['Chemin invalide','Invalid path.'],['Nom réseau invalide','Invalid network name.']];
  return pairs.find(([fr])=>fr===message)?.[1]||message;
}
async function action(work){if(busy||ended)return;busy=true;buttons();showError('');try{await work();}catch(e){showError(translateError(e));}finally{busy=false;buttons();}}
function refresh(){
  if(info?.portable)$('portableNote').textContent=tr('Mode portable : le dossier Documents proposé est transportable avec LibreGED. Un dossier externe reste lié à cet ordinateur.','Portable mode: the proposed Documents folder travels with LibreGED. An external folder remains linked to this computer.');
  document.documentElement.lang=lang;$('lang').value=lang;
  document.querySelectorAll('[data-t]').forEach(e=>{e.textContent=(lang==='en'?english:french)[e.dataset.t]||french[e.dataset.t];});
  if(ended)return;
  for(let i=0;i<4;i++)$('step'+i).hidden=i!==step;
  document.querySelectorAll('[data-step]').forEach(e=>{const i=Number(e.dataset.step);e.classList.toggle('active',i<=step);e.classList.toggle('current',i===step);if(i===step)e.setAttribute('aria-current','step');else e.removeAttribute('aria-current');});
  $('back').hidden=step===0;$('next').textContent=step===3?tr('Terminer','Finish'):tr('Continuer','Continue');
  $('localAccount').hidden=mode()!=='local';$('networkAccount').hidden=mode()!=='network';
  if(step===3&&info){
    $('sumMode').textContent=mode()==='local'?tr('Autonome','Standalone'):tr('Réseau','Network');$('sumRoot').textContent=$('root').value;
    $('addressLabel').hidden=$('sumAddress').hidden=mode()==='local';$('sumAddress').textContent='https://'+$('hostname').value.trim()+':'+info.port;
    const labels={office:tr('Prévisualisation Office','Office preview'),pdf:tr('Recherche dans les PDF','PDF content search'),scan:tr('Numérisation SANE','SANE scanning'),scan_pdf:tr('Numérisation vers PDF','Scanning to PDF')};
    $('deps').replaceChildren();for(const [key,value] of Object.entries(info.dependencies)){const row=document.createElement('div');row.className='dep';const name=document.createElement('span');name.textContent=labels[key]||key;const status=document.createElement('strong');status.className=value?'yes':'no';status.textContent=value?tr('Disponible','Available'):tr('Non installé','Not installed');row.append(name,status);$('deps').append(row);}
  }
  buttons();
}
function go(n){step=n;showError('');$('picker').hidden=true;refresh();document.querySelector('#step'+step+' h1').setAttribute('tabindex','-1');document.querySelector('#step'+step+' h1').focus();}
async function browse(path){
  const value=await api('browse',{path});current=value;$('path').textContent=value.path;$('picker').hidden=false;
  $('folders').replaceChildren();
  const sep=value.path.includes('\\')?'\\':'/';
  for(const name of value.dirs){const b=document.createElement('button');b.type='button';b.textContent='▸ '+name;b.onclick=()=>action(()=>browse(value.path.replace(/[\\/]$/,'')+sep+name));$('folders').append(b);}
  if(!value.dirs.length){const p=document.createElement('p');p.textContent=tr('Aucun sous-dossier','No subfolders');$('folders').append(p);}
  if(value.truncated){const p=document.createElement('p');p.textContent=tr('Liste limitée à 500 dossiers. Vous pouvez saisir un chemin.','List limited to 500 folders. You may type a path.');$('folders').append(p);}
}
function finishScreen(id){ended=true;clearInterval(heartbeatTimer);$('password').value=$('confirmation').value='';for(let i=0;i<4;i++)$('step'+i).hidden=true;$('actions').hidden=true;document.querySelector('.progress').hidden=true;$(id).hidden=false;showError('');}
async function monitorStartup(){
  const status=$('startupStatus'),link=$('startupLink');
  status.textContent=tr('Démarrage de LibreGED en cours…','Starting LibreGED…');
  for(let i=0;i<120;i++){
    try{
      const result=await api('status');
      if(result.state==='ready'){
        status.textContent=tr('LibreGED a démarré.','LibreGED has started.');
        link.href=result.url;link.textContent=tr('Ouvrir ma bibliothèque','Open my library');link.hidden=false;return;
      }
      if(result.state==='failed'){
        status.textContent=tr('Le moteur n’a pas démarré. Consultez la console puis relancez LibreGED.','The engine failed to start. Check the console and restart LibreGED.');return;
      }
    }catch(e){status.textContent=tr('Démarrage non confirmé. Consultez la console de LibreGED.','Startup not confirmed. Check the LibreGED console.');return;}
    await new Promise(resolve=>setTimeout(resolve,1000));
  }
  status.textContent=tr('Démarrage non confirmé. Consultez la console de LibreGED.','Startup not confirmed. Check the LibreGED console.');
}
async function heartbeat(){
  if(ended||busy||!info)return;
  try{await api('heartbeat');if(heartbeatError&&$('error').textContent===heartbeatError)showError('');heartbeatError=null;}
  catch(e){if(!ended&&!busy){heartbeatError=translateError(e);showError(heartbeatError);}}
}
$('lang').onchange=()=>{lang=$('lang').value;refresh();};
$('back').onclick=()=>go(Math.max(0,step-1));
$('browse').onclick=()=>action(()=>browse(info.home));
$('home').onclick=()=>action(()=>browse(info.home));
$('up').onclick=()=>action(()=>browse(current.parent));
$('closePicker').onclick=()=>{$('picker').hidden=true;};
$('selectFolder').onclick=()=>{if(current){$('root').value=current.path;$('picker').hidden=true;}};
$('cancel').onclick=()=>{if(busy||ended)return;const d=$('cancel-dialog');$('cancel-title').textContent=tr('Annuler la configuration ?','Cancel setup?');$('cancel-message').textContent=tr('Aucun profil ne sera enregistré.','No profile will be saved.');$('cancel-keep').textContent=tr('Continuer la configuration','Continue setup');$('cancel-confirm').textContent=tr('Annuler la configuration','Cancel setup');d.returnValue='';d.showModal();};
$('cancel-dialog').addEventListener('close',()=>{if($('cancel-dialog').returnValue==='yes')action(async()=>{await api('cancel',{});finishScreen('cancelled');});});
$('next').onclick=()=>action(async()=>{
  if(step===0)return go(1);
  if(step===1){const data=await api('check-library',{root:$('root').value,create:$('create').checked});$('root').value=data.root;return go(2);}
  if(step===2){
    if(mode()==='network'){
      if($('password').value.length<12)throw Error(tr('Le mot de passe doit comporter au moins 12 caractères.','Password must have at least 12 characters.'));
      if($('password').value!==$('confirmation').value)throw Error(tr('Les deux mots de passe sont différents.','Passwords do not match.'));
      if(!['hostname','cert','key'].every(id=>$(id).value.trim()))throw Error(tr('Renseignez le nom réseau, le certificat et la clé privée.','Enter the network name, certificate and private key.'));
    }
    return go(3);
  }
  const payload={mode:mode(),root:$('root').value,create:$('create').checked};
  if(mode()==='network')for(const id of ['hostname','cert','key','password','confirmation'])payload[id]=$(id).value;
  await api('finish',payload);
  finishScreen('finished');
  await monitorStartup();
});
refresh();
(async()=>{try{info=await api('info');if(info.portable){document.querySelector('[name=mode][value=local]').checked=true;const network=document.querySelector('[name=mode][value=network]');network.disabled=true;network.closest('label').hidden=true;document.querySelector('[data-t=netNote]').hidden=true;document.getElementById('portableNote').hidden=false;}$('root').value=info.default_root;for(const drive of info.drives){const b=document.createElement('button');b.className='secondary';b.type='button';b.textContent=drive;b.onclick=()=>action(()=>browse(drive));$('drives').append(b);}refresh();heartbeatTimer=setInterval(heartbeat,20000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)heartbeat();});}catch(e){showError(tr('Lien de configuration invalide ou expiré. Relancez LibreGED.','Invalid or expired setup link. Restart LibreGED.'));}})();
