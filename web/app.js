'use strict';
// LibreGED NG : frontend sans dépendances, sans exécution de HTML utilisateur.
const $=id=>document.getElementById(id);
const state={csrf:'',root:'',selected:null,folder:'',opened:new Set(['']),cache:new Map(),search:false,searchTimer:null,jobTimer:null,jobPolling:false,indexSyncPending:false,theme:localStorage.getItem('libreged-theme')||'light',lang:localStorage.getItem('libreged-lang')||'fr',network:false,features:{},previewSeq:0,searchSeq:0,navigationSeq:0,treeSeq:0,countSeq:0,countItems:null,searchCount:null,mainTab:'preview',user:{username:'admin',admin:true},tagStats:[],inheritedTags:[]};
// Préférences de confort : locales au navigateur, jamais utilisées comme autorisations serveur.
const NATIVE_OPEN_EXTS=new Set(['.pdf','.doc','.docx','.xls','.xlsx','.xlsm','.ppt','.pptx','.odt','.ods','.odp','.rtf','.txt','.csv','.md','.eml','.jpg','.jpeg','.png','.gif','.bmp','.tif','.tiff','.webp']);
const MACRO_ENABLED_EXTS=new Set(['.xlsm']);
const UI_PREFS_KEY='libreged-ng-preferences';
const UI_PREFS_DEFAULT={tagLayout:'sphere',animations:true,filenameScroll:true,scanDevice:'',scanSource:'auto',scanResolution:'300',scanColor:'auto',scanFormat:'pdf',scanPages:1};
function loadUIPreferences(){
  let value={};
  try{value=JSON.parse(localStorage.getItem(UI_PREFS_KEY)||'{}')||{};}catch(_e){}
  if(!value||typeof value!=='object'||Array.isArray(value))value={};
  const prefs={...UI_PREFS_DEFAULT};
  for(const key of ['animations','filenameScroll'])if(typeof value[key]==='boolean')prefs[key]=value[key];
  const enumValues={tagLayout:['sphere','list'],scanSource:['auto','flatbed','adf'],scanResolution:['150','200','300','600'],scanColor:['auto','color','gray','lineart'],scanFormat:['pdf','png']};
  for(const [key,accepted] of Object.entries(enumValues))if(accepted.includes(String(value[key])))prefs[key]=String(value[key]);
  if(typeof value.scanDevice==='string'&&value.scanDevice.length<240)prefs.scanDevice=value.scanDevice;
  if(Number.isInteger(value.scanPages)&&value.scanPages>=1&&value.scanPages<=20)prefs.scanPages=value.scanPages;
  return prefs;
}
const uiPrefs=loadUIPreferences();
function saveUIPreferences(){try{localStorage.setItem(UI_PREFS_KEY,JSON.stringify(uiPrefs));}catch(_e){}}
function setUIPreference(key,value){
  if(!(key in UI_PREFS_DEFAULT))return;
  uiPrefs[key]=value;saveUIPreferences();
  if(key==='filenameScroll')document.documentElement.classList.toggle('no-filename-scroll',!value);
  if(key==='animations'){if(tagSphere){tagSphere.destroy();tagSphere=null;}renderTagCloud(state.tagStats);}
  if(key==='tagLayout'){tagCloudMode=value;renderTagCloud(state.tagStats);}
}
function initializeUIPreferences(){
  document.documentElement.classList.toggle('no-filename-scroll',!uiPrefs.filenameScroll);
  tagCloudMode=uiPrefs.tagLayout;
}
const allowedThemes=['light','dark','brown','twilight','ocean','forest','sunset','rose','arctic','slate','midnight','sepia'];
const names={fr:{library:'Bibliothèque',search:'Ex. : Certificat + toto + scolarité + 2023',newFolder:'Nouveau dossier',import:'Importer des fichiers',folderImport:'Importer un dossier',searchNo:'Aucun résultat',home:'Documents',saved:'Métadonnées enregistrées',choose:'Sélectionnez un document dans l’arborescence.',empty:'Ce dossier est vide.',confirmDelete:'Cet élément et son contenu seront déplacés vers la corbeille. Confirmer ?',network:'Mode réseau'},en:{library:'Library',search:'e.g. Certificate + school + 2023',newFolder:'New folder',import:'Import files',folderImport:'Import a folder',searchNo:'No results',home:'Documents',saved:'Metadata saved',choose:'Select a document in the folder tree.',empty:'This folder is empty.',confirmDelete:'This item and its contents will be moved to the recycle bin. Continue?',network:'Network mode'}};
const t=(name)=>names[state.lang]?.[name]||names.fr[name]||name;
function svg(name){const s=document.createElementNS('http://www.w3.org/2000/svg','svg');const u=document.createElementNS('http://www.w3.org/2000/svg','use');u.setAttribute('href','#i-'+name);s.append(u);return s;}
function el(tag,className,text){const e=document.createElement(tag);if(className)e.className=className;if(text!==undefined)e.textContent=text;return e;}
const PASSWORD_MIN_LENGTH=8;
// Les aides sont flottantes au niveau de la modale, pas dans son panneau défilant.
// Leur position est recalculée et limitée à la fenêtre (haut/bas, gauche/droite).
let currentHelpTip=null;
let helpTipBubble=null;
function hideHelpTip(){
  if(!currentHelpTip)return;
  currentHelpTip.button.removeAttribute('aria-describedby');
  currentHelpTip.button.setAttribute('aria-expanded','false');
  if(helpTipBubble)helpTipBubble.hidden=true;
  currentHelpTip=null;
}
function showHelpTip(button,text,pin=false){
  if(currentHelpTip?.button===button&&currentHelpTip.pinned&&pin){hideHelpTip();return;}
  if(currentHelpTip?.button===button&&!pin)return;
  hideHelpTip();
  if(!helpTipBubble){
    helpTipBubble=el('div','app-help-tooltip');
    helpTipBubble.id='libreged-active-help-tip';
    helpTipBubble.setAttribute('role','tooltip');
  }
  const host=button.closest('dialog[open]')||document.body;
  if(helpTipBubble.parentNode!==host)host.append(helpTipBubble);
  helpTipBubble.textContent=text;
  helpTipBubble.hidden=false;
  button.setAttribute('aria-describedby',helpTipBubble.id);
  button.setAttribute('aria-expanded','true');
  currentHelpTip={button,pinned:pin};
  // Prendre la taille réelle de la bulle, puis la rabattre dans la fenêtre.
  const rect=button.getBoundingClientRect();
  const margin=12,gap=10;
  const maxWidth=Math.max(150,window.innerWidth-margin*2);
  helpTipBubble.style.maxWidth=Math.min(340,maxWidth)+'px';
  helpTipBubble.style.left='0px';helpTipBubble.style.top='0px';
  const width=helpTipBubble.offsetWidth,height=helpTipBubble.offsetHeight;
  const left=Math.max(margin,Math.min(window.innerWidth-margin-width,rect.left+rect.width/2-width/2));
  const below=rect.bottom+gap;
  const above=rect.top-gap-height;
  const top=below+height<=window.innerHeight-margin?below:
    above>=margin?above:Math.max(margin,Math.min(window.innerHeight-margin-height,below));
  helpTipBubble.style.left=Math.round(left)+'px';
  helpTipBubble.style.top=Math.round(top)+'px';
}
function infoTip(text,label='Informations'){
  const wrap=el('span','info-tip');
  const button=el('button','info-tip-button','i');button.type='button';
  button.setAttribute('aria-label',label);button.setAttribute('aria-expanded','false');
  button.addEventListener('mouseenter',()=>showHelpTip(button,text));
  button.addEventListener('mouseleave',()=>{if(currentHelpTip?.button===button&&!currentHelpTip.pinned)hideHelpTip();});
  button.addEventListener('focus',()=>showHelpTip(button,text));
  button.addEventListener('blur',()=>{if(currentHelpTip?.button===button&&!currentHelpTip.pinned)hideHelpTip();});
  button.addEventListener('click',event=>{event.preventDefault();showHelpTip(button,text,true);});
  wrap.append(button);return wrap;
}
document.addEventListener('keydown',event=>{if(event.key==='Escape')hideHelpTip();});
document.addEventListener('pointerdown',event=>{if(currentHelpTip&&!currentHelpTip.button.contains(event.target))hideHelpTip();},true);
document.addEventListener('scroll',()=>hideHelpTip(),true);
if(typeof window!=='undefined')window.addEventListener('resize',()=>hideHelpTip());
function sectionHeading(title,tip=''){const row=el('div','section-heading');row.append(el('h3','',title));if(tip)row.append(infoTip(tip,title));return row;}
function enhancePasswordInput(input,label='Afficher ou masquer le mot de passe'){
  if(!input||input.dataset.enhanced==='yes')return input;
  const wrap=el('div','password-field');input.parentNode?.insertBefore(wrap,input);wrap.append(input);
  const toggle=el('button','password-toggle');toggle.type='button';toggle.setAttribute('aria-pressed','false');
  const icon=svg('eye');icon.setAttribute('aria-hidden','true');toggle.append(icon);
  const update=()=>{
    const showing=input.type==='text';const action=state.lang==='en'?(showing?'Hide password':'Show password'):(showing?'Masquer le mot de passe':'Afficher le mot de passe');
    toggle.title=action;toggle.setAttribute('aria-label',action);
    toggle.setAttribute('aria-pressed',String(showing));icon.querySelector('use').setAttribute('href',showing?'#i-eye-off':'#i-eye');
  };
  toggle.addEventListener('click',()=>{input.type=input.type==='password'?'text':'password';update();input.focus({preventScroll:true});});
  update();wrap.append(toggle);input.dataset.enhanced='yes';return input;
}
function prettySize(n){if(!Number.isFinite(n))return '—';if(n<1024)return n+' o';const units=['Ko','Mo','Go','To'];let i=-1;do{n/=1024;i++}while(n>=1024&&i<3);return n.toLocaleString(state.lang,{maximumFractionDigits:1})+' '+units[i];}
function prettyDate(t){return t?new Date(t*1000).toLocaleString(state.lang):'—';}
function join(a,b){return a?a+'/'+b:b;}
function parentOf(path){return path.includes('/')?path.slice(0,path.lastIndexOf('/')):'';}
function dirname(path){return path?path.split('/').pop():'Documents';}

// Le nom reste tronqué au repos, mais défile si (et seulement si) il dépasse
// la largeur disponible. Le badge du type de document reste immobile.
// ResizeObserver couvre notamment le redimensionnement de la barre latérale.
function updateFilenameMarquee(label){
  if(!label)return;
  const rest=label.querySelector('.filename-rest');
  if(!rest)return;
  const overflow=Math.max(0,Math.ceil(rest.scrollWidth-rest.clientWidth));
  label.classList.toggle('filename-overflow',overflow>2);
  if(overflow>2){
    label.style.setProperty('--filename-travel',overflow+'px');
    // Vitesse régulière, pause à chaque extrémité et durée plafonnée.
    label.style.setProperty('--filename-duration',Math.min(32,Math.max(5,overflow/16+3))+'s');
  }
}
const filenameMarqueeObserver=typeof ResizeObserver==='function'
  ?new ResizeObserver(entries=>{
      for(const entry of entries)updateFilenameMarquee(entry.target);
    })
  :null;
function makeFilename(name,searchPath=null){
  const label=el('span','filename filename-marquee');
  label.title=name;
  label.append(el('span','filename-rest',name));
  const moving=el('span','filename-moving',name);
  moving.setAttribute('aria-hidden','true');
  label.append(moving);
  if(searchPath!==null)label.append(el('div','search-result-meta',searchPath));
  if(filenameMarqueeObserver)filenameMarqueeObserver.observe(label);
  else if(typeof requestAnimationFrame==='function')requestAnimationFrame(()=>updateFilenameMarquee(label));
  return label;
}
function parseTags(value){return [...new Set(String(value||'').split(',').map(v=>v.trim()).filter(Boolean))];}
function mergeTagLists(...lists){const result=[];const seen=new Set();for(const tag of lists.flat()){const key=tag.toLocaleLowerCase();if(!seen.has(key)){seen.add(key);result.push(tag);}}return result;}
function tagScaleClass(count,min,max){if(max<=min)return 'tag-scale-2';const ratio=(count-min)/(max-min);return 'tag-scale-'+(ratio>.82?5:ratio>.58?4:ratio>.34?3:ratio>.12?2:1);} 
function makeTagChip(tag,count=0,mode='plain'){
  const chip=el('button','tag-chip',tag);chip.type='button';
  if(mode==='cloud')chip.classList.add('tag-chip-cloud');
  if(mode==='inline')chip.classList.add('tag-chip-inline');
  if(mode==='detail')chip.classList.add('tag-chip-detail');
  if(count){const badge=el('span','tag-chip-count',String(count));chip.append(badge);chip.dataset.count=String(count);} 
  return chip;
}
function renderMetaTagsPreview(){
  const box=$('meta-tags-preview');if(!box)return;
  box.replaceChildren();
  const disabled=$('meta-tags').disabled;
  for(const tag of parseTags($('meta-tags').value)){
    const chip=el('span','tag-edit-chip');
    chip.append(el('span','tag-edit-label',tag));
    if(state.inheritedTags.some(inherited=>inherited.toLocaleLowerCase()===tag.toLocaleLowerCase())){
      chip.title=(state.lang==='en'?'Individual tag, also inherited from a parent folder':'Tag individuel, également hérité d’un dossier parent');
    }else{chip.title=(state.lang==='en'?'Tag specific to this item':'Tag propre à cet élément');}
    if(!disabled){
      const remove=el('button','tag-edit-remove','×');
      remove.type='button';remove.title=(state.lang==='en'?'Remove tag ':'Supprimer le tag ')+tag;
      remove.setAttribute('aria-label',(state.lang==='en'?'Remove tag ':'Supprimer le tag ')+tag);
      remove.addEventListener('click',()=>{
        setMetaTags(parseTags($('meta-tags').value).filter(x=>x.toLocaleLowerCase()!==tag.toLocaleLowerCase()));
        $('meta-tag-entry').focus();renderTagSuggestions();
      });
      chip.append(remove);
    }
    box.append(chip);
  }
}
function renderInheritedTags(){
  // Les tags hérités apparaissent au même endroit que les tags individuels.
  // Rien n'est écrit dans meta.tags : le calcul d'héritage reste dynamique.
  const box=$('meta-tags-preview');
  if(!box)return;
  const owned=new Set(parseTags($('meta-tags').value).map(tag=>tag.toLocaleLowerCase()));
  const alreadySeen=new Set(owned);
  const inherited=[];
  for(const tag of state.inheritedTags){
    const key=tag.toLocaleLowerCase();
    if(alreadySeen.has(key))continue;
    alreadySeen.add(key);inherited.push(tag);
    const chip=el('span','tag-edit-chip tag-inherited-chip');
    chip.title=(state.lang==='en'?'Tag inherited from a parent folder — cannot be edited here':'Tag hérité d’un dossier parent — non modifiable ici');
    chip.append(svg('lock'),el('span','tag-edit-label',tag));
    box.append(chip);
  }
  const hint=$('meta-tags-help');
  if(hint){
    hint.textContent=state.inheritedTags.length
      ?(state.lang==='en'?'Lock: tag inherited from parent folder · Individual tags can be edited here':'Cadenas : tag hérité du dossier parent · Tags individuels modifiables ici')
      :(state.lang==='en'?'Individual tags · Enter to add':'Tags individuels · Entrée pour ajouter');
  }
}
function populateMetadata(meta){
  state.inheritedTags=Array.isArray(meta.inherited_tags)?meta.inherited_tags:[];
  $('meta-author').value=meta.author||'';
  $('meta-tags').value=meta.tags||'';
  $('meta-tag-entry').value='';
  $('meta-version').value=meta.version||'';
  $('meta-comment').value=meta.comment||'';
  renderMetaTagsPreview();renderInheritedTags();
  if(state.mainTab==='details')renderFileDetails();
}
function setMetaTags(tags){
  const unique=[];const seen=new Set();
  for(const tag of tags){
    const text=String(tag).trim();const key=text.toLocaleLowerCase();
    if(!text||seen.has(key))continue;
    if((unique.join(', ').length+(unique.length?2:0)+text.length)>1000){toast('Limite de 1 000 caractères pour les tags.',true);break;}
    seen.add(key);unique.push(text);
  }
  $('meta-tags').value=unique.join(', ');
  renderMetaTagsPreview();renderInheritedTags();
  if(tagSuggestions.open)renderTagSuggestions();
  if(state.mainTab==='details')renderFileDetails();
}
function commitTagEntry(){
  const input=$('meta-tag-entry');if(input.disabled)return;
  const value=input.value.trim();if(!value)return;
  const proposed=parseTags(value).map(tag=>state.tagStats.find(x=>x.tag.toLocaleLowerCase()===tag.toLocaleLowerCase())?.tag||tag);
  setMetaTags([...parseTags($('meta-tags').value),...proposed]);
  input.value='';hideTagSuggestions();
}
// Suggestions de tags existants : aucune écriture automatique dans les métadonnées.
const tagSuggestions={open:false,active:-1,matches:[]};
function hideTagSuggestions(){
  const menu=$('meta-tag-suggestions');const input=$('meta-tag-entry');
  if(!menu||!input)return;
  menu.hidden=true;menu.replaceChildren();tagSuggestions.open=false;tagSuggestions.active=-1;tagSuggestions.matches=[];
  input.setAttribute('aria-expanded','false');input.removeAttribute('aria-activedescendant');
}
function positionTagSuggestions(){
  const menu=$('meta-tag-suggestions');if(!menu||menu.hidden)return;
  const anchor=$('tag-input-shell').getBoundingClientRect();
  const width=Math.max(170,Math.min(440,anchor.width,window.innerWidth-20));
  const lower=Math.max(0,window.innerHeight-anchor.bottom-12),upper=Math.max(0,anchor.top-12);
  const estimated=Math.min(254,48+tagSuggestions.matches.length*36);
  const above=lower<Math.min(160,estimated)&&upper>lower;
  const available=above?upper:lower;
  const height=Math.min(estimated,Math.max(70,available-6));
  menu.style.width=width+'px';menu.style.maxHeight=height+'px';
  menu.style.left=Math.max(10,Math.min(anchor.left,window.innerWidth-width-10))+'px';
  menu.style.top=(above?Math.max(8,anchor.top-height-5):Math.min(window.innerHeight-height-8,anchor.bottom+5))+'px';
}
function updateTagSuggestionActive(index){
  const items=[...$('meta-tag-suggestions').querySelectorAll('.tag-suggestion-option')];
  if(!items.length)return;
  tagSuggestions.active=((index%items.length)+items.length)%items.length;
  items.forEach((item,i)=>{const active=i===tagSuggestions.active;item.classList.toggle('active',active);item.setAttribute('aria-selected',String(active));});
  const active=items[tagSuggestions.active];$('meta-tag-entry').setAttribute('aria-activedescendant',active.id);
  active.scrollIntoView({block:'nearest'});
}
function chooseExistingTag(tag){
  const input=$('meta-tag-entry');
  setMetaTags([...parseTags($('meta-tags').value),tag]);
  input.value='';hideTagSuggestions();input.focus();renderTagSuggestions();
}
function renderTagSuggestions(){
  const input=$('meta-tag-entry'),menu=$('meta-tag-suggestions');
  if(input.disabled||document.activeElement!==input){hideTagSuggestions();return;}
  const used=new Set(parseTags($('meta-tags').value).map(x=>x.toLocaleLowerCase()));
  const needle=input.value.trim().toLocaleLowerCase();
  tagSuggestions.matches=state.tagStats.filter(item=>{
    const tag=String(item.tag||'');return tag&&!used.has(tag.toLocaleLowerCase())&&tag.toLocaleLowerCase().includes(needle);
  }).slice(0,16);
  menu.replaceChildren();tagSuggestions.active=-1;
  if(!tagSuggestions.matches.length){hideTagSuggestions();return;}
  menu.append(el('div','tag-suggestion-caption',needle?'Tags correspondants':'Tags existants'));
  tagSuggestions.matches.forEach(({tag,count},index)=>{
    const option=el('button','tag-suggestion-option');
    option.type='button';option.id='tag-suggestion-'+index;
    option.setAttribute('role','option');option.setAttribute('aria-selected','false');option.tabIndex=-1;
    option.append(el('span','tag-suggestion-name',tag));
    if(count)option.append(el('span','tag-suggestion-count',String(count)));
    option.addEventListener('pointerdown',event=>event.preventDefault());
    option.addEventListener('click',()=>chooseExistingTag(tag));
    menu.append(option);
  });
  menu.hidden=false;tagSuggestions.open=true;input.setAttribute('aria-expanded','true');
  input.removeAttribute('aria-activedescendant');
  positionTagSuggestions();
}
// Sphère de tags : modèle 3D natif, sans jQuery ni dépendance externe.
// Les tags restent de vrais boutons accessibles au clavier.
let tagSphere=null;
let tagCloudMode=uiPrefs.tagLayout;
const reduceTagMotion=typeof window!=='undefined'&&typeof window.matchMedia==='function'
  ?window.matchMedia('(prefers-reduced-motion: reduce)')
  :{matches:false,addEventListener(){},removeEventListener(){}};
function applyTagFilter(tag){
  const filter=$('tag-filter');tag=tag||'';
  // Un tag affiché reste sélectionnable même si la liste vient d'être actualisée.
  if(tag&&![...filter.options].some(option=>option.value===tag)){
    const option=el('option','',tag);option.value=tag;filter.append(option);
  }
  filter.value=tag;
  clearTimeout(state.searchTimer);state.searchTimer=null;
  renderTagCloud(state.tagStats);return performSearch();
}
function renderTagCloud(stats=[]){
  const root=$('tag-cloud'),reset=$('btn-clear-tag-cloud'),mode=$('btn-tag-display');
  if(!root||!reset||!mode)return;
  const current=$('tag-filter').value||'';
  reset.hidden=!current;
  const asList=tagCloudMode==='list';
  mode.title=asList?(state.lang==='en'?'Show tags as a sphere':'Afficher les tags en sphère'):(state.lang==='en'?'Show tags as a list':'Afficher les tags en liste');
  mode.setAttribute('aria-label',mode.title);
  mode.setAttribute('aria-pressed',String(asList));
  mode.querySelector('use')?.setAttribute('href',asList?'#i-globe':'#i-list');
  const limited=stats.slice(0,36);
  const key=JSON.stringify(limited.map(x=>[x.tag,x.count]))+'|'+tagCloudMode+'|'+state.lang;
  // Changement de sélection : ne pas interrompre ni remettre à zéro la rotation.
  if(tagSphere&&tagSphere.key===key&&root.firstChild){
    for(const button of root.querySelectorAll('.tag-chip-cloud')){
      const selected=button.dataset.tag===current;
      button.classList.toggle('active',selected);
      button.setAttribute('aria-pressed',String(selected));
    }
    return;
  }
  if(tagSphere){tagSphere.destroy();tagSphere=null;}
  root.replaceChildren();
  root.classList.toggle('tag-cloud-sphere',!asList);
  root.classList.toggle('tag-cloud-list',asList);
  root.setAttribute('aria-label',asList?(state.lang==='en'?'Available tags':'Tags disponibles'):(state.lang==='en'?'Animated three-dimensional tag cloud':'Nuage de tags animé en trois dimensions'));
  if(!limited.length){root.append(el('span','tag-cloud-empty',(state.lang==='en'?'No tags recorded':'Aucun tag enregistré')));return;}
  const max=Math.max(...limited.map(x=>x.count||1)),min=Math.min(...limited.map(x=>x.count||1));
  const nodes=[];
  for(const item of limited){
    const chip=makeTagChip(item.tag,item.count,'cloud');
    chip.dataset.tag=item.tag;
    chip.classList.add(tagScaleClass(item.count||1,min,max));
    chip.classList.toggle('active',current===item.tag);
    chip.setAttribute('aria-pressed',String(current===item.tag));
    chip.title=`${item.tag} · ${item.count} ${state.lang==='en'?'document(s)':'document(s)'}`;
    chip.addEventListener('click',()=>applyTagFilter($('tag-filter').value===item.tag?'':item.tag));
    root.append(chip);nodes.push(chip);
  }
  if(asList){tagSphere={key,destroy(){}};return;}
  // Pas d'animation 3D en arrière-plan lorsque le volet est replié.
  if($('tag-cloud-panel')?.classList.contains('tags-collapsed'))return;
  tagSphere=createTagSphere(root,nodes,key);
}
function createTagSphere(root,nodes,key){
  const n=nodes.length;
  const golden=Math.PI*(3-Math.sqrt(5));
  const positions=nodes.map((_,i)=>{
    const y=1-2*(i+.5)/n, r=Math.sqrt(Math.max(0,1-y*y)),a=i*golden;
    return {x:Math.cos(a)*r,y,z:Math.sin(a)*r};
  });
  let yaw=.42,pitch=-.18,raf=0,previous=0,hover=false,drag=null,disposed=false,visible=true;
  let width=0,height=0;
  const reduce=()=>reduceTagMotion.matches||!uiPrefs.animations;
  function paint(){
    if(disposed)return;
    width=root.clientWidth||280;height=root.clientHeight||220;
    const radius=Math.max(28,Math.min(113,(width-102)/2,(height-42)/2));
    const cx=width/2,cy=height/2,cosY=Math.cos(yaw),sinY=Math.sin(yaw),cosP=Math.cos(pitch),sinP=Math.sin(pitch);
    for(let i=0;i<n;i++){
      const p=positions[i];
      const x=p.x*cosY+p.z*sinY,z=-p.x*sinY+p.z*cosY;
      const y=p.y*cosP-z*sinP,depth=p.y*sinP+z*cosP;
      const t=(depth+1)/2;
      const scale=.72+.35*t;
      const px=n===1?cx:cx+x*radius*(.78+.2*t),py=n===1?cy:cy+y*radius*(.80+.15*t);
      const node=nodes[i];
      node.style.left=px+'px';node.style.top=py+'px';
      node.style.transform=`translate(-50%, -50%) scale(${n===1?1:scale.toFixed(3)})`;
      node.style.opacity=n===1?'1':(.38+.62*t).toFixed(3);
      node.style.zIndex=String(Math.round(t*100));
      // Tout tag visible est cliquable, quelle que soit sa profondeur.
      node.style.pointerEvents='auto';
    }
  }
  function frame(now){
    raf=0;
    if(disposed||document.hidden||!visible||reduce())return;
    if(previous&&!hover&&!drag){const delta=Math.min(60,now-previous);yaw+=delta*.00025;pitch+=delta*.000075;}
    previous=now;paint();raf=requestAnimationFrame(frame);
  }
  function start(){if(n>1&&!raf&&!disposed&&!document.hidden&&visible&&!reduce()){previous=0;raf=requestAnimationFrame(frame);}else paint();}
  function stop(){if(raf)cancelAnimationFrame(raf);raf=0;previous=0;}
  function visibility(){if(document.hidden)stop();else start();}
  function motion(){if(reduce()){stop();paint();}else start();}
  function enter(){hover=true;stop();paint();}
  function leave(){hover=false;start();}
  function down(event){
    if(event.button!==0)return;
    suppressClick=false;
    drag={id:event.pointerId,x:event.clientX,y:event.clientY,startX:event.clientX,startY:event.clientY,moved:false};
  }
  function move(event){
    if(!drag||event.pointerId!==drag.id)return;
    const dx=event.clientX-drag.x,dy=event.clientY-drag.y;
    if(n>1&&(drag.moved||Math.hypot(event.clientX-drag.startX,event.clientY-drag.startY)>6)){drag.moved=true;yaw+=dx*.012;pitch=Math.max(-1.3,Math.min(1.3,pitch+dy*.012));paint();}
    drag.x=event.clientX;drag.y=event.clientY;
  }
  let suppressClick=false;
  function up(event){if(!drag||event.pointerId!==drag.id)return;suppressClick=drag.moved;drag=null;}
  function cancel(event){if(drag&&event.pointerId===drag.id){drag=null;suppressClick=false;}}
  function click(event){if(suppressClick){suppressClick=false;if(event.detail!==0){event.preventDefault();event.stopImmediatePropagation();}}}
  const observer=typeof ResizeObserver!=='undefined'?new ResizeObserver(paint):null;
  observer?.observe(root);
  const intersection=typeof IntersectionObserver!=='undefined'?new IntersectionObserver(entries=>{
    visible=Boolean(entries[0]?.isIntersecting);if(visible)start();else stop();
  },{threshold:.01}):null;
  intersection?.observe(root);
  root.addEventListener('pointerenter',enter);root.addEventListener('pointerleave',leave);
  root.addEventListener('pointerdown',down);root.addEventListener('click',click,true);
  window.addEventListener('pointermove',move);window.addEventListener('pointerup',up);
  window.addEventListener('pointercancel',cancel);
  document.addEventListener('visibilitychange',visibility);
  reduceTagMotion.addEventListener('change',motion);
  paint();start();
  return {key,destroy(){disposed=true;stop();observer?.disconnect();intersection?.disconnect();
    root.removeEventListener('pointerenter',enter);root.removeEventListener('pointerleave',leave);
    root.removeEventListener('pointerdown',down);root.removeEventListener('click',click,true);
    window.removeEventListener('pointermove',move);window.removeEventListener('pointerup',up);
    window.removeEventListener('pointercancel',cancel);
    document.removeEventListener('visibilitychange',visibility);reduceTagMotion.removeEventListener('change',motion);
  }};
}
function setStatus(value,error=false){$('status').textContent=value;$('state-dot').className='state-dot'+(error?' error':'');}
function toast(message,error=false){const item=el('div','toast'+(error?' error':''),message);$('toasts').append(item);setTimeout(()=>item.remove(),5000);}
// Un indicateur par opération ; jamais de pourcentage inventé.
const activeProgress=new Map();
const busyActions=new Set();
function beginProgress(key,title,detail='',delay=180){
  const previous=activeProgress.get(key);
  if(previous)previous.close();
  const node=el('div','progress-task indeterminate');
  node.setAttribute('role','status');
  const heading=el('div','progress-task-title');
  const label=el('span','progress-task-label',title);
  const percent=el('span','progress-task-percent','');
  heading.append(label,percent);
  const caption=el('div','progress-task-detail',detail);
  const track=el('div','progress-task-track');
  const fill=el('div','progress-task-fill');
  track.setAttribute('role','progressbar');track.setAttribute('aria-label',title);
  track.append(fill);node.append(heading,caption,track);
  let alive=true,finishTimer=null;
  const showTimer=setTimeout(()=>{if(alive)$('progress-stack').append(node);},delay);
  const task={
    update(value=null,details=undefined){
      if(!alive)return;
      if(details!==undefined)caption.textContent=details;
      const measured=typeof value==='number'&&Number.isFinite(value);
      node.classList.toggle('indeterminate',!measured);
      if(measured){const v=Math.max(0,Math.min(99,Math.round(value)));fill.style.width=v+'%';percent.textContent=v+' %';track.setAttribute('aria-valuenow',String(v));track.setAttribute('aria-valuemin','0');track.setAttribute('aria-valuemax','100');}
      else{fill.style.removeProperty('width');percent.textContent='';track.removeAttribute('aria-valuenow');track.removeAttribute('aria-valuemin');track.removeAttribute('aria-valuemax');}
    },
    finish(ok=true,details=''){
      if(!alive)return;
      if(details)caption.textContent=details;
      if(!node.isConnected){task.close();return;}
      node.classList.remove('indeterminate');node.classList.add(ok?'finished':'failed');
      fill.style.width=ok?'100%':'100%';percent.textContent=ok?'100 %':'Erreur';
      track.setAttribute('aria-valuenow',ok?'100':'0');
      finishTimer=setTimeout(()=>task.close(),ok?1600:4600);
      if(activeProgress.get(key)===task)activeProgress.delete(key);
    },
    close(){alive=false;clearTimeout(showTimer);clearTimeout(finishTimer);node.remove();if(activeProgress.get(key)===task)activeProgress.delete(key);}
  };
  activeProgress.set(key,task);
  return task;
}
async function runAction(key,title,detail,work){
  if(busyActions.has(key))throw Error('Cette opération est déjà en cours.');
  busyActions.add(key);
  const progress=beginProgress('action-'+key,title,detail);
  try{const result=await work(progress);progress.finish(true,'Opération terminée');return result;}
  catch(error){progress.finish(false,error.message);throw error;}
  finally{busyActions.delete(key);}
}
function uploadRequest(file,folder,onBytes){
  return new Promise((resolve,reject)=>{
    const xhr=new XMLHttpRequest();
    const url='/api/upload?folder='+encodeURIComponent(folder)+'&name='+encodeURIComponent(file.name)+'&defer_index=1';
    xhr.open('POST',url,true);
    xhr.withCredentials=true;
    xhr.setRequestHeader('X-LibreGED-CSRF',state.csrf);
    xhr.setRequestHeader('Content-Type','application/octet-stream');
    xhr.upload.onprogress=e=>{if(e.lengthComputable)onBytes(Math.min(file.size,e.loaded));};
    xhr.onerror=()=>reject(Error('Connexion interrompue pendant le transfert'));
    xhr.onabort=()=>reject(Error('Transfert interrompu'));
    xhr.onload=()=>{
      let payload={};try{payload=JSON.parse(xhr.responseText||'{}');}catch(e){}
      if(xhr.status>=200&&xhr.status<300)resolve(payload);
      else {if(xhr.status===401){state.csrf='';updateSessionButton(false);$('auth-overlay').hidden=false;}reject(Error(payload.error||('Erreur HTTP '+xhr.status)));}
    };
    xhr.send(file);
  });
}
async function api(path,options={}){
  const init={credentials:'same-origin',...options};
  if(init.method && init.method.toUpperCase()!=='GET'){
    init.headers={'X-LibreGED-CSRF':state.csrf,...(init.headers||{})};
    if(init.json!==undefined){init.headers['Content-Type']='application/json';init.body=JSON.stringify(init.json);delete init.json;}
  }
  let response;
  try{response=await fetch('/api/'+path,init);}catch(e){throw Error('Serveur indisponible : '+e.message);}
  const data=await response.json().catch(()=>({}));
  if(!response.ok){if(response.status===401){state.csrf='';updateSessionButton(false);$('auth-overlay').hidden=false;}throw Error(data.error||('Erreur HTTP '+response.status));}
  return data;
}
async function bootstrap(){
  applyTheme(state.theme);
  try{
    const r=await fetch('/api/bootstrap',{credentials:'same-origin'});
    if(r.status===401){state.network=true;state.csrf='';$('btn-add').hidden=true;hideToolbarMenu();hideContextMenu();updateSessionButton(false);$('auth-overlay').hidden=false;$('auth-username').value=localStorage.getItem('libreged-last-user')||'';setStatus((state.lang==='en'?'Authentication required':'Authentification requise'));return;}
    if(!r.ok)throw Error('Initialisation serveur impossible');
    const info=await r.json();state.csrf=info.csrf;state.root=info.root;state.network=info.network;state.features=info.features||{};state.version=info.version||'0.1.43';state.user=info.user||{username:'admin',admin:true};
    $('root-label').textContent=info.root;
    $('auth-overlay').hidden=true;
    const admin=Boolean(state.user.admin);
    const canDeposit=admin||state.user.role==='contributor';
    state.selected=null;state.search=false;state.opened=new Set(['']);
    state.cache.clear();clearMetadata();setActions(false);
    $('search').value='';$('tag-filter').value='';
    $('btn-accounts').hidden=!admin;
    updateSessionButton(true);
    for(const id of ['btn-create','btn-import','btn-folder-import','btn-scan'])$(id).hidden=!canDeposit;
    $('btn-add').hidden=!canDeposit;
    hideToolbarMenu();
    for(const id of ['btn-reindex','btn-stats','btn-trash','btn-logs'])$(id).hidden=!admin;
    $('btn-options').hidden=false;
    setStatus((state.lang==='en'?'Library connected · ':'Bibliothèque connectée · ')+state.user.username);
    state.opened.add('');
    await Promise.all([refreshTree(),refreshTags()]);
    if(admin)watchIndex();
  }catch(e){setStatus(e.message,true);toast(e.message,true);}
}
// Thèmes personnels conservés uniquement dans le navigateur courant.
const CUSTOM_STORAGE='libreged-personal-themes';
const colorKeys=['background','surface','ink','accent'];
const validHex=value=>typeof value==='string'&&/^#[0-9a-fA-F]{6}$/.test(value);
function loadCustomThemes(){
  try{const data=JSON.parse(localStorage.getItem(CUSTOM_STORAGE)||'{}');if(!data||typeof data!=='object'||Array.isArray(data))return {};
    const clean={};
    for(const [id,item] of Object.entries(data).slice(0,32)){
      if(!/^[a-z0-9_-]{4,40}$/.test(id)||!item||typeof item.name!=='string')continue;
      if(!colorKeys.every(k=>validHex(item[k])))continue;
      clean[id]={name:item.name.slice(0,42),mode:item.mode==='dark'?'dark':'light'};
      for(const key of colorKeys)clean[id][key]=item[key];
    }return clean;
  }catch(e){return {};}
}
let customThemes=loadCustomThemes();
function saveCustomThemes(){localStorage.setItem(CUSTOM_STORAGE,JSON.stringify(customThemes));}
function mixHex(a,b,t){
  const A=a.slice(1),B=b.slice(1);let out='#';
  for(let i=0;i<6;i+=2)out+=Math.round(parseInt(A.slice(i,i+2),16)*(1-t)+parseInt(B.slice(i,i+2),16)*t).toString(16).padStart(2,'0');
  return out;
}
function applyCustomColors(profile){
  const bg=profile.background,surface=profile.surface,ink=profile.ink,accent=profile.accent;
  const props={bg,surface,ink,accent,
    surface2:mixHex(surface,bg,.42),line:mixHex(surface,ink,profile.mode==='dark'?.22:.13),
    muted:mixHex(ink,bg,.50), 'accent-hover':mixHex(accent,profile.mode==='dark'?'#ffffff':'#000000',.18),
    'accent-soft':mixHex(surface,accent,.10),selected:mixHex(surface,accent,.20),hover:mixHex(surface,accent,.07)};
  for(const [key,value] of Object.entries(props))document.documentElement.style.setProperty('--'+key,value);
}
function updateLogo(){
  const dark=document.documentElement.dataset.theme==='dark'||['brown','twilight','ocean','forest','sunset','rose','slate','midnight'].includes(state.theme);
  $('logo').src='/assets/'+(dark?'logo-dark.png':'logo.png');
  const welcome=document.querySelector('.welcome img');if(welcome)welcome.src=$('logo').src;
}
function applyTheme(theme){
  const personal=theme.startsWith('custom:')?customThemes[theme.slice(7)]:null;
  if(!allowedThemes.includes(theme)&&!personal)theme='light';
  state.theme=theme;localStorage.setItem('libreged-theme',theme);
  const base=personal?personal.mode:theme;
  document.documentElement.dataset.theme=base;
  for(const key of ['bg','surface','surface2','line','ink','muted','accent','accent-hover','accent-soft','selected','hover'])document.documentElement.style.removeProperty('--'+key);
  if(personal)applyCustomColors(personal);
  updateLogo();
}
function userDisplayName(user){return (user?.display_name||'').trim()||user?.username||'Utilisateur';}
function avatarElement(user,large=false,temporaryPhoto=''){
  const avatar=el('span','user-avatar avatar-'+(user?.avatar_color||'blue')+(large?' user-avatar-large':''));
  avatar.setAttribute('aria-hidden','true');
  if((user?.avatar_style==='photo'&&user.has_photo)||temporaryPhoto){
    const picture=el('img');picture.alt='';
    picture.src=temporaryPhoto||'/api/avatar?username='+encodeURIComponent(user.username)+'&v='+Date.now();
    avatar.append(picture);
  }else if(user?.avatar_style==='symbol')avatar.textContent=user.avatar_symbol||'👤';
  else avatar.textContent=[...userDisplayName(user)][0]?.toLocaleUpperCase()||'?';
  return avatar;
}
function updateSessionButton(connected){
  const button=$('btn-session');button.hidden=!state.network;
  if(!state.network)return;
  const avatar=$('session-avatar'),icon=button.querySelector('svg');
  avatar.replaceChildren();
  button.classList.toggle('avatar-only',connected);
  if(connected){avatar.append(avatarElement(state.user));avatar.hidden=false;icon.hidden=true;}
  else {avatar.hidden=true;icon.hidden=false;icon.querySelector('use').setAttribute('href','#i-login');}
  $('session-label').textContent=connected?userDisplayName(state.user):(state.lang==='en'?'Log in':'Connexion');
  button.title=connected?(state.lang==='en'?'My profile and sign out':'Mon profil et déconnexion'):(state.lang==='en'?'Log in':'Se connecter');
  button.setAttribute('aria-label',button.title);
}
function applyLanguage(lang){
  state.lang=lang==='en'?'en':'fr';localStorage.setItem('libreged-lang',state.lang);
  updateSessionButton(Boolean(state.csrf));
  document.documentElement.lang=state.lang;
  $('library-title').textContent=t('library');$('search').placeholder=t('search');
  const tr=(fr,en)=>state.lang==='en'?en:fr;
  const textLabels={ 'tab-preview':['Aperçu','Preview'],'tab-details':['Fiche document','Document details'],'tab-metadata':['Métadonnées','Metadata'],'meta-empty':['Sélectionnez un document ou un dossier pour afficher ses métadonnées.','Select a document or folder to display its metadata.'],'meta-tags-help':['Tags individuels · Entrée pour ajouter','Individual tags · Enter to add']};
  for(const [id,pair] of Object.entries(textLabels)){const node=$(id);if(node)node.textContent=tr(...pair);}
  const filter=$('tag-filter');if(filter?.options?.[0])filter.options[0].textContent=tr('Tous les tags','All tags');
  const titles={'btn-global-menu':['Menu général','Main menu'],'btn-accounts':['Comptes et accès','Accounts and access'],'btn-stats':['Statistiques','Statistics'],'btn-trash':['Corbeille','Recycle bin'],'btn-backups':['Sauvegarde et restauration','Backup and restore'],'btn-logs':['Journal des événements','Event log'],'btn-options':['Préférences','Preferences'],'btn-info':['Informations LibreGED NG','About LibreGED NG'],'btn-create':['Nouveau dossier','New folder'],'btn-scan':['Numériser un document','Scan a document'],'btn-import':['Importer des fichiers','Import files'],'btn-reindex':['Réindexer les documents sans changer de dossier','Reindex documents without changing folder'],'btn-more':['Actions sur la sélection','Selection actions'],'btn-copy':['Copier le chemin','Copy path'],'btn-rename':['Renommer','Rename'],'btn-move':['Déplacer','Move'],'btn-delete':['Supprimer','Delete'],'btn-folder-color':['Changer la couleur du dossier','Change folder color'],'btn-print':['Ouvrir pour impression','Open for printing'],'btn-download':['Télécharger le fichier','Download file'],'clear-search':['Effacer','Clear'],'splitter':['Redimensionner le panneau','Resize panel'],'content-close':['Fermer','Close'],'tag-filter':['Filtrer par tag','Filter by tag']};
  for(const [id,pair] of Object.entries(titles)){const node=$(id);if(node){node.title=tr(...pair);node.setAttribute('aria-label',node.title);}}
  const placeholders={'meta-author':["Nom de l’auteur",'Author name'],'meta-tag-entry':['Ajouter un tag…','Add a tag…'],'meta-version':['Ex. : 1.0','e.g. 1.0'],'meta-comment':['Notes associées à ce document','Notes for this document']};
  for(const [id,pair] of Object.entries(placeholders)){const node=$(id);if(node)node.placeholder=tr(...pair);}
  const staticLabels={'.meta-author-field .meta-label':['Auteur','Author'],'.meta-comment .meta-label':['Commentaires','Comments'],'#generic-modal .modal-actions .secondary':['Annuler','Cancel'],'#auth-form h2':['Connexion à LibreGED NG','Sign in to LibreGED NG'],'#auth-form > p:not(.auth-error)':['Identifiez-vous pour accéder aux dossiers autorisés.','Sign in to access your authorized folders.'],'#auth-form button[type=submit]':['Se connecter','Sign in']};
  for(const [selector,pair] of Object.entries(staticLabels)){const node=document.querySelector(selector);if(node)node.textContent=tr(...pair);}
  if(!state.selected){for(const [id,pair] of Object.entries({'preview-title':['Bienvenue dans LibreGED NG','Welcome to LibreGED NG'],'preview-subtitle':['Sélectionnez un document dans votre bibliothèque.','Select a document in your library.']})){const node=$(id);if(node)node.textContent=tr(...pair);}}
  if($('breadcrumbs')){if(state.search)$('breadcrumbs').replaceChildren(el('span','',tr('Résultats de recherche','Search results')));else setCrumbs(currentFolderPath());}
  if($('details-stage'))renderFileDetails();
  if($('meta-tags-preview')){renderMetaTagsPreview();renderInheritedTags();}
  const welcome=document.querySelector('.welcome');if(welcome){welcome.querySelector('h2').textContent=tr('Bienvenue dans LibreGED NG','Welcome to LibreGED NG');welcome.querySelector('p').textContent=tr('Choisissez un document dans l’arborescence pour afficher son aperçu.','Choose a document in the folder tree to preview it.');}
  if(state.selected){const item=state.selected;$('preview-subtitle').textContent=item.folder?tr('Dossier documentaire','Document folder'):item.path+' · '+prettySize(item.size)+' · '+prettyDate(item.modified);}
  if($('meta-help'))$('meta-help').textContent=state.selected?.folder?tr('Ces tags s’appliquent automatiquement aux documents du dossier et de ses sous-dossiers.','These tags automatically apply to documents in this folder and its subfolders.'):tr('Les tags hérités suivent le dossier, les tags individuels restent attachés au fichier.','Inherited tags follow the folder; individual tags remain attached to the file.');
  if(state.selected?.folder&&document.querySelector('.folder-preview'))void previewFolder(state.selected,state.previewSeq);
  if($('btn-save')){const node=$('btn-save');for(const child of node.childNodes||[])if(child.nodeType===3)child.textContent=' '+tr('Enregistrer','Save');}
  const currentStatus=$('status');if(currentStatus){const value=currentStatus.textContent;const connected=value.match(/^(?:Bibliothèque connectée|Library connected) · (.*)$/);if(connected)currentStatus.textContent=tr('Bibliothèque connectée','Library connected')+' · '+connected[1];else if(['Authentification requise','Authentication required'].includes(value))currentStatus.textContent=tr('Authentification requise','Authentication required');}
  if(state.tagStats&&$('tag-cloud'))renderTagCloud(state.tagStats);


  const resetLabel=state.lang==='en'?'Refresh display — clear filters and return to library root':'Rafraîchir l’affichage — RAZ des recherches, filtres et navigation';
  const resetButton=$('btn-reset-view');if(resetButton){resetButton.title=resetLabel;resetButton.setAttribute('aria-label',resetLabel);}
  $('btn-global-menu').querySelector('span').textContent=state.lang==='en'?'Menu':'Menu';
  $('btn-add').querySelector('span').textContent=state.lang==='en'?'Library':'Bibliothèque';
  $('btn-add').title=state.lang==='en'?'Library menu':'Menu de la bibliothèque';$('btn-add').setAttribute('aria-label',$('btn-add').title);
  $('btn-more').querySelector('span').textContent=state.lang==='en'?'Actions':'Actions';
  $('btn-folder-import').textContent=t('folderImport');
  $('selection-status').textContent=state.selected?state.selected.path:t('choose');
  if(state.search&&state.searchCount!==null)$('file-count').textContent=formatSearchCount(state.searchCount);
  else if(!state.search&&state.countItems?.path===currentFolderPath())$('file-count').textContent=formatFolderCount(state.countItems.items);
}
function currentFolderPath(item=state.selected){return !item?'':(item.folder?item.path:parentOf(item.path));}
function formatFolderCount(items){
  const folders=items.filter(item=>item.folder).length;
  const files=items.length-folders;
  if(state.lang==='en')return folders+' folder'+(folders===1?'':'s')+' · '+files+' file'+(files===1?'':'s');
  return folders+' dossier'+(folders===1?'':'s')+' · '+files+' fichier'+(files===1?'':'s');
}
function formatSearchCount(n){return n+' '+(state.lang==='en'?(n===1?'result':'results'):(n===1?'résultat':'résultats'));}
// Compte uniquement les éléments directement contenus dans le dossier affiché.
// Le numéro de requête évite qu'une réponse tardive écrase le nouveau dossier.
async function updateFolderCount(path=currentFolderPath(),force=false){
  const seq=++state.countSeq;
  if(state.search)return;
  $('file-count').textContent=state.lang==='en'?'Reading folder…':'Lecture du dossier…';
  try{
    const items=await requestList(path,force);
    if(seq!==state.countSeq||state.search||path!==currentFolderPath())return;
    state.countItems={path,items};
    $('file-count').textContent=formatFolderCount(items);
  }catch(error){
    if(seq===state.countSeq&&!state.search){state.countItems=null;$('file-count').textContent=state.lang==='en'?'Count unavailable':'Comptage indisponible';}
  }
}

async function requestList(path,force=false){
  if(force)state.cache.delete(path);
  if(state.cache.has(path))return state.cache.get(path);
  // Mutualise les demandes simultanées du compteur, de l'arbre et de l'aperçu.
  const pending=api('list?path='+encodeURIComponent(path)).then(({items})=>items);
  state.cache.set(path,pending);
  try{
    const items=await pending;
    if(state.cache.get(path)===pending)state.cache.set(path,items);
    return items;
  }catch(error){
    if(state.cache.get(path)===pending)state.cache.delete(path);
    throw error;
  }
}
async function refreshTree({keepSearch=true}={}){
  state.cache.clear();
  if(keepSearch&&(state.search||$('search').value.trim()||$('tag-filter').value))return performSearch();
  const seq=++state.treeSeq;
  state.search=false;state.searchCount=null;
  ++state.countSeq;state.countItems=null;
  $('file-count').textContent=state.lang==='en'?'Reading folder…':'Lecture du dossier…';
  setCrumbs(currentFolderPath());
  const root=$('tree');root.replaceChildren();
  try{
    const items=await requestList('');
    if(seq!==state.treeSeq||state.search)return;
    if(!items.length)root.append(el('p','tree-empty',t('empty')));
    else await appendItems(root,items);
    if(seq===state.treeSeq&&!state.search)await updateFolderCount();
  }catch(e){if(seq===state.treeSeq&&!state.search){root.append(el('p','tree-empty',e.message));setStatus(e.message,true);$('file-count').textContent=(state.lang==='en'?'Count unavailable':'Comptage indisponible');}}
}
async function appendItems(container,items){
  for(const item of items){
    const wrap=el('div','tree-node');
    const row=el('div','tree-row'+(item.folder?' folder-row':'')+(state.selected?.path===item.path?' active':''));
    row.title=item.path;row.dataset.path=item.path;row.draggable=true;row.tabIndex=0;
    const twist=el('span','twisty'+(!item.folder?' empty':''));
    if(item.folder)twist.append(svg('chevr'));
    row.append(twist);
    const icon=svg(item.folder?'folder':'file');icon.classList.add('file-img');if(item.folder)paintFolderIcon(icon,item.color||'default');row.append(icon);
    row.append(item.folder?el('span','filename',item.name):makeFilename(item.name));
    if(item.folder&&item.restricted&&state.user.admin){const lock=svg('lock');lock.classList.add('folder-locked-mark');lock.setAttribute('aria-label','Accès restreint');row.append(lock);}
    if(!item.folder){const badge=el('span','ext-pill',item.ext?.replace('.','')||'DOC');row.append(badge);}
    row.addEventListener('click',async(e)=>{
      if(e.target.closest('.twisty')&&item.folder){await expandItem(wrap,row,item);return;}
      await selectItem(item);
      if(item.folder)await expandItem(wrap,row,item);
    });
    row.addEventListener('contextmenu',e=>{e.preventDefault();selectItem(item);showContextMenu(e.clientX,e.clientY,item);});
    row.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();selectItem(item);}if(e.key==='F10'&&e.shiftKey){e.preventDefault();selectItem(item);const rect=row.getBoundingClientRect();showContextMenu(rect.left+35,rect.top+20,item);}});
    row.addEventListener('dragstart',e=>{e.dataTransfer.setData('application/x-libreged-path',item.path);e.dataTransfer.effectAllowed='move';});
    if(item.folder){
      row.addEventListener('dragover',e=>{e.preventDefault();e.stopPropagation();row.classList.add('drag-over');});
      row.addEventListener('dragleave',e=>{if(!row.contains(e.relatedTarget))row.classList.remove('drag-over');});
      row.addEventListener('drop',async e=>{
        e.preventDefault();e.stopPropagation();row.classList.remove('drag-over');
        const src=e.dataTransfer.getData('application/x-libreged-path');
        if(src){if(src!==item.path)await doMove(src,join(item.path,dirname(src)));}
        else if(e.dataTransfer.files.length)await uploadFiles(e.dataTransfer.files,item.path);
      });
    }
    wrap.append(row);container.append(wrap);
    if(item.folder&&state.opened.has(item.path))await fillFolder(wrap,row,item);
  }
}
async function fillFolder(wrap,row,item){
  let holder=wrap.querySelector(':scope > .tree-children');
  if(holder)return;
  holder=el('div','tree-children');wrap.append(holder);row.classList.add('expanded');
  try{
    const items=await requestList(item.path);
    if(!items.length)holder.append(el('div','tree-empty',t('empty')));
    else await appendItems(holder,items);
  }catch(e){holder.append(el('div','tree-empty','Lecture impossible : '+e.message));}
}
async function expandItem(wrap,row,item){
  const holder=wrap.querySelector(':scope > .tree-children');
  if(holder){holder.remove();row.classList.remove('expanded');state.opened.delete(item.path);return;}
  state.opened.add(item.path);await fillFolder(wrap,row,item);
}
function highlightSelected(){document.querySelectorAll('.tree-row').forEach(row=>row.classList.toggle('active',row.dataset.path===state.selected?.path));}
function addCrumb(path,name){
  const bc=$('breadcrumbs');if(bc.children.length)bc.append(el('span','sep','›'));
  const crumb=el('span','',name);crumb.title=path;crumb.tabIndex=0;crumb.setAttribute('role','button');
  crumb.addEventListener('click',()=>{void openFolderInTree(path);});
  crumb.addEventListener('keydown',event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();void openFolderInTree(path);}});
  bc.append(crumb);
}
function setCrumbs(path){$('breadcrumbs').replaceChildren();addCrumb('',t('home'));if(path){let acc='';for(const part of path.split('/')){acc=join(acc,part);addCrumb(acc,part);}}}
// Trois vues du même document, sans bandeau de métadonnées indépendant.
function setDocumentTab(tab){
  const chosen=['preview','details','metadata'].includes(tab)?tab:'preview';
  state.mainTab=chosen;
  for(const [name,id] of [['preview','tab-preview'],['details','tab-details'],['metadata','tab-metadata']]){
    const selected=name===chosen,button=$(id);
    button.classList.toggle('active',selected);
    button.setAttribute('aria-selected',String(selected));button.tabIndex=selected?0:-1;
  }
  $('preview-stage').hidden=chosen!=='preview';
  $('details-stage').hidden=chosen!=='details';
  $('metadata').hidden=chosen!=='metadata';
  if(chosen==='details')renderFileDetails();
  if(chosen!=='metadata')hideTagSuggestions();
}
function wireTabs(ids,handler){
  const tabs=ids.map(id=>$(id));
  tabs.forEach((button,index)=>button.addEventListener('keydown',e=>{
    if(!['ArrowRight','ArrowLeft','Home','End'].includes(e.key))return;
    e.preventDefault();
    const n=e.key==='Home'?0:e.key==='End'?tabs.length-1:(index+(e.key==='ArrowRight'?1:-1)+tabs.length)%tabs.length;
    tabs[n].click();tabs[n].focus();
  }));
}
function renderFileDetails(){
  const tr=(fr,en)=>state.lang==='en'?en:fr;
  const root=$('details-stage');root.replaceChildren();
  const item=state.selected;
  if(!item){root.append(el('p','details-empty',tr('Aucun document sélectionné.','No document selected.')));return;}
  const paper=el('article','details-paper');
  const head=el('div','details-head');head.append(svg(item.folder?'folder':'file'));
  const heading=el('div');heading.append(el('h2','',item.name||'Documents'));
  heading.append(el('p','',item.folder?tr('Dossier documentaire','Document folder'):tr('Fiche d’identification du document','Document details')));
  head.append(heading);paper.append(head);
  const grid=el('dl','details-grid');
  const addRow=(key,content)=>{grid.append(el('dt','',key));const dd=el('dd',''); if(content instanceof Node)dd.append(content); else dd.textContent=content; grid.append(dd);};
  addRow(tr('Nom','Name'),item.name||'Documents');
  addRow(tr('Chemin','Path'),item.path||'/');
  addRow(tr('Type','Type'),item.folder?tr('Dossier','Folder'):(item.ext||'Document').replace(/^\./,'').toUpperCase());
  addRow(tr('Taille','Size'),item.folder?'—':prettySize(item.size));
  addRow(tr('Modification','Modified'),prettyDate(item.modified));
  const ownTags=parseTags($('meta-tags').value);
  const ownKeys=new Set(ownTags.map(tag=>tag.toLocaleLowerCase()));
  const tagList=el('div','tag-list detail-tags');
  for(const tag of mergeTagLists(ownTags,state.inheritedTags)){
    const chip=makeTagChip(tag,0,'detail');
    if(!ownKeys.has(tag.toLocaleLowerCase())){
      chip.classList.add('tag-inherited-chip');
      chip.prepend(svg('lock'));
      chip.title=tr('Tag hérité d’un dossier parent','Tag inherited from a parent folder');
    }else chip.title=tr('Tag individuel','Individual tag');
    chip.addEventListener('click',()=>applyTagFilter(tag));
    tagList.append(chip);
  }
  if(!item.folder){
    addRow(tr('Auteur','Author'),$('meta-author').value||'—');
    addRow('Version',$('meta-version').value||'—');
    addRow('Tags',tagList.childElementCount?tagList:'—');
    addRow(tr('Commentaires','Comments'),$('meta-comment').value||'—');
  }else addRow('Tags',tagList.childElementCount?tagList:'—');
  paper.append(grid);root.append(paper);
}
function resetPreviewAfterSearch(){
  hideContextMenu();activeImageObserver?.disconnect();activeImageObserver=null;++state.previewSeq;
  activeProgress.get('preview')?.close();
  state.selected=null;
  $('preview-title').textContent=(state.lang==='en'?'Welcome to LibreGED NG':'Bienvenue dans LibreGED NG');
  $('preview-subtitle').textContent=(state.lang==='en'?'Select a document in your library.':'Sélectionnez un document dans votre bibliothèque.');
  $('selection-status').textContent=t('choose');
  $('btn-download').removeAttribute('href');
  $('btn-download').removeAttribute('download');
  setActions(false);clearMetadata();highlightSelected();
  const welcome=el('div','welcome');
  const logo=el('img');logo.src=$('logo').src;logo.alt='';
  welcome.append(logo,el('h2','',(state.lang==='en'?'Welcome to LibreGED NG':'Bienvenue dans LibreGED NG')),el('p','',(state.lang==='en'?'Choose a document in the folder tree to preview it.':'Choisissez un document dans l’arborescence pour afficher son aperçu.')));
  $('preview-stage').replaceChildren(welcome);
  setDocumentTab('preview');
}

// Réinitialisation globale de la vue : ne modifie ni les documents ni l'index.
async function resetWorkspaceView({refresh=true,announce=true}={}){
  clearTimeout(state.searchTimer);state.searchTimer=null;
  activeProgress.get('search')?.close();
  ++state.searchSeq;++state.navigationSeq;++state.treeSeq;++state.countSeq;
  state.search=false;state.searchCount=null;state.countItems=null;
  state.opened=new Set(['']);state.cache.clear();
  $('search').value='';$('tag-filter').value='';
  renderTagCloud(state.tagStats);
  resetPreviewAfterSearch();
  if(refresh){
    await Promise.all([refreshTags(),refreshTree({keepSearch:false})]);
  }else{
    setCrumbs('');
    $('file-count').textContent=state.lang==='en'?'Refreshing…':'Actualisation…';
    $('tree').replaceChildren(el('div','skeleton',state.lang==='en'?'Library refresh pending…':'Actualisation de la bibliothèque…'));
  }
  if(announce)toast(state.lang==='en'?'Filters cleared and library refreshed.':'Filtres effacés et bibliothèque actualisée.');
}

function setActions(on,folder=false){
  if(!on)hideTagSuggestions();
  $('metadata').classList.toggle('folder-mode',!!on&&folder);
  $('meta-empty').hidden=!!on;
  $('meta-form').hidden=!on;
  const canEdit=Boolean(state.user.admin);
  $('btn-copy').disabled=!on||!state.selected?.path;
  for(const id of ['btn-rename','btn-move','btn-delete'])$(id).disabled=!canEdit||!on||!state.selected?.path;
  $('btn-more').disabled=!on||!state.selected?.path;
  $('btn-folder-color').disabled=!canEdit||!on||!folder||!state.selected?.path;
  $('btn-print').disabled=!on||folder;
  $('btn-download').classList.toggle('disabled',!on||folder);
  $('btn-save').disabled=!on||!canEdit;
  for(const id of ['meta-author','meta-version','meta-comment'])$(id).disabled=!on||!canEdit||folder;
  for(const id of ['meta-tags','meta-tag-entry'])$(id).disabled=!on||!canEdit;
  $('meta-help').textContent=folder?(state.lang==='en'?'These tags automatically apply to documents in this folder and its subfolders.':'Ces tags s’appliquent automatiquement aux documents du dossier et de ses sous-dossiers.'):(state.lang==='en'?'Inherited tags follow the folder; individual tags remain attached to the file.':'Les tags hérités suivent le dossier, les tags individuels restent attachés au fichier.');
  renderMetaTagsPreview();renderInheritedTags();
}
function clearMetadata(){
  hideTagSuggestions();state.inheritedTags=[];
  for(const id of ['meta-author','meta-tags','meta-tag-entry','meta-version','meta-comment'])$(id).value='';
  renderMetaTagsPreview();renderInheritedTags();
}
async function selectItem(item){
  document.querySelectorAll('.located-item').forEach(node=>node.classList.remove('located-item'));
  hideTagSuggestions();hideContextMenu();activeImageObserver?.disconnect();activeImageObserver=null;
  state.selected=item;highlightSelected();$('selection-status').textContent=item.path||t('home');
  if(!state.search)void updateFolderCount(currentFolderPath(item));
  $('preview-title').textContent=item.name||t('home');
  $('preview-subtitle').textContent=item.folder?(state.lang==='en'?'Document folder':'Dossier documentaire'):(item.path+' · '+prettySize(item.size)+' · '+prettyDate(item.modified));
  setCrumbs(item.folder?item.path:parentOf(item.path));
  $('btn-download').href='/api/file?path='+encodeURIComponent(item.path)+'&download=1';$('btn-download').setAttribute('download',item.name||'document');
  setActions(true,item.folder);
  const seq=++state.previewSeq;
  if(item.folder)activeProgress.get('preview')?.close();
  clearMetadata();
  try{
    const {meta}=await api('meta?path='+encodeURIComponent(item.path));
    if(seq!==state.previewSeq)return;
    populateMetadata(meta);
  }catch(e){if(seq!==state.previewSeq)return;toast(e.message,true);}
  if(seq!==state.previewSeq)return;
  if(item.folder)await previewFolder(item,seq);
  else await previewFile(item,seq);
}
const imageExtensions=new Set(['.png','.jpg','.jpeg','.gif','.webp','.bmp']);
let activeImageObserver=null;
function documentIcon(item){
  const wrap=el('span','file-card-icon');
  if(item.folder){paintFolderIcon(wrap,item.color||'default');wrap.append(svg('folder'));}
  else if(imageExtensions.has(item.ext?.toLowerCase())&&(item.size||0)<12*1024*1024){
    const img=el('img','file-card-thumb');img.loading='lazy';img.alt='';
    img.src='/api/file?path='+encodeURIComponent(item.path);
    img.addEventListener('error',()=>{wrap.replaceChildren(svg('file'));});wrap.append(img);
  }else{wrap.append(svg('file'));wrap.append(el('span','file-card-ext',(item.ext||'').slice(1,6).toUpperCase()));}
  return wrap;
}
async function previewFolder(item,seq){
  const stage=$('preview-stage');stage.replaceChildren();
  try{
    const files=await requestList(item.path);
    if(seq!==state.previewSeq)return;
    const body=el('div','folder-preview');
    const head=el('div','folder-preview-head');
    const count=files.filter(x=>x.folder).length;
    head.append(el('div','folder-preview-title',item.name||(state.lang==='en'?'Document library':'Bibliothèque documentaire')),el('div','subtle',formatFolderCount(files)));
    body.append(head);
    if(!files.length){body.append(el('p','folder-empty',(state.lang==='en'?'This folder is empty.':'Ce dossier est vide.')));stage.append(body);return;}
    const grid=el('div','folder-icon-grid');grid.setAttribute('role','group');grid.setAttribute('aria-label',(state.lang==='en'?'Folder contents':'Contenu du dossier'));
    for(const child of files){
      const card=el('button','file-card');card.type='button';card.title=child.name;card.dataset.path=child.path;
      card.append(documentIcon(child),el('span','file-card-name',child.name));
      if(!child.folder)card.append(el('span','file-card-size',prettySize(child.size)));
      else card.append(el('span','file-card-size',state.lang==='en'?'Folder':'Dossier'));
      card.addEventListener('click',()=>selectItem(child));
      card.addEventListener('dblclick',()=>{if(child.folder){state.opened.add(child.path);void selectItem(child);}});
      card.addEventListener('contextmenu',e=>{e.preventDefault();selectItem(child);showContextMenu(e.clientX,e.clientY,child);});
      card.addEventListener('keydown',e=>{if(e.key==='F10'&&e.shiftKey){e.preventDefault();selectItem(child);const rect=card.getBoundingClientRect();showContextMenu(rect.left+24,rect.top+24,child);}});
      grid.append(card);
    }
    body.append(grid);stage.append(body);
  }catch(e){if(seq===state.previewSeq)stage.textContent=e.message;}
}
function nativeOpenButton(item,compact=true){
  if(!item||item.folder||!NATIVE_OPEN_EXTS.has(String(item.ext||'').toLowerCase()))return null;
  const button=el('button',compact?'image-tool-btn native-open-btn':'native-open-btn');
  button.type='button';
  button.title=state.lang==='en'?'Open in native application — choose a local copy or GED edit':'Ouvrir dans l’application native — choisir une copie locale ou une modification dans la GED';
  button.setAttribute('aria-label',button.title);
  button.append(svg('app-window'));
  button.addEventListener('click',event=>{event.preventDefault();event.stopPropagation();void openNativeDocument(item);});
  return button;
}
function nativeHistoryButton(item,compact=true){
  if(!item||item.folder||!state.user.admin||!NATIVE_OPEN_EXTS.has(String(item.ext||'').toLowerCase()))return null;
  const button=el('button',compact?'image-tool-btn native-history-btn':'native-history-btn');
  button.type='button';
  button.title=state.lang==='en'?'Previous versions':'Historique des versions';
  button.setAttribute('aria-label',button.title);
  button.append(svg('history'));
  button.addEventListener('click',event=>{event.preventDefault();event.stopPropagation();void showNativeHistory(item);});
  return button;
}
function chooseNativeMode(item){
  return new Promise(resolve=>{
    const modal=$('content-modal');let settled=false;
    const finish=value=>{if(settled)return;settled=true;modal.close();resolve(value);};
    contentModal(state.lang==='en'?'Open in native application':'Ouvrir dans l’application native',body=>{
      body.classList.add('native-open-content');
      body.append(el('p','native-open-intro',state.lang==='en'
        ?'Choose how LibreGED should handle this document.'
        :'Choisissez comment LibreGED doit traiter ce document.'));
      const extension=String(item.ext||'').toLowerCase();
      if(MACRO_ENABLED_EXTS.has(extension)){
        const warning=el('div','native-macro-warning');warning.append(svg('alert'));
        warning.append(el('p','',state.lang==='en'
          ?'Macro-enabled workbook: this file may contain VBA code. LibreGED does not execute or inspect macros, but Excel or LibreOffice may run them according to the local security settings. Open only files whose origin you trust; do not enable macros unless you have verified them.'
          :'Classeur avec macros : ce fichier peut contenir du code VBA. LibreGED ne l’exécute pas et ne le vérifie pas, mais Excel ou LibreOffice peut lancer ces macros selon les réglages de sécurité locaux. N’ouvrez que les fichiers dont vous connaissez la provenance et n’activez pas les macros sans les avoir vérifiées.'));
        body.append(warning);
      }
      const options=el('div','native-mode-options');
      const copy=el('button','native-mode-card');
      copy.type='button';copy.append(svg('copy'));
      const copyText=el('span','native-mode-card-text');
      copyText.append(el('b','',state.lang==='en'?'Open a local copy':'Ouvrir une copie locale'));
      copyText.append(el('small','',state.lang==='en'
        ?'The server original will remain unchanged.'
        :'Le document original sur le serveur restera inchangé.'));
      copy.append(copyText);copy.addEventListener('click',()=>finish('copy'));options.append(copy);
      const edit=el('button','native-mode-card');
      edit.type='button';edit.append(svg('edit'));
      const editText=el('span','native-mode-card-text');
      editText.append(el('b','',state.lang==='en'?'Edit the GED document':'Modifier le document dans la GED'));
      editText.append(el('small','',state.lang==='en'
        ?'After editing, you explicitly send the new version to LibreGED. The previous version is kept and the document is re-indexed.'
        :'Après modification, vous envoyez explicitement la nouvelle version à LibreGED. L’ancienne version est conservée et le document est réindexé.'));
      edit.append(editText);
      if(!state.user.admin){
        edit.disabled=true;
        edit.title=state.lang==='en'?'Only the administrator can replace an existing document.':'Seul l’administrateur peut remplacer un document existant.';
        editText.append(el('small','native-mode-restriction',edit.title));
      }else edit.addEventListener('click',()=>finish('edit'));
      options.append(edit);body.append(options);
      if(state.features.native_local_launch){
        body.append(el('p','native-open-note',state.lang==='en'?'Opening is built into this local installation. Save your changes in your usual application, then confirm sending them back in the LibreGED window.':'L’ouverture est intégrée à cette installation locale. Enregistrez vos modifications dans votre application habituelle, puis confirmez leur retour dans la fenêtre LibreGED.'));
      }else{
      body.append(el('p','native-open-note',state.lang==='en'
        ?'The optional companion downloads only the selected document and opens it with the associated local application. It has no direct NAS access, stores no LibreGED password, runs only on request and opens no listening network port. Changes are sent back only after your explicit confirmation.'
        :'Le compagnon facultatif télécharge uniquement le document sélectionné et l’ouvre avec l’application locale associée. Il n’accède pas directement au NAS, ne stocke aucun mot de passe LibreGED, fonctionne uniquement à la demande et n’ouvre aucun port réseau en écoute. Les modifications ne sont renvoyées qu’après votre confirmation explicite.'));
      const download=el('a','native-companion-download',state.lang==='en'?'Download the optional companion':'Télécharger le compagnon facultatif');
      download.href='/api/native/companion-package';download.download='LibreGED_Companion_v0.5.3.zip';
      body.append(download);
      }
      const actions=el('div','native-open-actions');
      const cancel=el('button','secondary',state.lang==='en'?'Cancel':'Annuler');cancel.type='button';cancel.addEventListener('click',()=>finish(null));
      actions.append(cancel);body.append(actions);
    });
    modal.classList.add('native-open-dialog');
    modal.addEventListener('close',()=>{if(!settled){settled=true;resolve(null);}},{once:true});
  });
}
async function openNativeDocument(item){
  if(!item||item.folder)return;
  const mode=await chooseNativeMode(item);if(!mode)return;
  try{
    const {uri,launched}=await api('native/ticket',{method:'POST',json:{path:item.path,mode,launch_local:!!state.features.native_local_launch,lang:state.lang}});
    if(launched){toast(state.lang==='en'?'Local opening requested. Check the LibreGED window.':'Ouverture locale demandée. Consultez la fenêtre LibreGED.');return;}
    // Une activation explicite de l’utilisateur permet au navigateur de lancer le protocole.
    contentModal(state.lang==='en'?'Open the local application':'Ouvrir l’application locale',body=>{
      body.classList.add('native-open-content');
      body.append(el('p','native-open-intro',state.lang==='en'?'Click the link below and allow your browser to open LibreGED Companion.':'Cliquez sur le lien ci-dessous et autorisez votre navigateur à ouvrir LibreGED Companion.'));
      const link=el('a','native-companion-download',state.lang==='en'?'Open the document now':'Ouvrir le document maintenant');link.href=uri;link.rel='noreferrer';body.append(link);
      body.append(el('p','native-open-note',state.lang==='en'?'The link works once for 90 seconds. If nothing opens, install the companion on this computer and request a new link.':'Ce lien est utilisable une fois pendant 90 secondes. Si rien ne s’ouvre, installez le compagnon sur cet ordinateur et demandez un nouveau lien.'));
      const download=el('a','native-companion-download',state.lang==='en'?'Download LibreGED Companion':'Télécharger LibreGED Companion');download.href='/api/native/companion-package';download.download='LibreGED_Companion_v0.5.3.zip';body.append(download);
      const actions=el('div','native-open-actions');const retry=el('button','secondary',state.lang==='en'?'New link':'Nouveau lien');retry.type='button';retry.addEventListener('click',()=>{$('content-modal').close();void openNativeDocument(item);});actions.append(retry);
      const close=el('button','secondary',state.lang==='en'?'Close':'Fermer');close.type='button';close.addEventListener('click',()=>$('content-modal').close());actions.append(close);body.append(actions);
    });
    $('content-modal').classList.add('native-open-dialog');
  }catch(error){toast(error.message,true);}
}
async function showNativeHistory(item){
  try{
    const {items,current_sha256}=await api('native/versions?path='+encodeURIComponent(item.path));
    contentModal(state.lang==='en'?'Previous versions':'Historique des versions',body=>{
      body.classList.add('native-history-content');
      if(!items.length){
        body.append(el('p','subtle',state.lang==='en'?'No previous version is available for this document.':'Aucune version précédente n’est disponible pour ce document.'));
        return;
      }
      for(const version of items){
        const row=el('div','native-version-row');
        const details=el('div','native-version-details');
        const date=new Date(version.created_at);
        details.append(el('b','',Number.isNaN(date.getTime())?version.created_at:date.toLocaleString(state.lang)));
        details.append(el('small','',`${version.created_by||'—'} · ${prettySize(version.size||0)}`));
        row.append(details);
        const restore=el('button','secondary',state.lang==='en'?'Restore':'Restaurer');restore.type='button';
        restore.addEventListener('click',async()=>{
          const ok=await askModal(
            state.lang==='en'?'Restore this version?':'Restaurer cette version ?',
            state.lang==='en'
              ?'The current document will first be saved as another recoverable version.'
              :'Le document actuel sera d’abord sauvegardé comme une autre version récupérable.',
            {confirm:state.lang==='en'?'Restore':'Restaurer',danger:true,hideInput:true}
          );
          if(!ok)return;
          try{
            const restored=await api('native/restore',{method:'POST',json:{path:item.path,id:version.id,current_sha256}});
            $('content-modal').close();
            await selectItem(item);
            toast(restored.indexing==='queued'
              ?(state.lang==='en'?'Previous version restored; index rebuild queued.':'Version restaurée ; reconstruction de l’index relancée.')
              :(state.lang==='en'?'Previous version restored.':'Version précédente restaurée.'));
          }catch(error){toast(error.message,true);}
        });
        row.append(restore);body.append(row);
      }
    });
    $('content-modal').classList.add('native-history-dialog');
  }catch(error){toast(error.message,true);}
}
function renderOfficeText(stage,data,item){
  stage.replaceChildren();
  const bar=el('div','preview-toolbar');
  bar.append(el('span','',item?.name||'Document'));
  const native=nativeOpenButton(item,false);if(native)bar.append(native);
  const history=nativeHistoryButton(item,false);if(history)bar.append(history);
  stage.append(bar);
  if(data.message)stage.append(el('div','preview-notice',data.message));
  stage.append(el('pre','text-preview',data.text));
}
function createImageViewer(stage,item,url,seq,task){
  const viewer=el('div','image-viewer');
  const toolbar=el('div','image-viewer-toolbar');
  const pan=el('div','image-viewer-pan');pan.tabIndex=0;pan.setAttribute('aria-label','Image : faire glisser pour se déplacer, Ctrl + molette pour zoomer');
  const canvas=el('div','image-viewer-canvas');
  const img=el('img','image-viewer-img');img.alt=item.name;img.draggable=false;
  canvas.append(img);pan.append(canvas);
  let zoom=1,rotation=0,fit=1,originalW=0,originalH=0;
  const readout=el('span','image-zoom-value','100 %');
  function render(keepCenter=true){
    if(!originalW||!originalH||seq!==state.previewSeq)return;
    const prevWidth=pan.scrollWidth||1,prevHeight=pan.scrollHeight||1;
    const px=(pan.scrollLeft+pan.clientWidth/2)/prevWidth,py=(pan.scrollTop+pan.clientHeight/2)/prevHeight;
    const swapped=(Math.abs(rotation)%180)===90;
    const ratioW=swapped?originalH:originalW,ratioH=swapped?originalW:originalH;
    fit=Math.min(1,(Math.max(pan.clientWidth-36,50))/ratioW,(Math.max(pan.clientHeight-36,50))/ratioH);
    const w=originalW*fit*zoom,h=originalH*fit*zoom;
    const cw=swapped?h:w,ch=swapped?w:h;
    canvas.style.width=Math.ceil(cw)+'px';canvas.style.height=Math.ceil(ch)+'px';
    img.style.width=w+'px';img.style.height=h+'px';
    img.style.left=(cw-w)/2+'px';img.style.top=(ch-h)/2+'px';
    img.style.transform=`rotate(${rotation}deg)`;
    readout.textContent=Math.round(zoom*100)+' %';
    if(keepCenter){pan.scrollLeft=Math.max(0,px*pan.scrollWidth-pan.clientWidth/2);pan.scrollTop=Math.max(0,py*pan.scrollHeight-pan.clientHeight/2);}
  }
  function setZoom(next){zoom=Math.max(.2,Math.min(6,Math.round(next*100)/100));render();}
  const button=(icon,title,fn)=>{const b=el('button','image-tool-btn');b.type='button';b.title=title;b.setAttribute('aria-label',title);b.append(svg(icon));b.addEventListener('click',fn);toolbar.append(b);return b;};
  button('zoom-out','Réduire (−)',()=>setZoom(zoom/1.25));
  toolbar.append(readout);
  button('zoom-in','Agrandir (+)',()=>setZoom(zoom*1.25));
  button('fit','Ajuster à l’écran',()=>{zoom=1;render(false);pan.scrollLeft=0;pan.scrollTop=0;});
  button('rotate','Pivoter de 90°',()=>{rotation=(rotation+90)%360;render(false);pan.scrollLeft=0;pan.scrollTop=0;});
  button('fit','Taille réelle (1:1)',()=>{if(!originalW)return;zoom=Math.max(.2,Math.min(6,1/fit));render(false);});
  toolbar.append(el('span','image-tool-hint','Glisser pour déplacer · Ctrl + molette pour zoomer'));
  const native=nativeOpenButton(item,true);if(native)toolbar.append(native);
  const history=nativeHistoryButton(item,true);if(history)toolbar.append(history);
  viewer.append(toolbar,pan);stage.append(viewer);
  img.addEventListener('load',()=>{if(seq!==state.previewSeq)return;originalW=img.naturalWidth;originalH=img.naturalHeight;render(false);task.finish(true,'Image affichée');});
  img.addEventListener('error',()=>{if(seq===state.previewSeq)task.finish(false,'Impossible d’afficher l’image');});
  img.src=url;
  pan.addEventListener('wheel',e=>{if(!e.ctrlKey)return;e.preventDefault();setZoom(zoom*(e.deltaY<0?1.15:1/1.15));},{passive:false});
  pan.addEventListener('keydown',e=>{if(e.key==='+'||e.key==='='){e.preventDefault();setZoom(zoom*1.25);}if(e.key==='-'){e.preventDefault();setZoom(zoom/1.25);}if(e.key==='0'){e.preventDefault();zoom=1;render(false);}if(e.key.toLowerCase()==='r'){e.preventDefault();rotation=(rotation+90)%360;render(false);}});
  let dragging=false,lastX=0,lastY=0;
  pan.addEventListener('pointerdown',e=>{if(e.button!==0)return;dragging=true;lastX=e.clientX;lastY=e.clientY;pan.classList.add('dragging');pan.setPointerCapture(e.pointerId);});
  pan.addEventListener('pointermove',e=>{if(!dragging)return;pan.scrollLeft-=e.clientX-lastX;pan.scrollTop-=e.clientY-lastY;lastX=e.clientX;lastY=e.clientY;});
  pan.addEventListener('pointerup',()=>{dragging=false;pan.classList.remove('dragging');});
  pan.addEventListener('pointercancel',()=>{dragging=false;pan.classList.remove('dragging');});
  const observer=new ResizeObserver(()=>{if(seq===state.previewSeq&&pan.isConnected)render(false);else observer.disconnect();});activeImageObserver=observer;observer.observe(pan);
}

async function previewFile(item,seq,plainText=false){
  const stage=$('preview-stage');stage.replaceChildren(el('div','no-preview',plainText?'Extraction du texte…':'Préparation de l’aperçu…'));
  const office=!!item.ext&&['.doc','.docx','.docm','.xls','.xlsx','.xlsm','.ppt','.pptx','.pptm','.odt','.ods','.odp','.rtf','.dot','.dotx','.xlt','.xltx','.pot','.potx'].includes(item.ext.toLowerCase());
  const task=beginProgress('preview',plainText?'Extraction du texte':office?'Prévisualisation Office':'Ouverture du document',item.name,260);
  try{
    const query='preview?path='+encodeURIComponent(item.path)+(plainText?'&text=1':'');
    const data=await api(query);
    if(seq!==state.previewSeq){task.close();return;}
    stage.replaceChildren();
    if(data.kind==='pdf'){
      const wrap=el('div','preview-document');
      const bar=el('div','preview-toolbar');
      bar.append(el('span','',data.office?'Aperçu Office converti automatiquement en PDF':'Document PDF'));
      if(data.office){
        const textBtn=el('button','','Voir le texte');textBtn.type='button';
        textBtn.addEventListener('click',()=>{if(seq===state.previewSeq)previewFile(item,seq,true);});
        bar.append(textBtn);
      }
      const open=el('a','','Ouvrir dans un onglet');open.href=data.url;open.target='_blank';open.rel='noopener noreferrer';bar.append(open);
      const native=nativeOpenButton(item,false);if(native)bar.append(native);
      const history=nativeHistoryButton(item,false);if(history)bar.append(history);
      wrap.append(bar);
      const iframe=el('iframe');iframe.title='Aperçu PDF : '+item.name;iframe.referrerPolicy='no-referrer';
      let ready=false;
      const timeout=setTimeout(()=>{if(!ready&&seq===state.previewSeq)task.finish(false,'Le PDF prend trop de temps à s’afficher ; utilisez « Ouvrir dans un onglet ».');},30000);
      iframe.addEventListener('load',()=>{ready=true;clearTimeout(timeout);if(seq===state.previewSeq)task.finish(true,'Document affiché');});
      iframe.addEventListener('error',()=>{ready=true;clearTimeout(timeout);if(seq===state.previewSeq)task.finish(false,'Le navigateur ne peut pas afficher ce PDF.');});
      wrap.append(iframe);stage.append(wrap);iframe.src=data.url;
      task.update(null,'Chargement du PDF dans le navigateur…');
    }else if(data.kind==='image'){
      createImageViewer(stage,item,data.url,seq,task);
      task.update(null,'Chargement de l’image…');
    }else if(data.kind==='text'){
      renderOfficeText(stage,data,item);task.finish(true,'Texte affiché');
    }else{
      const box=el('div','no-preview');box.append(svg('file'));box.append(el('h2','',item.name));
      const actions=el('div','native-preview-actions');
      const native=nativeOpenButton(item,false);if(native)actions.append(native);
      const history=nativeHistoryButton(item,false);if(history)actions.append(history);
      if(actions.childElementCount)box.append(actions);
      box.append(el('p','subtle',data.message||'Aperçu non disponible'));
      if(data.reason)box.append(el('span','preview-reason',data.reason));
      const a=el('a','primary','Télécharger le fichier');a.href='/api/file?path='+encodeURIComponent(item.path)+'&download=1';a.download=item.name;a.style.textDecoration='none';box.append(a);stage.append(box);task.finish(true,'Diagnostic de l’aperçu disponible');
    }
  }catch(e){task.finish(false,e.message);if(seq===state.previewSeq){stage.replaceChildren(el('div','no-preview','Erreur d’aperçu : '+e.message));toast(e.message,true);}}
}
async function refreshTags(){try{
  const {tags,stats}=await api('tags');const s=$('tag-filter');const selected=s.value;s.replaceChildren(el('option','',state.lang==='en'?'All tags':'Tous les tags'));s.firstChild.value='';
  for(const tag of tags){const option=el('option','',tag);option.value=tag;s.append(option);}
  if(selected&&!tags.includes(selected)){const option=el('option','',selected+(state.lang==='en'?' (no results)':' (aucun résultat)'));option.value=selected;s.append(option);}
  s.value=selected;
  state.tagStats=Array.isArray(stats)?stats:tags.map(tag=>({tag,count:1}));
  renderTagCloud(state.tagStats);
  if(document.activeElement===$('meta-tag-entry'))renderTagSuggestions();
}catch(e){console.warn(e);}}
async function performSearch(){
  const q=$('search').value.trim(),tag=$('tag-filter').value;
  if(!q&&!tag){activeProgress.get('search')?.close();const wasSearching=state.search;state.search=false;++state.searchSeq;if(wasSearching)resetPreviewAfterSearch();return refreshTree({keepSearch:false});}
  ++state.navigationSeq; // Une recherche récente annule les navigations de dossier en cours.
  state.search=true;++state.treeSeq;++state.countSeq;
  state.countItems=null;state.searchCount=null;
  $('file-count').textContent=state.lang==='en'?'Searching…':'Recherche…';
  const seq=++state.searchSeq||1;
  const progress=beginProgress('search',(state.lang==='en'?'Searching library':'Recherche dans la bibliothèque'),q||tag,450);
  $('breadcrumbs').replaceChildren(el('span','',(state.lang==='en'?'Search results':'Résultats de recherche')));
  const container=$('tree');container.replaceChildren(el('div','skeleton',(state.lang==='en'?'Searching…':'Recherche en cours…')));
  try{
    const {items}=await api('search?q='+encodeURIComponent(q)+'&tag='+encodeURIComponent(tag));
    if(seq!==state.searchSeq){progress.close();return;}
    progress.finish(true,items.length+' résultat(s)');
    container.replaceChildren();state.searchCount=items.length;$('file-count').textContent=formatSearchCount(items.length);
    if(!items.length)return container.append(el('p','tree-empty',t('searchNo')));
    for(const item of items){const row=el('div','tree-row'+(item.path===state.selected?.path?' active':''));row.dataset.path=item.path;row.append(svg('file'));
      row.append(makeFilename(item.name,item.path));
      row.tabIndex=0;
      const folderButton=el('button','icon-btn search-open-folder');
      folderButton.type='button';
      folderButton.append(svg('folder-open'));
      folderButton.title=state.lang==='en'?'Show containing folder':'Afficher le dossier contenant';
      folderButton.setAttribute('aria-label',folderButton.title+' : '+item.name);
      folderButton.addEventListener('click',event=>{event.preventDefault();event.stopPropagation();void showContainingFolder({...item,folder:false});});
      row.append(folderButton);
      row.addEventListener('click',()=>selectItem({...item,folder:false}));
      row.addEventListener('contextmenu',e=>{e.preventDefault();const chosen={...item,folder:false};selectItem(chosen);showContextMenu(e.clientX,e.clientY,chosen);});
      row.addEventListener('keydown',e=>{if(e.key==='F10'&&e.shiftKey){e.preventDefault();const chosen={...item,folder:false};selectItem(chosen);const r=row.getBoundingClientRect();showContextMenu(r.left+20,r.top+20,chosen);}});
      container.append(row);}
  }catch(e){progress.finish(false,e.message);container.replaceChildren(el('p','tree-empty',e.message));}
}
// À la fin de l'indexation, actualiser les données SANS remettre la vue à zéro.
// La remise à zéro est réservée au bouton Rafraîchir.
async function synchronizeIndexedView(){
  const tree=$('tree');
  const previousScroll=tree.scrollTop;
  const located=new Set([...document.querySelectorAll('#tree .located-item')].map(node=>node.dataset.path).filter(Boolean));
  const original=state.selected;
  const originalPreviewSeq=state.previewSeq;
  const originalNavigationSeq=state.navigationSeq;
  const originalSearch=state.search;
  state.cache.clear();
  await refreshTags();
  // Préserver le contexte courant, y compris les résultats de recherche filtrés.
  if(state.search)await performSearch();
  else await refreshTree({keepSearch:false});
  // L'utilisateur a pu naviguer pendant la synchronisation asynchrone.
  if(state.navigationSeq===originalNavigationSeq&&state.search===originalSearch){
    tree.scrollTop=previousScroll;
    for(const node of document.querySelectorAll('#tree .tree-row,.file-card')){
      if(located.has(node.dataset.path))node.classList.add('located-item');
    }
  }
  if(!original||state.selected?.path!==original.path||state.previewSeq!==originalPreviewSeq)return;
  try{
    const items=await requestList(parentOf(original.path));
    if(state.selected?.path!==original.path||state.previewSeq!==originalPreviewSeq)return;
    const current=items.find(item=>item.path===original.path&&item.folder===original.folder);
    if(!current){
      resetPreviewAfterSearch();
      if(!state.search)setCrumbs(parentOf(original.path));
      toast(state.lang==='en'?'Selected document is no longer available.':'Le document sélectionné n’est plus disponible.',true);
      return;
    }
    if(!current.folder&&(current.size!==original.size||current.modified!==original.modified)){
      // Contenu modifié depuis l'indexation : ne jamais laisser un ancien aperçu.
      await selectItem(current);
    }else if(current.folder){
      state.selected={...original,...current};
      if(state.mainTab==='preview'){
        await previewFolder(state.selected,state.previewSeq);
        // Le rendu des cartes du dossier est recréé : conserver le repérage
        // du dernier fichier importé, même après l'indexation automatique.
        for(const node of document.querySelectorAll('#tree .tree-row,.file-card')){
          if(located.has(node.dataset.path))node.classList.add('located-item');
        }
      }
    }
  }catch(e){
    // Une coupure SMB n'est pas une suppression : ne pas effacer l'aperçu.
    console.warn('Actualisation du document sélectionné impossible :',e);
  }
}
function watchIndex(){
  if(state.jobTimer)clearInterval(state.jobTimer);
  const update=async()=>{
    // Les requêtes d'état peuvent être plus lentes que les 850 ms du minuteur.
    if(state.jobPolling)return;
    state.jobPolling=true;
    try{
      const {job}=await api('job');
      const running=!!job.running;
      const phase=job.phase||'processing';
      const en=state.lang==='en';const jobLabel=en?({idle:'Waiting for index',inventory:'Listing documents…',processing:'Indexing documents…',cleanup:'Updating database…',done:'Index complete',error:'Indexing failed'}[phase]||job.message):job.message;
      const count=Math.max(0,Number(job.count)||0),done=Math.max(0,Number(job.done)||0);
      $('index-status').textContent=running?(phase==='inventory'?jobLabel:jobLabel+' '+done+'/'+count+(en?' files':' fichiers')):(jobLabel+' · '+done+(en?' files':' fichiers'));
      $('state-dot').classList.toggle('busy',running);
      if(running){
        const task=activeProgress.get('index')||beginProgress('index',(en?'Indexing library':'Indexation de la bibliothèque'),'',0);
        if(phase==='processing'&&count>0){
          task.update(Math.min(99,done/count*100),done.toLocaleString(state.lang)+' / '+count.toLocaleString(state.lang)+(en?' files processed':' fichiers traités')+(job.errors?' · '+job.errors+(en?' error(s)':' erreur(s)'):''));
        }else task.update(null,jobLabel);
      }else{
        const task=activeProgress.get('index');
        if(task)task.finish(phase!=='error'&&job.errors===0,jobLabel+(job.errors?' · '+job.errors+(en?' error(s)':' erreur(s)'):''));
        const doneChanged=state.lastIndexedCount!==undefined&&state.lastIndexedCount!==job.done;
        const mustSync=!!(state.wasIndexing||state.indexSyncPending||doneChanged);
        state.lastIndexedCount=job.done;
        if(mustSync){
          state.indexSyncPending=false;
          await synchronizeIndexedView();
        }
      }
      state.wasIndexing=running;
    }catch(e){$('index-status').textContent=state.lang==='en'?'Index unavailable':'Index non disponible';}
    finally{state.jobPolling=false;}
  };
  void update();state.jobTimer=setInterval(update,850);
}
function askModal(title,message,{label='Nom',value='',confirm='Confirmer',danger=false,hideInput=false}={}){
  return new Promise(resolve=>{
    const d=$('generic-modal');d.returnValue='';$('modal-title').textContent=title;$('modal-message').textContent=message;
    $('modal-field-label').textContent=label;$('modal-input').value=value;$('modal-label').hidden=hideInput;
    $('modal-confirm').textContent=confirm;$('modal-confirm').classList.toggle('danger-confirm',danger);
    const done=()=>{d.removeEventListener('close',done);resolve(d.returnValue==='ok'?(hideInput?true:$('modal-input').value.trim()):null);};
    d.addEventListener('close',done);d.showModal();if(!hideInput)$('modal-input').focus();
  });
}
function contentModal(title,build){hideHelpTip();const body=$('content-body');body.replaceChildren();body.classList.remove('native-open-content','native-history-content');$('content-modal').classList.remove('stats-dialog','preferences-dialog','about-dialog','move-dialog','native-open-dialog','native-history-dialog','account-dialog','backup-dialog');$('content-title').textContent=title;build(body);$('content-modal').showModal();}
async function newFolder(){
  if(!state.user.admin&&state.user.role!=='contributor')return;
  // Un fichier sélectionné => créer dans son dossier parent, jamais à la racine par défaut.
  const parent=state.selected?.folder?state.selected.path:parentOf(state.selected?.path||'');
  const name=await askModal('Créer un dossier','Dossier parent : /'+parent,{label:'Nom du dossier'});
  if(name===null)return;
  if(!name){setStatus('Le nom du dossier ne peut pas être vide.',true);toast('Le nom du dossier ne peut pas être vide.',true);return;}
  try{
    const {item}=await runAction('mkdir','Création du dossier',name,async()=>
      api('mkdir',{method:'POST',json:{parent,name}}));
    // La réponse 201 confirme que le dossier a été réellement créé sur le disque.
    // Ouvrir le NOUVEAU dossier (parents inclus), au lieu de recharger seulement
    // l'arborescence à partir d'une sélection devenue obsolète.
    await openFolderInTree(item.path,'',{preserveOpened:true});
    setStatus('Dossier créé : /'+item.path);
    toast('Dossier créé : '+name);
  }catch(error){
    const message='Création du dossier impossible dans /'+(parent||'')+' : '+error.message;
    // Message persistant dans la barre d'état : un toast de 5 s est trop facile à manquer.
    setStatus(message,true);
    toast(message,true);
  }
}
const folderColorChoices=[['default','Standard'],['blue','Bleu'],['green','Vert'],['orange','Orange'],['purple','Violet'],['pink','Rose'],['gray','Gris']];
const folderNamedColors={default:'#d2a24b',blue:'#5189d8',green:'#58a87c',orange:'#db9245',purple:'#9777c9',pink:'#d27ea7',gray:'#8293a0'};
function folderColorHex(color){return typeof color==='string'&&/^#[0-9a-fA-F]{6}$/.test(color)?color.toLowerCase():null;}
function paintFolderIcon(element,color){
  const custom=folderColorHex(color);
  element.classList.add(custom?'folder-color-custom':'folder-color-'+(Object.hasOwn(folderNamedColors,color)?color:'default'));
  if(custom)element.style.setProperty('--folder-custom-color',custom);
  return element;
}

function hideContextMenu(){const menu=$('file-context-menu');if(menu)menu.hidden=true;const button=$('btn-more');if(button)button.setAttribute('aria-expanded','false');}

// v0.1.46 — Menus progressifs : une seule entrée par zone, sans dédoubler
// les opérations et sans changer les contrôles historiques, ni les droits API.
function hideToolbarMenu(){
  const menu=$('toolbar-menu');if(menu)menu.hidden=true;
  for(const id of ['btn-global-menu','btn-add'])$(id)?.setAttribute('aria-expanded','false');
}
function showToolbarMenu(kind,button){
  const menu=$('toolbar-menu');
  if(!menu)return;
  if(!menu.hidden&&button.getAttribute('aria-expanded')==='true'){hideToolbarMenu();return;}
  hideContextMenu();hideToolbarMenu();menu.replaceChildren();
  const en=state.lang==='en',admin=Boolean(state.user.admin);
  const row=(label,help,icon,target)=>{
    const item=el('button','toolbar-menu-item');item.type='button';item.setAttribute('role','menuitem');
    item.append(svg(icon));const content=el('span','toolbar-menu-copy');content.append(el('strong','',label));
    if(help)content.append(el('small','',help));item.append(content);
    item.addEventListener('click',()=>{hideToolbarMenu();$(target)?.click();});menu.append(item);
  };
  const divider=()=>{if(menu.childElementCount)menu.append(el('div','toolbar-menu-divider'));};
  if(kind==='add'){
    if(!(admin||state.user.role==='contributor'))return;
    row(t('newFolder'),en?'Inside the selected folder':'Dans le dossier sélectionné','folder','btn-create');
    row(t('import'),en?'Select one or more files':'Sélectionner un ou plusieurs documents','upload','btn-import');
    row(t('folderImport'),en?'Keep folder structure':'Conserver la structure des dossiers','folder-open','btn-folder-import');
    row(en?'Scan a document':'Numériser un document',en?'Camera or connected scanner':'Appareil photo ou scanner connecté','scan','btn-scan');
  }else if(kind==='global'){
    if(admin){
      row(en?'Reindex documents':'Réindexer les documents',en?'Update index without losing your current view':'Actualiser l’index sans quitter le dossier','reindex','btn-reindex');
      divider();
      row(en?'Statistics':'Statistiques','','chart','btn-stats');
      row(en?'Recycle bin':'Corbeille','','trash','btn-trash');
      row(en?'Backup and restore':'Sauvegarde et restauration','','list','btn-backups');
      row(en?'Event log':'Journal des événements','','list','btn-logs');
      row(en?'Accounts and access':'Comptes et accès','','shield','btn-accounts');
    }
    divider();
    row(en?'Preferences':'Préférences','','settings','btn-options');
    row(en?'About LibreGED NG':'À propos de LibreGED NG','','info','btn-info');
  }
  menu.hidden=false;
  const rect=button.getBoundingClientRect();const width=menu.offsetWidth,height=menu.offsetHeight;
  const x=kind==='global'?rect.right-width:rect.left;
  menu.style.left=Math.max(8,Math.min(x,window.innerWidth-width-8))+'px';
  menu.style.top=Math.max(8,Math.min(rect.bottom+7,window.innerHeight-height-8))+'px';
  button.setAttribute('aria-expanded','true');menu.querySelector('[role="menuitem"]')?.focus({preventScroll:true});
}
function initializeTagPanel(){
  const panel=$('tag-cloud-panel'),button=$('btn-toggle-tags');
  // v0.1.52 : l'ancienne interface avait replié les tags par défaut.
  // Restaurer la sphère UNE fois par navigateur, puis respecter le choix utilisateur.
  const migrationKey='libreged-ng-tags-restored-v0152';
  let firstRestore=false;
  try{
    if(localStorage.getItem(migrationKey)!=='1'){
      localStorage.setItem(migrationKey,'1');
      localStorage.setItem('libreged-ng-tags-expanded','1');
      firstRestore=true;
    }
  }catch(_e){firstRestore=true;}
  if(firstRestore){uiPrefs.tagLayout='sphere';tagCloudMode='sphere';saveUIPreferences();}
  const saved=localStorage.getItem('libreged-ng-tags-expanded');
  const setExpanded=expanded=>{
    panel.classList.toggle('tags-collapsed',!expanded);button.setAttribute('aria-expanded',String(expanded));
    button.title=expanded?'Replier les tags':'Afficher les tags';
    if(!expanded&&tagSphere){tagSphere.destroy();tagSphere=null;}
    if(expanded){if(tagSphere){tagSphere.destroy();tagSphere=null;}renderTagCloud(state.tagStats);}
  };
  setExpanded(saved!=='0');
  button.addEventListener('click',()=>{const expanded=button.getAttribute('aria-expanded')!=='true';
    try{localStorage.setItem('libreged-ng-tags-expanded',expanded?'1':'0');}catch(_e){}
    setExpanded(expanded);
  });
}
/** Tous les ancêtres doivent être ouverts pour qu'un dossier soit visible dans l'arbre. */
function folderAncestorPaths(folder){
  let path='';const ancestors=[];
  for(const name of String(folder||'').split('/').filter(Boolean)){
    path=join(path,name);ancestors.push(path);
  }
  return ancestors;
}
function visibleTreeRow(path){
  return [...document.querySelectorAll('#tree .tree-row')].find(row=>row.dataset.path===path)||null;
}
/** Navigation commune au fil d'Ariane et aux résultats de recherche. */
async function openFolderInTree(folder,highlightFile='',{preserveOpened=false}={}){
  const target=String(folder||'');
  const navSeq=++state.navigationSeq;
  try{
    // Contrôle serveur avant de quitter la recherche (y compris les dossiers privés).
    const {items}=await api('list?path='+encodeURIComponent(target));
    if(navSeq!==state.navigationSeq)return;
    const located=highlightFile?items.find(item=>!item.folder&&item.path===highlightFile):null;
    if(highlightFile&&!located)throw new Error('Ce document n’est plus accessible dans son dossier.');
    ++state.searchSeq; // Écarte les réponses d'anciennes recherches.
    $('search').value='';$('tag-filter').value='';renderTagCloud(state.tagStats);
    state.search=false;state.searchCount=null;
    // Après un dépôt, conserver les branches déjà ouvertes ; la navigation
    // habituelle peut toujours réduire l'arbre aux seuls parents du dossier.
    state.opened=new Set([...(preserveOpened?state.opened:[]),'',...folderAncestorPaths(target)]);
    await refreshTree({keepSearch:false});
    if(navSeq!==state.navigationSeq||state.search)return;
    const folderItem={name:target?target.split('/').at(-1):t('home'),path:target,folder:true};
    await selectItem(folderItem);
    if(navSeq!==state.navigationSeq||state.search)return;
    // Une fois tous les enfants construits, on descend vraiment jusqu'au dossier.
    const folderRow=visibleTreeRow(target);
    if(target&&!folderRow)throw new Error('Le dossier demandé est introuvable dans l’arborescence.');
    if(highlightFile){
      const nodes=[...document.querySelectorAll('#tree .tree-row,.file-card')].filter(node=>node.dataset.path===highlightFile);
      for(const node of nodes)node.classList.add('located-item');
      const card=nodes.find(node=>node.classList.contains('file-card'));
      (card||nodes[0]||folderRow)?.scrollIntoView?.({block:'nearest',inline:'nearest'});
    }
    folderRow?.scrollIntoView?.({block:'center',inline:'nearest'});
    if(highlightFile)setStatus((state.lang==='en'?'Containing folder displayed':'Dossier contenant affiché')+' : '+(target||t('home')));
  }catch(error){toast(error.message,true);}
}
/** Ouvre le répertoire du résultat et affiche l'ensemble de ses fichiers. */
async function showContainingFolder(item=state.selected){
  if(!item?.path||item.folder)return;
  await openFolderInTree(parentOf(item.path),item.path);
}
function showContextMenu(x,y,item=state.selected){
  if(!item?.path)return;
  hideToolbarMenu();
  const menu=$('file-context-menu');menu.replaceChildren();
  const admin=Boolean(state.user.admin),contributor=state.user.role==='contributor';
  const en=state.lang==='en';
  const action=(text,fn,kind='',icon='')=>{
    const button=el('button','file-menu-item '+kind);button.type='button';button.setAttribute('role','menuitem');
    if(icon)button.append(svg(icon));button.append(el('span','',text));
    button.addEventListener('click',()=>{hideContextMenu();fn();});menu.append(button);
  };
  const divider=()=>{if(menu.lastChild&&!menu.lastChild.classList.contains('file-menu-divider'))menu.append(el('div','file-menu-divider'));};
  if(!item.folder)action(en?'Show containing folder':'Afficher le dossier contenant',()=>showContainingFolder(item),'','folder-open');
  action(en?'Copy path':'Copier le chemin',copySelected,'','copy');
  if(!item.folder){
    action(en?'Open for printing':'Ouvrir pour impression',printSelected,'','print');
    const download=el('a','file-menu-item');download.href='/api/file?path='+encodeURIComponent(item.path)+'&download=1';
    download.download=item.name||'document';download.setAttribute('role','menuitem');download.append(svg('download'),el('span','',en?'Download':'Télécharger'));
    download.addEventListener('click',hideContextMenu);menu.append(download);
    if(NATIVE_OPEN_EXTS.has(String(item.ext||'').toLowerCase())){
      divider();
      action(en?'Open in local application…':'Ouvrir dans une application locale…',()=>void openNativeDocument(item),'','app-window');
      if(admin)action(en?'Previous versions':'Historique des versions',()=>void showNativeHistory(item),'','history');
    }
  }
  if(contributor||admin){
    if(item.folder){
      divider();
      action(en?'Import files here…':'Importer des fichiers ici…',()=>{state.selected=item;$('file-input').click();},'','upload');
      action(en?'Import a folder here…':'Importer un dossier ici…',()=>{state.selected=item;$('dir-input').click();},'','folder');
      action(en?'Create subfolder…':'Créer un sous-dossier…',()=>{state.selected=item;newFolder();},'','plus');
    }
  }
  if(admin){
    divider();
    action(en?'Rename':'Renommer',renameSelected,'','edit');
    action(en?'Move':'Déplacer',moveSelected,'','move');
    if(item.folder){
      action(en?'Folder color…':'Couleur du dossier…',showFolderColors,'','folder');
      action(en?'Manage access…':'Gérer les accès…',()=>showFolderAccess(item),'','lock');
    }
    divider();
    action(en?'Move to trash':'Mettre à la corbeille',deleteSelected,'danger','trash');
  }
  menu.hidden=false;
  const width=menu.offsetWidth,height=menu.offsetHeight;
  menu.style.left=Math.max(8,Math.min(x,window.innerWidth-width-8))+'px';
  menu.style.top=Math.max(8,Math.min(y,window.innerHeight-height-8))+'px';
  menu.querySelector('[role="menuitem"]')?.focus({preventScroll:true});
  $('btn-more').setAttribute('aria-expanded','true');
}
async function showFolderAccess(item=state.selected){
  if(!state.user.admin||!item?.folder||!item.path)return;
  try{
    const [{users},{access}]=await Promise.all([
      api('users'),api('folder-access?path='+encodeURIComponent(item.path))
    ]);
    contentModal('Accès au dossier',body=>{
      const layout=el('div','access-layout');
      layout.append(el('h3','','Dossier : '+item.name));
      layout.append(el('p','access-note','Les droits s’appliquent à tous les documents et sous-dossiers. Les restrictions des dossiers parents restent prioritaires.'));
      if(access.inherited_restrictions?.length){
        layout.append(el('p','access-warning','Accès également limité par : '+access.inherited_restrictions.join(' / ')));
      }
      const publicLabel=el('label','access-radio');const publicRadio=el('input');publicRadio.type='radio';publicRadio.name='folder-access-mode';publicRadio.value='open';publicRadio.checked=!access.restricted;
      publicLabel.append(publicRadio,el('span','','Accessible à tous les comptes connectés'));
      const restrictLabel=el('label','access-radio');const restrictRadio=el('input');restrictRadio.type='radio';restrictRadio.name='folder-access-mode';restrictRadio.value='restricted';restrictRadio.checked=Boolean(access.restricted);
      restrictLabel.append(restrictRadio,el('span','','Accès réservé aux comptes sélectionnés'));
      const adminNote=el('p','access-note access-admin-note','Le compte admin dispose toujours d’un accès permanent à tous les dossiers, même en mode restreint.');
      const choices=el('div','access-users');
      const adminLabel=el('label','access-check access-check-admin');
      const adminBox=el('input');adminBox.type='checkbox';adminBox.checked=true;adminBox.disabled=true;
      adminBox.setAttribute('aria-label','admin — accès permanent');
      const adminIdentity=el('span','access-admin-identity');
      adminIdentity.append(el('strong','','admin'),el('small','','Accès permanent'));
      adminLabel.append(adminBox,adminIdentity);choices.append(adminLabel);
      const boxes=[];
      const regularUsers=users.filter(user=>user.username!=='admin');
      for(const user of regularUsers){
        const label=el('label','access-check');const cb=el('input');cb.type='checkbox';cb.value=user.username;cb.checked=access.users.includes(user.username);
        label.append(cb,el('span','',user.username));choices.append(label);boxes.push(cb);
      }
      if(!regularUsers.length)choices.append(el('p','access-note','Aucun autre compte. Créez-en depuis « Comptes et accès ».'));
      const update=()=>{choices.hidden=!restrictRadio.checked};publicRadio.addEventListener('change',update);restrictRadio.addEventListener('change',update);update();
      const foot=el('div','access-actions');
      const cancel=el('button','secondary','Annuler');cancel.type='button';cancel.addEventListener('click',()=>$('content-modal').close());
      const save=el('button','primary','Enregistrer les droits');save.type='button';save.addEventListener('click',async()=>{
        save.disabled=true;
        try{
          await api('folder-access',{method:'POST',json:{path:item.path,restricted:restrictRadio.checked,users:boxes.filter(x=>x.checked).map(x=>x.value)}});
          $('content-modal').close();await refreshTree();toast('Droits d’accès enregistrés');
        }catch(e){toast(e.message,true);save.disabled=false;}
      });
      foot.append(cancel,save);layout.append(adminNote,publicLabel,restrictLabel,choices,foot);body.append(layout);
    });
  }catch(e){toast(e.message,true);}
}
const AVATAR_ICONS=['👤','🐱','🐶','🦊','🐻','🌿','⭐','🌙','🎸','📚','🦋','🐼'];
const AVATAR_COLORS=[['blue','Bleu'],['teal','Turquoise'],['plum','Prune'],['rose','Rose'],['amber','Ambre'],['slate','Ardoise'],['green','Vert']];
function avatarPicker(user){
  // Un avatar visible, une commande d'édition discrète, un panneau déplié à la demande.
  const root=el('div','avatar-edit-control');
  const sample=el('div','avatar-edit-sample');
  const edit=el('button','avatar-edit-button');edit.type='button';edit.title='Modifier la photo ou l’avatar';
  edit.setAttribute('aria-label','Modifier la photo ou l’avatar');edit.setAttribute('aria-expanded','false');
  edit.append(svg('edit'));
  sample.append(edit);root.append(sample);
  const panel=el('section','avatar-edit-panel');panel.hidden=true;
  const heading=el('div','avatar-edit-panel-header');
  heading.append(el('strong','','Personnaliser l’avatar'),infoTip('Choisissez des initiales, un avatar prédéfini ou une photo. Les photos sont redimensionnées en carré et sécurisées avant enregistrement.','Personnalisation de l’avatar'));
  panel.append(heading);
  let style=user.avatar_style||'initials',symbol=user.avatar_symbol||'👤',color=user.avatar_color||'blue',photo=null;
  const choices=el('div','avatar-edit-choices');
  const initials=el('button','secondary','Initiales');initials.type='button';
  const preset=el('button','secondary','Avatars');preset.type='button';
  const uploadButton=el('button','secondary','Choisir une photo');uploadButton.type='button';
  choices.append(initials,preset,uploadButton);
  const upload=el('input','avatar-hidden-upload');upload.type='file';upload.hidden=true;upload.accept='image/png,image/jpeg,image/webp';
  upload.setAttribute('aria-label','Importer une photo personnelle');upload.tabIndex=-1;
  const presets=el('div','avatar-presets');
  const bottom=el('div','avatar-edit-color-row');
  bottom.append(el('span','avatar-color-title','Fond de l’avatar'),infoTip('Cette couleur s’applique aux initiales et aux avatars prédéfinis. Elle est conservée lorsque vous utilisez une photo.','Fond de l’avatar'));
  const colorChoices=el('div','avatar-color-swatches');colorChoices.setAttribute('role','group');colorChoices.setAttribute('aria-label','Couleur de fond de l’avatar');
  const colorButtons=[];
  for(const [key,name] of AVATAR_COLORS){
    const choice=el('button','avatar-color-swatch swatch-'+key);choice.type='button';choice.dataset.color=key;
    choice.title=name;choice.setAttribute('aria-label','Fond '+name);
    choice.addEventListener('click',()=>{color=key;redraw();});colorButtons.push(choice);colorChoices.append(choice);
  }
  bottom.append(colorChoices);
  const remove=el('button','avatar-remove-photo','Retirer la photo');remove.type='button';
  panel.append(choices,upload,presets,bottom,remove);
  edit.addEventListener('click',()=>{panel.hidden=!panel.hidden;edit.setAttribute('aria-expanded',String(!panel.hidden));});
  function redraw(){
    const picture=avatarElement({...user,avatar_style:style,avatar_symbol:symbol,avatar_color:color,has_photo:user.has_photo},true,style==='photo'?(photo||''):'');
    sample.replaceChildren(picture,edit);
    initials.setAttribute('aria-pressed',String(style==='initials'));
    preset.setAttribute('aria-pressed',String(style==='symbol'));
    presets.hidden=style!=='symbol';
    for(const choice of colorButtons)choice.setAttribute('aria-pressed',String(choice.dataset.color===color));
    remove.hidden=style!=='photo';
    for(const button of presets.querySelectorAll('button'))button.setAttribute('aria-pressed',String(button.textContent===symbol));
  }
  initials.addEventListener('click',()=>{style='initials';redraw();});
  preset.addEventListener('click',()=>{style='symbol';redraw();});
  uploadButton.addEventListener('click',()=>upload.click());
  for(const icon of AVATAR_ICONS){
    const button=el('button','avatar-icon-choice',icon);button.type='button';button.setAttribute('aria-label','Avatar '+icon);
    button.addEventListener('click',()=>{symbol=icon;style='symbol';redraw();});presets.append(button);
  }
  upload.addEventListener('change',async()=>{
    const file=upload.files?.[0];if(!file)return;
    if(file.size>5*1024*1024){toast('Image trop volumineuse (5 Mo maximum avant recadrage)',true);upload.value='';return;}
    try{
      const objectUrl=URL.createObjectURL(file),picture=new Image();
      try{await new Promise((resolve,reject)=>{picture.onload=resolve;picture.onerror=()=>reject(Error('Image illisible'));picture.src=objectUrl;});}
      finally{URL.revokeObjectURL(objectUrl);}
      const canvas=document.createElement('canvas');canvas.width=192;canvas.height=192;
      const context=canvas.getContext('2d');const side=Math.min(picture.naturalWidth,picture.naturalHeight);
      if(!side)throw Error('Image vide');
      context.drawImage(picture,(picture.naturalWidth-side)/2,(picture.naturalHeight-side)/2,side,side,0,0,192,192);
      const newPhoto=canvas.toDataURL('image/png');
      if(newPhoto.length>350000)throw Error('Photo trop volumineuse après redimensionnement');
      photo=newPhoto;style='photo';redraw();panel.hidden=true;edit.setAttribute('aria-expanded','false');
    }catch(error){toast(error.message,true);upload.value='';}
  });
  remove.addEventListener('click',()=>{photo=null;user={...user,has_photo:false};style='initials';upload.value='';redraw();});
  redraw();
  return {element:root,panel,values:()=>({avatar_style:style,avatar_color:color,avatar_symbol:symbol,...(photo?{avatar_data:photo}:{})})};
}
function formField(title,initial='',type='text'){
  const label=el('label','profile-field');label.append(el('span','',title));
  const input=el('input');input.type=type;input.value=initial;input.autocomplete=type==='password'?'new-password':'off';
  label.append(input);if(type==='password')enhancePasswordInput(input);return {element:label,input};
}
async function showProfile(){
  if(!state.csrf)return;
  try{
    const {profile,admin_password_external,admin_password_source}=await api('profile');
    contentModal('Mon profil',body=>{
      const layout=el('div','access-layout profile-editor');
      const picker=avatarPicker(profile);
      const hero=el('section','profile-hero');hero.append(picker.element,(()=>{const copy=el('div','profile-hero-copy');copy.append(el('strong','','Mon profil'),el('small','','Modifiez votre photo ou votre avatar avec le petit bouton sur celui-ci.'));return copy;})());layout.append(hero,picker.panel);
      const name=formField('Nom affiché',userDisplayName(profile));
      const save=el('button','primary','Enregistrer mon profil');save.type='button';
      save.addEventListener('click',async()=>{
        save.disabled=true;
        try{const response=await api('profile',{method:'POST',json:{action:'profile',profile:{display_name:name.input.value,...picker.values()}}});
          state.user={...state.user,...response.profile};updateSessionButton(true);$('content-modal').close();toast('Profil mis à jour');}
        catch(e){toast(e.message,true);save.disabled=false;}
      });
      layout.append(name.element,save);
      if(admin_password_external){
        const securityTip=el('div','profile-security-hint');
        const securityMessage=admin_password_source==='profile'?'Le mot de passe de l’administrateur est enregistré sous forme de hachage dans le profil. Sa modification depuis l’interface sera disponible dans une prochaine version.':admin_password_source==='local'?'En mode autonome, vous êtes automatiquement administrateur depuis cet ordinateur. Protégez votre session du système.':'Le mot de passe de l’administrateur principal est défini sur le serveur par LIBREGED_PASSWORD. Il ne peut pas être changé depuis l’interface.';
        securityTip.append(el('span','','Sécurité du compte'),infoTip(securityMessage,'Sécurité du compte'));
        layout.append(securityTip);
      }else{
        const section=el('section','profile-password-section profile-card');
        const minimum=admin_password_source==='profile'?12:PASSWORD_MIN_LENGTH;
        section.append(sectionHeading('Sécurité du compte',`Utilisez au moins ${minimum} caractères. Le changement de mot de passe ferme les sessions actives.`));
        const old=formField('Mot de passe actuel','','password');const next=formField(`Nouveau mot de passe (${minimum} caractères minimum)`,'','password');
        const confirm=formField('Confirmer le nouveau mot de passe','','password');
        const change=el('button','secondary','Changer mon mot de passe');change.type='button';
        change.addEventListener('click',async()=>{
          if(next.input.value.length<minimum||next.input.value!==confirm.input.value)return toast(`Le nouveau mot de passe doit comporter au moins ${minimum} caractères et être confirmé.`,true);
          change.disabled=true;
          try{await api('profile',{method:'POST',json:{action:'password',old_password:old.input.value,new_password:next.input.value}});
            $('content-modal').close();await logout(false);toast('Mot de passe changé. Reconnectez-vous.');}
          catch(e){toast(e.message,true);change.disabled=false;}
        });
        section.append(old.element,next.element,confirm.element,change);
        layout.append(section);
      }
      const logoutButton=el('button','secondary profile-logout','Déconnexion');logoutButton.type='button';
      logoutButton.addEventListener('click',()=>{$('content-modal').close();void logout();});layout.append(logoutButton);
      if(location.protocol==='http:'&&state.network)layout.append(el('p','access-warning','Connexion HTTP non chiffrée : pour accéder à LibreGED depuis le réseau, configurez HTTPS avec un certificat de confiance sur le serveur.'));
      body.append(layout);
    });
    $('content-modal').classList.add('account-dialog');
  }catch(error){toast(error.message,true);}
}
async function showAccountEditor(user){
  if(!state.user.admin)return;
  contentModal('Modifier le compte — '+user.username,body=>{
    const form=el('div','access-layout profile-editor');
    const picker=avatarPicker({...user});
    const hero=el('section','profile-hero compact');hero.append(picker.element,(()=>{const copy=el('div','profile-hero-copy');copy.append(el('strong','',user.display_name||user.username),el('small','',user.username+' · '+(user.role==='contributor'?'Contributeur':'Lecteur')));return copy;})());form.append(hero,picker.panel);
    const back=el('button','secondary','Retour aux comptes');back.type='button';back.addEventListener('click',()=>{$('content-modal').close();void showAccounts();});form.append(back);
    const display=formField('Nom affiché',user.display_name||user.username);
    const identifier=formField('Identifiant de connexion',user.username);identifier.input.maxLength=32;
    const roleLabel=el('label','profile-field');const roleTitle=el('span','field-with-help');roleTitle.append(el('span','','Droits du compte'),infoTip('Lecteur : consultation et téléchargement. Contributeur : consultation et dépôt, sans suppression ni modification des documents. Les restrictions de dossiers restent prioritaires.','Droits du compte'));roleLabel.append(roleTitle);
    const role=el('select','access-role-select');for(const [value,label] of [['reader','Lecteur — consultation'],['contributor','Contributeur — consultation et dépôt']]){
      const option=el('option','',label);option.value=value;role.append(option);}
    role.value=user.role;roleLabel.append(role);
    const activeLabel=el('label','profile-toggle');const active=el('input');active.type='checkbox';active.checked=Boolean(user.enabled);
    activeLabel.append(active,el('span','','Compte actif (autoriser les connexions)'));
    const save=el('button','primary','Enregistrer les modifications');save.type='button';
    save.addEventListener('click',async()=>{
      save.disabled=true;let username=user.username;
      try{
        if(identifier.input.value.trim().toLowerCase()!==username){
          const renamed=await api('users',{method:'POST',json:{action:'rename',username,new_username:identifier.input.value}});username=renamed.username;
        }
        await api('users',{method:'POST',json:{action:'profile',username,profile:{display_name:display.input.value,...picker.values()}}});
        if(role.value!==user.role)await api('users',{method:'POST',json:{action:'role',username,role:role.value}});
        if(active.checked!==Boolean(user.enabled))await api('users',{method:'POST',json:{action:'enabled',username,enabled:active.checked}});
        $('content-modal').close();await showAccounts();toast('Compte mis à jour : '+username);
      }catch(e){toast('Modification incomplète : '+e.message+'. Vérifiez la fiche du compte.',true);save.disabled=false;}
    });
    form.append(display.element,identifier.element,roleLabel,activeLabel,save);
    const security=el('section','profile-password-section profile-card');security.append(sectionHeading('Sécurité et récupération locale','Sans courriel : l’administrateur peut réinitialiser le mot de passe. Toute session active du compte est alors fermée. 5 tentatives erronées verrouillent le compte pendant 15 minutes.'));
    const password=formField('Nouveau mot de passe (8 caractères minimum)','','password');
    const passwordConfirm=formField('Confirmer le nouveau mot de passe','','password');
    const reset=el('button','secondary','Réinitialiser le mot de passe');reset.type='button';
    reset.addEventListener('click',async()=>{
      if(password.input.value.length<PASSWORD_MIN_LENGTH||password.input.value!==passwordConfirm.input.value)return toast('Mot de passe de 8 caractères minimum et confirmation identique requis.',true);
      reset.disabled=true;
      try{await api('users',{method:'POST',json:{action:'password',username:user.username,password:password.input.value}});
        $('content-modal').close();await showAccounts();toast('Mot de passe réinitialisé ; sessions révoquées.');}
      catch(e){toast(e.message,true);reset.disabled=false;}
    });
    security.append(password.element,passwordConfirm.element,reset);
    if(user.locked_until>Date.now()/1000){
      const unlock=el('button','secondary','Déverrouiller le compte');unlock.type='button';
      unlock.addEventListener('click',async()=>{
        try{await api('users',{method:'POST',json:{action:'unlock',username:user.username}});$('content-modal').close();await showAccounts();toast('Compte déverrouillé');}
        catch(e){toast(e.message,true);}
      });security.append(unlock);
    }
    const remove=el('button','secondary profile-danger','Supprimer définitivement ce compte');remove.type='button';
    remove.addEventListener('click',async()=>{
      if(remove.dataset.confirm!=='yes'){remove.dataset.confirm='yes';remove.textContent='Confirmer la suppression de '+user.username;return;}
      try{await api('users',{method:'POST',json:{action:'delete',username:user.username}});$('content-modal').close();await showAccounts();toast('Compte supprimé');}
      catch(e){toast(e.message,true);}
    });
    security.append(remove);form.append(security);body.append(form);
  });
  $('content-modal').classList.add('account-dialog');
}
async function showAccounts(){
  if(!state.user.admin)return;
  try{
    const {users}=await api('users');
    contentModal('Comptes et accès',body=>{
      const wrap=el('div','access-layout accounts-manager');
      const hero=el('section','profile-hero accounts-hero');hero.append(avatarElement(state.user,true),(()=>{const copy=el('div','profile-hero-copy');copy.append(el('strong','','Comptes et accès'),el('small','','Administration locale des utilisateurs, profils, droits et sécurité.'));return copy;})(),infoTip('Lecteur : consultation et téléchargement. Contributeur : consultation et dépôt, sans suppression ni modification des documents. Les restrictions de dossiers restent prioritaires.','Règles des comptes'));wrap.append(hero);
      const adminRow=el('div','access-account-row');
      const admDetails=el('div','access-account-identity');admDetails.append(avatarElement(state.user),el('strong','','Administrateur principal'),el('small','','admin · Accès permanent'));
      const adminEdit=el('button','secondary','Mon profil');adminEdit.type='button';adminEdit.addEventListener('click',()=>{$('content-modal').close();void showProfile();});
      adminRow.append(admDetails,adminEdit);wrap.append(adminRow,sectionHeading('Comptes existants','Cliquez sur Modifier pour changer les droits, le profil, le mot de passe, l’activation ou le verrouillage d’un compte.'));
      const list=el('div','access-account-list');
      for(const user of users){
        const row=el('div','access-account-row');const identity=el('div','access-account-identity');
        const detail=el('div','access-account-label');
        detail.append(el('strong','',user.display_name||user.username),el('small','',user.username+' · '+(user.role==='contributor'?'Contributeur':'Lecteur')));
        let status=user.enabled?'Actif':'Désactivé';if(user.locked_until>Date.now()/1000)status='Verrouillé jusqu’au '+new Date(user.locked_until*1000).toLocaleTimeString();
        detail.append(el('small','',status+' · Dernière connexion : '+(user.last_login_at?new Date(user.last_login_at*1000).toLocaleDateString():'jamais')));
        identity.append(avatarElement(user),detail);
        const edit=el('button','secondary','Modifier');edit.type='button';edit.addEventListener('click',()=>{$('content-modal').close();void showAccountEditor(user);});
        row.append(identity,edit);list.append(row);
      }
      if(!users.length)list.append(el('p','access-note','Aucun compte secondaire.'));
      const form=el('form','access-create-form profile-card');form.append(sectionHeading('Ajouter un compte','Aucun courriel n’est envoyé. Choisissez un mot de passe d’au moins 8 caractères et un rôle adapté au besoin.'));
      const username=el('input');username.placeholder='Identifiant (ex. : marie)';username.autocomplete='off';username.required=true;username.minLength=3;username.maxLength=32;
      const display=el('input');display.placeholder='Nom affiché (facultatif)';display.maxLength=60;
      const password=el('input');password.type='password';password.placeholder='Mot de passe (8 caractères minimum)';password.required=true;password.minLength=8;password.autocomplete='new-password';
      const role=el('select','access-role-select');role.setAttribute('aria-label','Type de compte');
      for(const [value,title] of [['reader','Lecteur — consulter et télécharger'],['contributor','Contributeur — consulter et déposer']]){
        const option=el('option','',title);option.value=value;role.append(option);
      }
      role.value='contributor';const create=el('button','primary','Créer le compte');create.type='submit';enhancePasswordInput(password,'Afficher ou masquer le mot de passe du nouveau compte');
      form.append(username,display,password.parentNode,role,create);
      form.addEventListener('submit',async e=>{
        e.preventDefault();create.disabled=true;
        try{await api('users',{method:'POST',json:{action:'create',username:username.value,display_name:display.value,password:password.value,role:role.value}});
          $('content-modal').close();await showAccounts();toast('Compte créé');}
        catch(err){toast(err.message,true);create.disabled=false;}
      });
      wrap.append(list,form);
      if(location.protocol==='http:'&&state.network)wrap.append(el('p','access-warning','Attention : les identifiants transitent sans chiffrement sur HTTP. Configurer HTTPS avant l’ouverture à d’autres appareils ou utilisateurs.'));
      wrap.append((()=>{const foot=el('div','accounts-footer-note');foot.append(el('span','', 'Sécurité locale active'),infoTip('5 tentatives infructueuses verrouillent un compte pendant 15 minutes. L’administrateur peut le déverrouiller. Les sessions sont révoquées lors des changements sensibles.','Sécurité des comptes'));return foot;})());
      body.append(wrap);
    });
    $('content-modal').classList.add('account-dialog');
  }catch(e){toast(e.message,true);}
}
async function logout(notifyServer=true){
  if(!state.network)return;
  if(notifyServer){try{await api('logout',{method:'POST',json:{}});}catch(e){toast(e.message,true);}}
  state.csrf='';state.user={username:'',admin:false};state.selected=null;
  state.cache.clear();state.opened=new Set(['']);state.search=false;++state.previewSeq;++state.searchSeq;
  clearMetadata();setActions(false);$('search').value='';$('tag-filter').value='';
  updateSessionButton(false);$('auth-overlay').hidden=false;$('auth-username').value=localStorage.getItem('libreged-last-user')||'';$('auth-password').value='';
  $('tree').replaceChildren();$('preview-stage').replaceChildren();$('details-stage').replaceChildren();
  $('tag-cloud').replaceChildren();$('btn-accounts').hidden=true;
  setStatus('Session terminée');
}
function showFolderColors(){
  const item=state.selected;
  if(!item?.folder||!item.path)return;
  contentModal('Couleur du dossier',body=>{
    const editor=el('div','folder-palette-editor');
    let chosen=item.color||'default';
    let customColor=folderColorHex(chosen)||'#6b8eb8';
    const intro=el('div','folder-palette-preview');
    const sample=el('div','folder-palette-sample');sample.append(svg('folder'));
    const caption=el('div','folder-palette-summary');
    const name=el('strong','',item.name),shadeLabel=el('span','');
    caption.append(name,shadeLabel);intro.append(sample,caption);editor.append(intro);
    const palette=el('div','folder-color-dots');
    palette.setAttribute('role','group');palette.setAttribute('aria-label','Couleurs prédéfinies');
    const presetButtons=[];
    function updatePreview(){
      const color=folderColorHex(chosen)||folderNamedColors[chosen]||folderNamedColors.default;
      sample.style.setProperty('--folder-preview-color',color);
      shadeLabel.textContent=folderColorHex(chosen)?'Personnalisée · '+color.toUpperCase():(folderColorChoices.find(([id])=>id===chosen)?.[1]||'Standard');
      for(const button of presetButtons)button.setAttribute('aria-pressed',String(button.dataset.color===chosen));
      customPicker.classList.toggle('selected',Boolean(folderColorHex(chosen)));
      picker.value=customColor;
      apply.disabled=chosen===(item.color||'default');
    }
    for(const [id,label] of folderColorChoices){
      const button=el('button','folder-color-dot');button.type='button';button.dataset.color=id;
      button.title=label;button.setAttribute('aria-label',label);
      button.style.setProperty('--folder-dot-color',folderNamedColors[id]);
      const mark=svg('folder');mark.setAttribute('aria-hidden','true');button.append(mark);
      button.addEventListener('click',()=>{chosen=id;updatePreview();});
      palette.append(button);presetButtons.push(button);
    }
    const customGroup=el('div','folder-custom-color-group');
    const customPicker=el('label','folder-custom-color');customPicker.title='Couleur personnalisée';
    const customSymbol=el('span','folder-custom-symbol');customSymbol.append(svg('palette'));
    const picker=el('input');picker.type='color';picker.value=customColor;
    picker.setAttribute('aria-label','Choisir une couleur personnalisée');
    picker.addEventListener('input',()=>{customColor=picker.value;chosen=customColor;updatePreview();});
    picker.addEventListener('change',()=>{customColor=picker.value;chosen=customColor;updatePreview();});
    customPicker.append(customSymbol,picker);
    customGroup.append(customPicker,el('span','','Personnalisée'));
    const selector=el('div','folder-palette-selector');selector.append(palette,customGroup);editor.append(selector);
    const foot=el('div','folder-palette-actions');
    const reset=el('button','secondary','Réinitialiser');reset.type='button';
    reset.title='Revenir à la couleur standard';
    reset.addEventListener('click',()=>{chosen='default';updatePreview();});
    const apply=el('button','primary','Enregistrer');apply.type='button';
    apply.addEventListener('click',async()=>{
      apply.disabled=true;
      try{
        const {item:result}=await api('folder-color',{method:'POST',json:{path:item.path,color:chosen}});
        $('content-modal').close();
        if(state.selected?.path===item.path)state.selected={...state.selected,color:result.color};
        await refreshTree();
        if(state.selected?.path===item.path)await selectItem(state.selected);
        toast('Couleur du dossier enregistrée');
      }catch(error){apply.disabled=false;toast(error.message,true);}
    });
    foot.append(reset,apply);editor.append(foot);body.append(editor);
    updatePreview();
  });
}

async function renameSelected(){const item=state.selected;if(!item)return;
  const name=await askModal('Renommer','Indiquez le nouveau nom :',{value:item.name,label:'Nouveau nom'});
  if(!name||name===item.name)return;
  await doMove(item.path,join(parentOf(item.path),name));}
// Les destinations sont des répertoires, jamais des chemins à saisir.
// La vérification est répétée dans le moteur (Store.move), y compris pour les API directes.
function moveTargetProblem(item,folder){
  if(!item?.path)return 'Aucun élément à déplacer.';
  if(folder===parentOf(item.path))return 'Ce dossier est déjà le dossier d’origine.';
  if(item.folder&&(folder===item.path||folder.startsWith(item.path+'/')))
    return 'Impossible de déplacer un dossier dans lui-même ou l’un de ses sous-dossiers.';
  return '';
}
function moveSelected(){
  const current=state.selected;
  if(!current?.path||!state.user.admin)return;
  // Figé à l’ouverture pour que changer la sélection derrière la fenêtre
  // n’entraîne jamais le déplacement d’un autre document.
  const item={...current};
  const origin=parentOf(item.path);
  let destination=origin;
  let busy=false;
  const nodes=new Map();
  contentModal('Déplacer un élément',body=>{
    const introduction=el('p','move-dialog-intro','Choisissez le dossier de destination dans la bibliothèque. Le nom de l’élément sera conservé.');
    const source=el('div','move-dialog-source');
    source.append(el('span','move-dialog-caption','Élément à déplacer'),el('strong','move-dialog-filename',item.name));
    const label=el('label','move-dialog-caption','Dossier de destination');
    label.htmlFor='move-tree-picker';
    const browser=el('div','move-tree-browser');browser.id='move-tree-picker';browser.setAttribute('role','group');browser.setAttribute('aria-label','Parcourir les dossiers de la bibliothèque');
    const tree=el('div','move-tree');browser.append(tree);
    const selection=el('div','move-dialog-selection');selection.setAttribute('aria-live','polite');
    const pathLabel=el('strong','move-selected-path');
    const hint=el('span','move-selected-hint');selection.append(pathLabel,hint);
    const error=el('p','move-dialog-error');error.setAttribute('role','alert');error.hidden=true;
    const actions=el('div','move-dialog-actions');
    const cancel=el('button','secondary','Annuler');cancel.type='button';
    const confirm=el('button','primary','Déplacer ici');confirm.type='button';confirm.disabled=true;
    cancel.addEventListener('click',()=>$('content-modal').close());
    function updateSelection(){
      for(const node of nodes.values()){
        const selected=node.path===destination;
        node.entry.classList.toggle('selected',selected);
        node.entry.setAttribute('aria-pressed',String(selected));
      }
      pathLabel.textContent='Documents'+(destination?' / '+destination.split('/').join(' / '):'');
      const problem=moveTargetProblem(item,destination);
      hint.textContent=problem||'Le document sera déplacé ici sans changer de nom.';
      confirm.disabled=busy||!!problem;
      error.hidden=true;
    }
    function selectDestination(path){
      if(item.folder&&(path===item.path||path.startsWith(item.path+'/')))return;
      destination=path;
      updateSelection();
    }
    function makeNode(path,name){
      const node={path,loaded:false,expanded:false,pending:null};
      node.wrapper=el('div','move-tree-node');
      const line=el('div','move-tree-line');
      const toggle=el('button','move-tree-toggle');toggle.type='button';
      toggle.append(svg('chevr'));toggle.title='Déplier / replier';
      toggle.setAttribute('aria-label','Déplier ou replier '+name);
      toggle.setAttribute('aria-expanded','false');
      const entry=el('button','move-tree-entry');entry.type='button';
      entry.title='Documents'+(path?' / '+path.split('/').join(' / '):'');entry.append(svg('folder'),el('span','move-tree-name',name));
      const forbidden=item.folder&&(path===item.path||path.startsWith(item.path+'/'));
      if(forbidden){entry.disabled=true;entry.title='Destination interdite : dossier déplacé ou descendant';}
      entry.setAttribute('aria-pressed',String(destination===path));
      entry.classList.toggle('selected',destination===path);
      entry.addEventListener('click',()=>selectDestination(path));
      entry.addEventListener('dblclick',()=>{void expandNode(node);});
      toggle.addEventListener('click',()=>{if(node.expanded){collapseNode(node);}else{void expandNode(node);}});
      line.append(toggle,entry);
      node.children=el('div','move-tree-children');node.children.hidden=true;
      node.wrapper.append(line,node.children);
      node.toggle=toggle;node.entry=entry;
      nodes.set(path,node);
      return node;
    }
    function collapseNode(node){
      node.expanded=false;node.children.hidden=true;
      node.toggle.setAttribute('aria-expanded','false');node.wrapper.classList.remove('expanded');
    }
    async function expandNode(node){
      node.expanded=true;node.children.hidden=false;
      node.toggle.setAttribute('aria-expanded','true');node.wrapper.classList.add('expanded');
      if(node.loaded)return;
      if(node.pending)return node.pending;
      node.children.replaceChildren(el('p','move-tree-status','Chargement des dossiers…'));
      node.pending=(async()=>{
        try{
          const {items}=await api('list?path='+encodeURIComponent(node.path));
          if(!$('content-modal').open||!browser.isConnected)return;
          node.children.replaceChildren();
          const folders=(items||[]).filter(entry=>entry.folder);
          if(!folders.length)node.children.append(el('p','move-tree-status','Aucun sous-dossier'));
          for(const folder of folders)node.children.append(makeNode(folder.path,folder.name).wrapper);
          node.loaded=true;
        }catch(e){
          if(!$('content-modal').open||!browser.isConnected)return;
          node.children.replaceChildren(el('p','move-tree-error','Lecture impossible : '+e.message));
        }finally{node.pending=null;}
      })();
      return node.pending;
    }
    const root=makeNode('','Documents');tree.append(root.wrapper);
    updateSelection();
    actions.append(cancel,confirm);
    body.append(introduction,source,label,browser,selection,error,actions);
    confirm.addEventListener('click',async()=>{
      const problem=moveTargetProblem(item,destination);
      if(busy||problem)return;
      busy=true;updateSelection();confirm.textContent='Déplacement…';cancel.disabled=true;
      const succeeded=await doMove(item.path,join(destination,item.name));
      if(succeeded){$('content-modal').close();return;}
      busy=false;cancel.disabled=false;confirm.textContent='Déplacer ici';
      updateSelection();error.textContent='Le déplacement a échoué. Vérifiez le message d’erreur et choisissez éventuellement un autre dossier.';error.hidden=false;
    });
    // Ouvrir la chaîne d’ancêtres du dossier d’origine : l’utilisateur
    // retrouve immédiatement sa position dans l’arborescence.
    void (async()=>{
      await expandNode(root);
      for(const path of folderAncestorPaths(origin)){
        const node=nodes.get(path);if(!node)break;
        await expandNode(node);
      }
      nodes.get(origin)?.entry.scrollIntoView?.({block:'nearest'});
    })();
  });
  $('content-modal').classList.add('move-dialog');
}
async function doMove(source,destination){try{
  await runAction('move','Déplacement / renommage',dirname(source),async()=>{
    const {item}=await api('move',{method:'POST',json:{source,destination}});
    state.opened.add(parentOf(item.path));await refreshTree();await refreshTags();await selectItem(item);
  });toast('Élément déplacé/renommé');return true;
}catch(e){toast(e.message,true);return false;}}
async function deleteSelected(){const item=state.selected;if(!item)return;
  const ok=await askModal('Mettre à la corbeille',`« ${item.name} » — ${t('confirmDelete')}`,{hideInput:true,confirm:'Mettre à la corbeille',danger:true});
  if(!ok)return;
  try{await runAction('delete','Mise à la corbeille',item.name,async()=>{
    await api('delete',{method:'POST',json:{path:item.path}});state.selected=null;++state.previewSeq;
    resetPreviewAfterSearch();await refreshTree();await refreshTags();
  });toast('Élément placé dans la corbeille');
  }catch(e){toast(e.message,true);}
}
async function saveMetadata(){
  const item=state.selected;if(!item)return;commitTagEntry();
  try{
    await runAction('meta','Enregistrement des métadonnées',item.name||'Bibliothèque',async()=>{
      const payload=item.folder?{tags:$('meta-tags').value}:{author:$('meta-author').value,tags:$('meta-tags').value,version:$('meta-version').value,comment:$('meta-comment').value};
      const {meta}=await api('meta',{method:'POST',json:{path:item.path,meta:payload}});
      if(state.selected?.path===item.path)populateMetadata(meta);
      await refreshTags();
    });
    if(state.mainTab==='details')renderFileDetails();
    toast(item.folder?'Tags du dossier enregistrés : héritage mis à jour':t('saved'));
  }catch(e){toast(e.message,true);}
}
async function uploadFiles(files,folder='',preservePath=false){
  if(!state.user.admin&&state.user.role!=='contributor')return toast('Dépôt non autorisé pour ce compte',true);
  const array=Array.from(files);if(!array.length)return;
  if(busyActions.has('upload')){toast('Une importation est déjà en cours.',true);return;}
  busyActions.add('upload');
  const totalBytes=array.reduce((sum,file)=>sum+file.size,0);
  let completedBytes=0,ok=0,failed=0,lastUploaded=null;
  const made=new Set();
  const task=beginProgress('upload','Importation des fichiers','Préparation des transferts…',0);
  setStatus('Import en cours : 0/'+array.length);
  try{
    for(const [i,file] of array.entries()){
      try{
        let base=folder;
        if(preservePath&&file.webkitRelativePath){
          const parts=file.webkitRelativePath.split('/').slice(0,-1);
          for(const part of parts){const parent=base;base=join(base,part);
            if(made.has(base))continue;
            try{await api('mkdir',{method:'POST',json:{parent,name:part}});}catch(e){if(!e.message.includes('déjà'))throw e;}
            made.add(base);
          }
        }
        let last=0;
        const uploaded=bytes=>{
          last=bytes;
          const transferred=completedBytes+last;
          const pct=totalBytes?transferred/totalBytes*100:(i/array.length*100);
          task.update(Math.min(99,pct),(i+1)+' / '+array.length+' fichiers · '+prettySize(transferred)+' / '+prettySize(totalBytes)+' · '+file.name);
        };
        uploaded(0);
        const response=await uploadRequest(file,base,uploaded);
        lastUploaded=response.item||{path:join(base,file.name)};
        state.opened.add(base);ok++;
      }catch(e){failed++;toast(file.name+' : '+e.message,true);}
      completedBytes+=file.size;
      task.update(Math.min(99,totalBytes?completedBytes/totalBytes*100:(i+1)/array.length*100),(i+1)+' / '+array.length+' fichiers traités · '+ok+' réussi(s)'+(failed?' · '+failed+' erreur(s)':''));
      setStatus('Import en cours : '+(i+1)+'/'+array.length);
    }
    task.update(null,'Finalisation de l’import et lancement de l’indexation…');
    try{if(ok&&state.user.admin){state.indexSyncPending=true;await api('reindex',{method:'POST',json:{}});}}catch(e){toast('Réindexation : '+e.message,true);}
    // L'API /list lit immédiatement le système de fichiers, indépendamment
    // de l'indexation asynchrone. Ne pas relancer une ancienne recherche :
    // ouvrir le dossier réellement alimenté et repérer le document importé.
    if(lastUploaded?.path){
      await openFolderInTree(parentOf(lastUploaded.path),lastUploaded.path,{preserveOpened:true});
    }else{
      await refreshTree();
    }
    setStatus(ok+' fichier(s) importé(s)'+(failed?' · '+failed+' erreur(s)':''));
    task.finish(failed===0,ok+' fichier(s) importé(s)'+(failed?' · '+failed+' erreur(s)':''));
    if(ok)toast(ok+' fichier(s) importé(s)');
  }catch(e){task.finish(false,e.message);toast('Importation : '+e.message,true);}
  finally{busyActions.delete('upload');}
}
async function refreshIndex(){
  // Une indexation n'est jamais un Rafraîchir/RAZ : garder la navigation,
  // les filtres, l'élément sélectionné et l'aperçu en place.
  const previousPending=state.indexSyncPending;
  try{
    state.indexSyncPending=true;
    const task=activeProgress.get('index')||beginProgress('index','Indexation de la bibliothèque','Démarrage…',0);
    const info=await api('reindex',{method:'POST',json:{}});
    toast(info.started?'Réindexation lancée ; votre dossier reste ouvert.':'Indexation déjà en cours ; votre dossier reste ouvert.');
  }catch(e){
    state.indexSyncPending=previousPending;
    activeProgress.get('index')?.finish(false,e.message);
    toast(e.message,true);
  }
}
async function showTrash(){try{
  const {items}=await api('trash');contentModal('Corbeille',body=>{
    body.append(el('p','subtle','Les éléments supprimés sont conservés dans data/trash jusqu’à leur restauration ou suppression manuelle.'));
    if(!items.length)body.append(el('p','subtle','La corbeille est vide.'));
    for(const item of items){
      const row=el('div','trash-row');const details=el('div','');details.append(el('b','',item.name));details.append(el('div','subtle',item.original_path+' · '+item.removed_at));
      const btn=el('button','secondary','Restaurer');btn.addEventListener('click',async()=>{
        try{await runAction('restore','Restauration depuis la corbeille',item.name,async()=>{await api('restore',{method:'POST',json:{id:item.id}});$('content-modal').close();await refreshTree();await refreshTags();});toast('Élément restauré');}
        catch(e){toast(e.message,true);}
      });row.append(details,btn);body.append(row);
    }
  });
}catch(e){toast(e.message,true);}}
async function showBackups(){
  const tr=(fr,en)=>state.lang==='en'?en:fr;
  try{
    const initial=await api('backups');
    contentModal(tr('Sauvegarde et restauration','Backup and restore'),body=>{
      $('content-modal').classList.add('backup-dialog');
      const section=(title)=>{const box=el('section','backup-section');box.append(el('h3','',title));body.append(box);return box;};
      const fields=new Map();const field=(box,label,control)=>{const wrap=el('label','backup-field');wrap.append(el('span','',label),control);box.append(wrap);fields.set(control,wrap);return control;};
      const action=(box,label,fn)=>{const b=el('button','',label);b.type='button';b.addEventListener('click',fn);box.append(b);return b;};
      const home=section(tr('Votre bibliothèque','Your library'));const summary=el('p','backup-summary');home.append(summary);const homeActions=el('div','backup-home-actions');home.append(homeActions);const homeStart=action(homeActions,tr('Sauvegarder maintenant','Back up now'),()=>requestManualBackup());homeStart.classList.add('backup-primary');const homeRestore=action(homeActions,tr('Restaurer mes documents','Restore my documents'),()=>navigate('restore'));const homeLinks=el('div','backup-home-links');home.append(homeLinks);const homeSchedule=action(homeLinks,tr('Sauvegarde automatique','Automatic backup'),()=>navigate('schedule'));const homeSettings=action(homeLinks,tr('Paramètres de sauvegarde','Backup settings'),()=>navigate('settings'));const homeHistory=action(homeLinks,tr('Historique des sauvegardes','Backup history'),()=>navigate('history'));const homeUnlock=action(homeLinks,tr('Déverrouiller la protection','Unlock protection'),()=>openManualUnlock(false));if(typeof svg==='function'){homeStart.prepend(svg('reindex'));homeRestore.prepend(svg('history'));homeSchedule.prepend(svg('history'));homeSettings.prepend(svg('settings'));homeHistory.prepend(svg('list'));homeUnlock.prepend(svg('lock'));}
      const cfg=initial.config,manual=section(tr('Emplacement des sauvegardes','Backup location'));let submitting=false,last=initial,page='home';
      const protectionNotice=el('p','backup-protection-notice');protectionNotice.setAttribute('role','status');home.append(protectionNotice);
      const manualUnlock=el('div','backup-inline-unlock backup-manual-unlock');manualUnlock.hidden=true;home.append(manualUnlock);
      const manualUnlockTitle=el('strong');const manualUnlockHelp=el('p','subtle');manualUnlock.append(manualUnlockTitle,manualUnlockHelp);
      const manualPassword=el('input');manualPassword.type='password';manualPassword.autocomplete='off';field(manualUnlock,tr('Mot de passe de sauvegarde','Backup password'),manualPassword);
      const manualReveal=action(manualUnlock,tr('Afficher le mot de passe','Show password'),()=>{const show=manualPassword.type==='password';manualPassword.type=show?'text':'password';manualReveal.textContent=show?tr('Masquer le mot de passe','Hide password'):tr('Afficher le mot de passe','Show password');});
      const manualError=el('p','backup-unlock-error');manualError.setAttribute('role','alert');manualUnlock.append(manualError);const manualNav=el('div','backup-wizard-nav');manualUnlock.append(manualNav);
      let manualStart=false;const manualCancel=action(manualNav,tr('Annuler','Cancel'),()=>{clearManualUnlock();render(last);});const manualGo=action(manualNav,tr('Déverrouiller','Unlock'),()=>finishManualUnlock());manualGo.classList.add('backup-primary');
      manualPassword.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();finishManualUnlock();}});
      function clearManualUnlock(){manualUnlock.hidden=true;manualStart=false;manualPassword.value='';manualPassword.type='password';manualReveal.textContent=tr('Afficher le mot de passe','Show password');manualError.textContent='';}
      function openManualUnlock(start){if(submitting||last.status.state==='running'||last.recovery?.state==='running')return;clearManualUnlock();manualStart=start;manualUnlock.hidden=false;manualUnlockTitle.textContent=start?tr('Déverrouiller et sauvegarder','Unlock and back up'):tr('Déverrouiller la protection','Unlock protection');manualUnlockHelp.textContent=start?tr('Saisissez votre mot de passe. La sauvegarde chiffrée démarrera automatiquement.','Enter your password. The encrypted backup will start automatically.'):tr('Saisissez votre mot de passe pour réactiver les sauvegardes chiffrées.','Enter your password to resume encrypted backups.');manualGo.textContent=manualUnlockTitle.textContent;render(last);manualPassword.focus?.();}
      function requestManualBackup(){if(last.config.encrypted&&!last.unlocked)return openManualUnlock(true);return submit(true);}
      async function finishManualUnlock(){if(submitting||manualUnlock.hidden||last.status.state==='running'||last.recovery?.state==='running')return;if(!manualPassword.value){manualError.textContent=tr('Saisissez votre mot de passe de sauvegarde.','Enter your backup password.');return;}const start=manualStart;submitting=true;unlockEpoch++;manualError.textContent='';render(last);try{const result=await api('backups',{method:'POST',json:{action:'unlock',password:manualPassword.value,start}});if(!result.unlocked||!result.config.encrypted)throw new Error(tr('La protection reste verrouillée.','Protection is still locked.'));clearManualUnlock();render(result);if(!start)toast(tr('Protection déverrouillée','Protection unlocked'));}catch(e){if(!manualUnlock.hidden){manualError.textContent=e.message.includes(' / ')?e.message.split(' / ')[state.lang==='en'?1:0]:e.message;manualPassword.value='';}else onError(e);}finally{submitting=false;unlockEpoch++;render(last);if(!manualUnlock.hidden)manualPassword.focus?.();}}

      home.append(el('p','subtle',tr('Les documents restent consultables pendant la sauvegarde.','Documents remain available to read during backup.')));
      const directory=field(manual,tr('Dossier de destination (sur le serveur en réseau)','Destination folder (on server in network mode)'),el('input'));directory.value=cfg.directory;
      const protection=section(tr('Protection des sauvegardes','Backup protection'));
      const encrypted=el('input');encrypted.type='checkbox';encrypted.checked=!!cfg.encrypted;field(protection,tr('Chiffrer toutes les nouvelles sauvegardes (AES-256)','Encrypt all new backups (AES-256)'),encrypted);
      const password=el('input');password.type='password';password.autocomplete='new-password';field(protection,tr('Mot de passe de sauvegarde (12 caractères minimum)','Backup password (12 characters minimum)'),password);
      const confirm=el('input');confirm.type='password';confirm.autocomplete='new-password';field(protection,tr('Confirmer le mot de passe','Confirm password'),confirm);
      const change=el('input');change.type='checkbox';field(protection,tr('Changer le mot de passe des prochaines sauvegardes','Change password for future backups'),change);
      const lockStatus=el('p','subtle');const protectionHelp=el('p','subtle',tr('Conservez le mot de passe : sans lui, la restauration est impossible. Après chaque redémarrage, saisissez-le de nouveau puis enregistrez pour reprendre la planification chiffrée. Les anciennes archives gardent leur mot de passe.','Keep your password: without it recovery is impossible. After each restart, enter it again and save to resume encrypted scheduling. Older archives retain their original password.'));protection.append(lockStatus,protectionHelp);
      const toggleProtection=()=>{encrypted.disabled=!last.crypto_available&&!last.config.encrypted;password.disabled=!encrypted.checked;change.disabled=!encrypted.checked||!last.config.encrypted;if(change.disabled)change.checked=false;confirm.disabled=!encrypted.checked||(last.config.encrypted&&!change.checked);if(confirm.disabled)confirm.value='';if(!encrypted.checked)password.value='';fields.get(password).hidden=!encrypted.checked||(last.config.encrypted&&last.unlocked&&!change.checked);fields.get(confirm).hidden=confirm.disabled;fields.get(change).hidden=change.disabled||page==='unlock';fields.get(encrypted).hidden=page==='unlock';protectionHelp.hidden=!encrypted.checked;};encrypted.addEventListener('change',toggleProtection);change.addEventListener('change',toggleProtection);toggleProtection();
      const automatic=section(tr('Sauvegarde automatique','Automatic backup'));
      automatic.append(el('p','subtle',tr('LibreGED doit fonctionner à l’heure prévue. Seule la dernière échéance manquée sera rattrapée au redémarrage.','LibreGED must be running at the scheduled time. Only the most recent missed occurrence is caught up on restart.')));
      const enabled=el('input');enabled.type='checkbox';enabled.checked=cfg.enabled;field(automatic,tr('Activer la planification','Enable scheduling'),enabled);
      const frequency=el('select');for(const [v,label] of [['daily',tr('Tous les jours','Daily')],['weekly',tr('Tous les lundis','Every Monday')],['monthly',tr('Le premier du mois','First of month')]]){const opt=el('option','',label);opt.value=v;frequency.append(opt);}frequency.value=cfg.frequency;field(automatic,tr('Fréquence','Frequency'),frequency);
      const hour=el('input');hour.type='time';hour.value=cfg.hour;field(automatic,tr('Heure du serveur','Server time'),hour);
      const retention=el('input');retention.type='number';retention.min=0;retention.max=365;retention.value=cfg.retention;field(automatic,tr('Sauvegardes automatiques à conserver (0 = toutes)','Automatic backups to retain (0 = all)'),retention);
      const toggleSchedule=()=>{for(const control of [frequency,hour,retention])fields.get(control).hidden=!enabled.checked;};enabled.addEventListener('change',toggleSchedule);toggleSchedule();
      const status=el('p','subtle');status.setAttribute('role','status');const progress=el('progress');progress.setAttribute('aria-label',tr('Progression de la sauvegarde','Backup progress'));progress.max=1;progress.value=0;const backupSteps=el('ol','backup-numbered-steps');home.append(backupSteps,status,progress);
      const history=section(tr('Historique des sauvegardes','Backup history'));const entries=el('div');history.append(entries);
      const restore=section(tr('Restaurer une bibliothèque','Restore a library'));
      const stepTitle=el('p','backup-step');const wizardSteps=el('ol','backup-numbered-steps');restore.append(wizardSteps,stepTitle);const sourcePanel=el('div','backup-wizard-panel'),modePanel=el('div','backup-wizard-panel'),confirmPanel=el('div','backup-wizard-panel');restore.append(sourcePanel,modePanel,confirmPanel);const sourceSelect=el('select');for(const [v,t] of [['history',tr('Mes sauvegardes','My backups')],['file',tr('Un autre fichier','Another file')],['server',tr('Emplacement sur le serveur (avancé)','Server location (advanced)')]]){const o=el('option','',t);o.value=v;sourceSelect.append(o);}sourceSelect.value='history';field(sourcePanel,tr('Source de la sauvegarde','Backup source'),sourceSelect);fields.get(sourceSelect).hidden=true;const sourceLinks=el('div','backup-source-links');sourcePanel.append(sourceLinks);const sourceButton=action(sourceLinks,tr('Mes sauvegardes','My backups'),()=>chooseSource('history'));const fileButton=action(sourceLinks,tr('Autre fichier…','Other file…'),()=>{chooseSource('file');external.click();});const sourceAdvanced=el('details','backup-advanced');sourceAdvanced.append(el('summary','',tr('Options avancées','Advanced options')));const serverButton=action(sourceAdvanced,tr('Sur le serveur…','On the server…'),()=>chooseSource('server'));serverButton.classList.add('backup-advanced-link');
      const recoveryHistory=field(sourcePanel,tr('Depuis l’historique','From history'),el('select'));
      const archive=field(sourceAdvanced,tr('Chemin absolu de l’archive ZIP ou LGBAK','Absolute ZIP or LGBAK archive path'),el('input'));
      recoveryHistory.addEventListener('change',()=>{archive.value=recoveryHistory.value;recoveryPassword.value='';updateWizard();});
      const external=el('input');external.type='file';external.accept='.zip,.lgbak';field(sourcePanel,tr('Importer une archive depuis cet ordinateur (4 Gio max.)','Import an archive from this computer (4 GiB max.)'),external);
      external.addEventListener('change',async()=>{const file=external.files?.[0];if(!file||recovering)return;if(file.size>4*1024*1024*1024){toast(tr('Archive trop volumineuse : utilisez le chemin sur le serveur.','Archive too large: use the server path.'),true);external.value='';return;}
        recovering=true;render(last);recoveryStatus.textContent=tr('Transfert de l’archive…','Uploading archive…');try{const result=await api('backups/import?name='+encodeURIComponent(file.name),{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});archive.value=result.archive;recoveryHistory.value='';fileLabel.textContent=file.name;updateWizard();toast(tr('Archive prête.','Archive ready.'));}catch(e){onError(e);}finally{external.value='';recovering=false;try{render(await api('backups'));}catch(e){onError(e);render(last);}}});
      const fileLabel=el('p','subtle');sourcePanel.append(fileLabel);const recoveryPassword=el('input');recoveryPassword.type='password';recoveryPassword.autocomplete='off';field(sourcePanel,tr('Mot de passe de l’archive (si chiffrée)','Archive password (if encrypted)'),recoveryPassword);sourcePanel.append(sourceAdvanced);
      const advanced=el('details','backup-advanced');advanced.append(el('summary','',tr('Choisir un emplacement différent (facultatif)','Choose a different location (optional)')));advanced.append(el('p','subtle',tr('Par défaut, LibreGED crée un nouveau dossier à côté de son profil de lancement. Choisissez un autre disque si nécessaire.','By default, LibreGED creates a new folder next to its launch profile. Choose another drive if needed.')));const destination=field(advanced,tr('Nouveau dossier de récupération (inexistant)','New recovery folder (must not exist)'),el('input'));
      const mode=el('select');for(const [v,label] of [['restore',tr('Créer une nouvelle bibliothèque','Create a new library')],['activate',tr('Restaurer et remplacer la bibliothèque active','Restore and replace the active library')]]){const opt=el('option','',label);opt.value=v;mode.append(opt);}mode.value=initial.activation_available?'activate':'restore';const modeField=field(modePanel,tr('Mode de restauration','Recovery mode'),mode);
      if(!initial.activation_available)mode.disabled=true;
      fields.get(mode).hidden=true;const modes=el('div','backup-mode-options');modePanel.append(modes);const chooseMode=v=>{clearUnlock();mode.value=v;render(last);updateWizard();};const activeChoice=action(modes,tr('Retrouver ma bibliothèque','Restore my library'),()=>chooseMode('activate'));activeChoice.append(el('small','',tr('Revenir à la date choisie. Les données actuelles seront conservées par sécurité.','Return to the selected date. Current data is preserved for safety.')));const copyChoice=action(modes,tr('Créer une copie indépendante','Create a separate copy'),()=>chooseMode('restore'));copyChoice.append(el('small','',tr('Récupérer mes anciens documents sans changer la bibliothèque actuelle.','Recover old documents without changing the current library.')));const modeHelp=el('p','subtle');modePanel.append(modeHelp);
      const unlockBox=el('div','backup-inline-unlock');unlockBox.hidden=true;unlockBox.append(el('strong','',tr('Protégeons vos documents actuels','Protect your current documents')),el('p','subtle',tr('Saisissez votre mot de passe de sauvegarde pour créer une copie de sécurité.','Enter your backup password to create a safety copy.')));
      const unlockPassword=el('input');unlockPassword.type='password';unlockPassword.autocomplete='off';const unlockField=field(unlockBox,tr('Mot de passe de la protection actuelle','Current backup protection password'),unlockPassword);const reveal=action(unlockBox,tr('Afficher le mot de passe','Show password'),()=>{const show=unlockPassword.type==='password';unlockPassword.type=show?'text':'password';reveal.textContent=show?tr('Masquer le mot de passe','Hide password'):tr('Afficher le mot de passe','Show password');});const unlockError=el('p','backup-unlock-error');unlockError.setAttribute('role','alert');unlockBox.append(unlockError);modePanel.append(unlockBox,advanced);
      let unlocking=false,unlockEpoch=0;
      function needsUnlock(){return mode.value==='activate'&&last.config.encrypted&&!last.unlocked;}
      function clearUnlock(){unlockPassword.value='';unlockPassword.type='password';reveal.textContent=tr('Afficher le mot de passe','Show password');unlockError.textContent='';}
      unlockPassword.addEventListener('input',()=>{unlockError.textContent='';});
      async function unlockAndContinue(){if(unlocking||recovering)return;if(!unlockPassword.value){unlockError.textContent=tr('Saisissez votre mot de passe de sauvegarde.','Enter your backup password.');return;}unlocking=true;unlockEpoch++;unlockError.textContent='';render(last);try{const result=await api('backups',{method:'POST',json:{action:'configure',...last.config,password:unlockPassword.value,change_password:false}});render(result);if(!result.unlocked)throw new Error(tr('La protection reste verrouillée.','Protection is still locked.'));clearUnlock();if($('content-modal').open&&page==='restore'&&step===2)step=3;}catch(e){unlockError.textContent=e.message;unlockPassword.value='';}finally{unlocking=false;unlockEpoch++;render(last);}}
      
      const activationInfo=el('p','subtle');sourcePanel.append(activationInfo);
      const safetyBtn=action(sourcePanel,tr('Utiliser la dernière sauvegarde de sécurité','Use the last safety backup'),()=>{const info=last.activation_info;if(info){chooseSource('server');archive.value=info.safety;updateWizard();}});
      const recoveryStatus=el('p','subtle');recoveryStatus.setAttribute('role','status');const recoveryProgress=el('progress');recoveryProgress.setAttribute('aria-label',tr('Progression de la restauration','Restore progress'));recoveryProgress.hidden=true;restore.append(recoveryStatus,recoveryProgress);
      let recovering=false,historyKey=null,activationPending=false,polling=false,step=1,startedRecovery=false,finished=false;
      const selectedSummary=el('p','backup-summary');const confirmText=el('p','');confirmPanel.append(selectedSummary,confirmText);const completion=el('div','backup-completion');const completionTitle=el('h3','',tr('Restauration terminée','Restore complete'));completion.append(completionTitle);const completionDetail=el('p','subtle');completion.append(completionDetail);action(completion,tr('Terminer','Done'),()=>navigate('home'));restore.append(completion);completion.hidden=true;const wizardNav=el('div','backup-wizard-nav');restore.append(wizardNav);const back=action(wizardNav,tr('Retour','Back'),()=>{clearUnlock();if(step>1){step--;updateWizard();}else navigate('home');});const next=action(wizardNav,tr('Continuer','Continue'),()=>{if(step===1&&!archive.value.trim()){toast(tr('Choisissez une sauvegarde','Choose a backup'),true);return;}if(step===1&&/\.lgbak$/i.test(archive.value)&&!recoveryPassword.value){toast(tr('Saisissez le mot de passe de cette sauvegarde','Enter this backup password'),true);return;}if(step===2&&needsUnlock())return unlockAndContinue();if(step<3){step++;updateWizard();}});next.classList.add('backup-primary');
      function selectedLabel(){const row=last.history.find(r=>r.path===archive.value);return row?friendlyDate(row.date):sourceSelect.value==='file'?fileLabel.textContent:archive.value.split(/[\\/]/).pop();}
      function drawSteps(node,labels,index){node.replaceChildren();labels.forEach((label,i)=>{const li=el('li',i===index?'current':i<index?'done':'');li.append(el('span','step-number',String(i+1)),el('span','step-label',label));if(i===index)li.setAttribute('aria-current','step');node.append(li);});}
      function updateWizard(){
        drawSteps(wizardSteps,[tr('Sauvegarde','Backup'),tr('Résultat','Result'),tr('Confirmation','Confirmation')],step-1);wizardSteps.hidden=finished;
        stepTitle.textContent=tr('Étape ','Step ')+step+'/3 — '+[tr('Choisir une sauvegarde','Choose a backup'),tr('Choisir le résultat','Choose the result'),tr('Confirmer','Confirm')][step-1];
        sourcePanel.hidden=finished||step!==1;modePanel.hidden=finished||step!==2;confirmPanel.hidden=finished||step!==3;stepTitle.hidden=wizardNav.hidden=finished;completion.hidden=!finished;
        fields.get(recoveryHistory).hidden=sourceSelect.value!=='history';fields.get(archive).hidden=sourceSelect.value!=='server';fields.get(external).hidden=true;fileLabel.hidden=sourceSelect.value!=='file'||!fileLabel.textContent;fields.get(recoveryPassword).hidden=!/\.lgbak$/i.test(archive.value);
        for(const [button,value] of [[sourceButton,'history'],[fileButton,'file'],[serverButton,'server']])button.setAttribute('aria-pressed',String(sourceSelect.value===value));
        unlockBox.hidden=!needsUnlock();unlockPassword.disabled=reveal.disabled=unlocking||recovering||last.status.state==='running'||last.recovery?.state==='running';next.hidden=step===3;next.disabled=!!(unlocking||recovering||last.recovery?.state==='running'||last.status.state==='running');next.textContent=unlocking?tr('Déverrouillage…','Unlocking…'):tr('Continuer','Continue');restoreBtn.hidden=step!==3;verifyBtn.hidden=false;activeChoice.setAttribute('aria-pressed',String(mode.value==='activate'));copyChoice.setAttribute('aria-pressed',String(mode.value==='restore'));selectedSummary.textContent=tr('Sauvegarde : ','Backup: ')+selectedLabel();
        confirmText.textContent=mode.value==='activate'?tr('LibreGED va vérifier la sauvegarde, protéger vos données actuelles et ouvrir la bibliothèque restaurée. Fermez les documents ouverts et arrêtez les modifications directes sur le NAS. Les utilisateurs devront se reconnecter ; la planification sera désactivée.','LibreGED will verify the backup, protect your current data and open the restored library. Close open documents and stop direct NAS edits. Users must sign in again; scheduling will be disabled.'):tr('LibreGED va vérifier et restaurer la sauvegarde dans une nouvelle bibliothèque. Vos documents actuels resteront accessibles.','LibreGED will verify and restore the backup into a new library. Your current documents remain available.');
      }
      function chooseSource(value){sourceSelect.value=value;if(value==='server')sourceAdvanced.open=true;archive.value='';recoveryHistory.value='';recoveryPassword.value='';fileLabel.textContent='';if(value==='history'&&last.history.length){recoveryHistory.value=last.history[0].path;archive.value=recoveryHistory.value;}updateWizard();}
      sourceSelect.addEventListener('change',()=>chooseSource(sourceSelect.value));archive.addEventListener('input',()=>{recoveryPassword.value='';updateWizard();});
      async function recover(kind){
        if(recovering)return;
        if(!archive.value.trim()){toast(tr('Choisissez une archive','Choose an archive'),true);return;}
        if(kind!=='verify'&&(step!==3||finished))return;if(/\.lgbak$/i.test(archive.value)&&!recoveryPassword.value){step=1;updateWizard();toast(tr('Saisissez le mot de passe de cette sauvegarde','Enter this backup password'),true);return;}
        if(kind==='activate')activationPending=true;startedRecovery=kind!=='verify';
        recovering=true;render(last);try{render(await api('backups',{method:'POST',json:{action:kind,archive:archive.value,destination:destination.value,auto_destination:!destination.value.trim(),password:recoveryPassword.value}}));}catch(e){startedRecovery=false;if(kind==='activate')activationPending=false;onError(e);}finally{recoveryPassword.value='';recovering=false;render(last);}
      }
      const verifyBtn=action(sourceAdvanced,tr('Vérifier sans restaurer','Verify without restoring'),()=>recover('verify'));
      const restoreBtn=action(wizardNav,tr('Restaurer la sauvegarde','Restore backup'),()=>recover(mode.value));restoreBtn.classList.add('backup-primary');
      mode.addEventListener('change',()=>{render(last);updateWizard();});
      sourceAdvanced.append(el('p','subtle',tr('En cas de panne, utilisez le lanceur LibreGED Récupération.','If LibreGED cannot start, use the LibreGED Recovery launcher.')));
      const nav=el('div','backup-wizard-nav');body.append(nav);const homeBack=action(nav,tr('Retour à l’accueil','Back to home'),()=>navigate('home'));
      function navigate(target){clearManualUnlock();clearUnlock();if(target!=='restore')recoveryPassword.value='';page=target;home.hidden=target!=='home';manual.hidden=target!=='settings';automatic.hidden=target!=='schedule';protection.hidden=target!=='settings'&&target!=='unlock';history.hidden=target!=='history';restore.hidden=target!=='restore';nav.hidden=target==='home'||target==='restore';saveBtn.hidden=target!=='settings'&&target!=='schedule';protectBtn.hidden=target!=='unlock';if(target==='settings'||target==='schedule'){const c=last.config;directory.value=c.directory;encrypted.checked=c.encrypted;enabled.checked=c.enabled;frequency.value=c.frequency;hour.value=c.hour;retention.value=c.retention;password.value=confirm.value='';change.checked=false;toggleSchedule();}if(target==='restore'){step=1;finished=false;startedRecovery=false;chooseSource('history');destination.value='';advanced.open=false;sourceAdvanced.open=false;}if(target==='unlock'){encrypted.checked=last.config.encrypted;change.checked=false;password.value=confirm.value='';}toggleProtection();}
      function renderRecovery(result){const rec=result.recovery||{state:'idle'};const busy=rec.state==='running'||result.status.state==='running'||recovering||unlocking;
        if(rec.state==='running'&&['activate','maintenance'].includes(rec.message))activationPending=true;
        if(activationPending&&rec.state==='success'&&rec.message==='activated'){activationPending=false;if(window.location)window.location.reload();return;}
        if(activationPending&&rec.state==='error'){activationPending=false;toast(tr('Basculement non effectué : ','Switch not completed: ')+rec.message,true);}
        if(startedRecovery&&!recovering&&rec.state==='success'&&rec.message==='restored'){startedRecovery=false;finished=true;completionDetail.textContent=tr('Bibliothèque créée dans : ','Library created in: ')+rec.destination;}else if(startedRecovery&&!recovering&&rec.state==='error'){startedRecovery=false;if(/\.lgbak$/i.test(archive.value)){step=1;}}
        const canActivate=!!result.activation_available;
        mode.disabled=busy||!canActivate;activeChoice.hidden=!canActivate;activeChoice.disabled=busy||!canActivate;copyChoice.disabled=busy;if(!canActivate)mode.value='restore';
        const switching=mode.value==='activate';
        back.disabled=next.disabled=sourceSelect.disabled=sourceButton.disabled=fileButton.disabled=serverButton.disabled=busy;verifyBtn.disabled=busy;restoreBtn.disabled=busy||(switching&&result.config.encrypted&&!result.unlocked);archive.disabled=destination.disabled=recoveryPassword.disabled=recoveryHistory.disabled=external.disabled=busy;
        restoreBtn.textContent=switching?tr('Restaurer et ouvrir','Restore and open'):tr('Restaurer la sauvegarde','Restore backup');
        modeHelp.textContent=!canActivate?tr('Cette installation permet de restaurer dans une copie indépendante.','This installation supports recovery into a separate copy.'):'';modeHelp.hidden=!modeHelp.textContent;
        const info=result.activation_info;activationInfo.textContent=info?tr('Une sauvegarde de sécurité est disponible.','A safety backup is available.'):'';activationInfo.hidden=!info;safetyBtn.hidden=!info;safetyBtn.disabled=busy||!info;
        const key=JSON.stringify(result.history.map(r=>[r.path,r.name,r.date]));if(key!==historyKey){historyKey=key;const previous=recoveryHistory.value;const opt=el('option','',tr('Choisir une archive…','Choose an archive…'));opt.value='';recoveryHistory.replaceChildren(opt);for(const r of result.history){const o=el('option','',friendlyDate(r.date)+' · '+(r.encrypted?tr('Chiffrée','Encrypted'):tr('Classique','Standard'))+' · '+(r.automatic?tr('Automatique','Automatic'):tr('Manuelle','Manual')));o.value=r.path;recoveryHistory.append(o);}recoveryHistory.value=previous||'';if(!archive.value&&sourceSelect.value==='history'&&result.history.length){recoveryHistory.value=result.history[0].path;archive.value=recoveryHistory.value;}}
        recoveryProgress.hidden=!(rec.state==='running'||recovering);recoveryProgress.removeAttribute('value');
        updateWizard();recoveryStatus.hidden=finished||rec.state==='idle'&&!recovering;recoveryStatus.textContent=rec.state==='running'?(rec.message==='maintenance'?tr('Maintenance et sauvegarde de sécurité…','Maintenance and safety backup…'):tr('Opération en cours…','Operation in progress…')):rec.state==='error'?tr('Échec : ','Failed: ')+rec.message+(rec.destination?' · '+tr('Copie récupérée : ','Recovered copy: ')+rec.destination:''):rec.state==='success'?(rec.destination?tr('Bibliothèque restaurée dans : ','Library restored to: ')+rec.destination:tr('Intégrité vérifiée','Integrity verified')):rec.message==='imported'?tr('Archive importée. Vérifiez son intégrité.','Archive imported. Verify its integrity.'):tr('Prêt','Ready');
      }
      const save=async()=>{if(page==='schedule')return api('backups',{method:'POST',json:{action:'configure',...last.config,enabled:enabled.checked,frequency:frequency.value,hour:hour.value,retention:Number(retention.value),password:'',change_password:false}});if(encrypted.checked&&!confirm.disabled&&password.value!==confirm.value)throw new Error(tr('Les mots de passe diffèrent','Passwords differ'));if(!encrypted.checked&&last.config.encrypted&&!await askModal(tr('Désactiver le chiffrement ?','Disable encryption?'),tr('Les prochaines sauvegardes ne seront plus chiffrées.','Future backups will no longer be encrypted.'),{hideInput:true,danger:true,confirm:tr('Désactiver','Disable')}))throw new Error(tr('Modification annulée','Change cancelled'));return api('backups',{method:'POST',json:{action:'configure',directory:directory.value,enabled:last.config.enabled,frequency:last.config.frequency,hour:last.config.hour,retention:last.config.retention,encrypted:encrypted.checked,password:password.value,change_password:change.checked}});};
      const onError=e=>toast(e.message,true);
      async function submit(start){if(submitting)return;submitting=true;render(last);try{if(start){render(await api('backups',{method:'POST',json:{action:'start'}}));}else{if(page==='unlock'&&!password.value)throw new Error(tr('Saisissez le mot de passe de sauvegarde','Enter the backup password'));const result=page==='unlock'?await api('backups',{method:'POST',json:{action:'configure',...last.config,password:password.value,change_password:false}}):await save();password.value=confirm.value='';change.checked=false;render(result);toast(tr('Paramètres enregistrés','Settings saved'));if(page!=='unlock'||result.unlocked)navigate('home');}}catch(e){onError(e);}finally{submitting=false;render(last);}}
      const protectBtn=action(protection,tr('Enregistrer / Déverrouiller','Save / Unlock'),()=>submit(false));
      const saveBtn=action(nav,tr('Enregistrer les paramètres','Save settings'),()=>submit(false));saveBtn.classList.add('backup-primary');
      
      const startBtn=homeStart;
      function friendlyDate(raw){const d=new Date(raw);return Number.isNaN(d.getTime())?raw:d.toLocaleString(state.lang==='en'?'en-GB':'fr-FR',{dateStyle:'medium',timeStyle:'short'});}
      function render(result){last=result;const s=result.status;const running=s.state==='running';const recoveryRunning=result.recovery?.state==='running'||recovering;const locked=result.config.encrypted&&!result.unlocked;startBtn.disabled=running||submitting||recoveryRunning||!manualUnlock.hidden;startBtn.setAttribute('data-locked',String(locked));const startLabel=locked?tr('Déverrouiller et sauvegarder','Unlock and back up'):tr('Sauvegarder maintenant','Back up now');if(startBtn.textContent!==startLabel){startBtn.textContent=startLabel;if(typeof svg==='function')startBtn.prepend(svg(locked?'lock':'reindex'));}protectionNotice.hidden=!result.config.encrypted;protectionNotice.setAttribute('data-locked',String(locked));protectionNotice.textContent=locked?tr('Protection verrouillée : mot de passe nécessaire pour sauvegarder.','Protection locked: a password is required to back up.'):tr('Protection active : les nouvelles sauvegardes seront chiffrées.','Protection active: new backups will be encrypted.');manualPassword.disabled=manualReveal.disabled=manualGo.disabled=running||submitting||recoveryRunning;manualCancel.disabled=submitting;saveBtn.disabled=protectBtn.disabled=running||submitting||recoveryRunning;homeRestore.disabled=running||submitting||recoveryRunning;homeSchedule.disabled=homeSettings.disabled=homeHistory.disabled=homeUnlock.disabled=submitting||recoveryRunning;homeUnlock.hidden=!locked||!manualUnlock.hidden;homeUnlock.setAttribute('data-locked',String(locked));homeSchedule.setAttribute('data-locked',String(locked&&result.config.enabled));homeSchedule.textContent=locked&&result.config.enabled?tr('Sauvegarde automatique suspendue','Automatic backup paused'):tr('Sauvegarde automatique','Automatic backup');if(typeof svg==='function')homeSchedule.prepend(svg('history'));summary.textContent=result.history.length?tr('Dernière sauvegarde : ','Last backup: ')+friendlyDate(result.history[0].date):tr('Aucune sauvegarde pour le moment.','No backups yet.');summary.textContent+=' · '+(result.config.enabled?(locked?tr('Sauvegarde automatique suspendue — protection verrouillée','Automatic backup paused — protection locked'):tr('Sauvegarde automatique activée','Automatic backup enabled')):tr('Sauvegarde automatique désactivée','Automatic backup disabled'));updateWizard();renderRecovery(result);toggleProtection();lockStatus.textContent=!result.crypto_available?tr('Chiffrement indisponible : installez Python cryptography.','Encryption unavailable: install Python cryptography.'):result.config.encrypted?(result.unlocked?tr('Protection déverrouillée pour cette session serveur.','Protection unlocked for this server session.'):tr('Protection verrouillée : saisissez le mot de passe et enregistrez.','Protection locked: enter the password and save.')):tr('Archives ZIP non chiffrées.','Unencrypted ZIP archives.');const labels={waiting:tr('En attente','Waiting'),copy:tr('Copie des éléments','Copying items'),copy_check:tr('Contrôle de la copie','Checking copy'),encrypt:tr('Chiffrement','Encrypting'),verify:tr('Vérification','Verifying'),complete:tr('Sauvegarde vérifiée','Backup verified')};status.hidden=s.state==='idle';status.textContent=s.state==='locked'?tr('En attente du mot de passe de sauvegarde','Waiting for backup password'):s.state==='error'?tr('Échec : ','Failed: ')+s.message:(labels[s.message]||tr('Prêt','Ready'));const phases=['waiting','copy',...(result.config.encrypted?['encrypt']:[]),'verify'];const phaseLabels={waiting:tr('Préparation','Preparation'),copy:tr('Copie','Copy'),encrypt:tr('Protection','Protection'),verify:tr('Vérification','Verification')};backupSteps.hidden=!running;drawSteps(backupSteps,phases.map(p=>phaseLabels[p]),Math.max(0,phases.indexOf(s.message==='copy_check'?'copy':s.message)));progress.hidden=!running;progress.max=Math.max(1,s.total);if(running&&(s.message==='waiting'||s.message==='verify'||s.message==='encrypt'||s.message==='copy_check'))progress.removeAttribute('value');else progress.value=s.done;if(running&&s.message==='copy'&&s.total>0)status.textContent+=' · '+s.done.toLocaleString(state.lang)+' / '+s.total.toLocaleString(state.lang)+' · '+Math.floor(s.done/s.total*100)+' %';entries.replaceChildren();for(const r of result.history){const item=el('div','backup-history-item');item.append(el('strong','',friendlyDate(r.date)),el('small','',(r.size/1048576).toFixed(2)+' Mio · '+(r.automatic?tr('Automatique','Automatic'):tr('Manuelle','Manual'))),el('small','',r.encrypted?tr('Chiffrée','Encrypted'):tr('Non chiffrée','Unencrypted')),el('small','',r.restored?tr('Historique importé — ancien emplacement','Imported history — previous location'):''),el('small',r.verified?'backup-verified':'',r.verified?tr('Intégrité vérifiée à la création','Integrity verified when created'):tr('Intégrité non confirmée','Integrity not confirmed')));const pick=action(item,tr('Restaurer…','Restore…'),()=>{navigate('restore');sourceSelect.value='history';recoveryHistory.value=r.path;archive.value=r.path;updateWizard();});pick.disabled=running||recoveryRunning||submitting;entries.append(item);}if(!result.history.length)entries.append(el('p','subtle',tr('Aucune sauvegarde enregistrée.','No recorded backups.')));}
      $('content-modal').addEventListener('close',()=>{password.value=confirm.value=recoveryPassword.value='';clearManualUnlock();clearUnlock();},{once:true});
      render(initial);navigate('home');let timer=setInterval(async()=>{
        if((!body.contains(status)||!$('content-modal').open)&&!activationPending){clearInterval(timer);return;}
        if(polling||unlocking||submitting)return;polling=true;const epoch=unlockEpoch;
        try{const result=await api('backups');if(epoch===unlockEpoch&&!unlocking&&!submitting)render(result);}catch(e){
          if(activationPending&&state.csrf===''&&window.location){activationPending=false;window.location.reload();return;}
          const message=activationPending?tr('Maintenance : remise en service en cours…','Maintenance: switching library…'):e.message;
          status.textContent=recoveryStatus.textContent=message;
        }finally{polling=false;}
      },1500);
    });
  }catch(e){toast(e.message,true);}
}

async function showLogs(){try{const {lines}=await api('logs');contentModal('Journal des événements',body=>{body.append(el('p','subtle','Dernières 180 lignes du fichier data/libreged.log.'));body.append(el('pre','',lines.join('\n')||'Aucun événement enregistré.'));});}catch(e){toast(e.message,true);}}
function statsNumber(value){return Number(value||0).toLocaleString(state.lang==='en'?'en-GB':'fr-FR');}
function statsPercent(count,total){return total>0?(count/total*100).toLocaleString(state.lang==='en'?'en-GB':'fr-FR',{maximumFractionDigits:1})+' %':'0 %';}
function statsDate(nanoseconds){
  const value=Number(nanoseconds);
  if(!Number.isFinite(value)||value<=0)return 'Date inconnue';
  return new Date(value/1e6).toLocaleDateString(state.lang==='en'?'en-GB':'fr-FR',{day:'2-digit',month:'short',year:'numeric'});
}
async function showStats(){try{
  const {stats}=await api('stats');
  contentModal('Statistiques de la bibliothèque',body=>{
    const dashboard=el('div','stats-dashboard');
    dashboard.append(el('p','stats-intro','Vue d’ensemble des documents actuellement indexés.'));
    const cards=el('div','stats-summary');
    for(const [value,label,note] of [
      [statsNumber(stats.files),'Documents','Fichiers indexés'],
      [statsNumber(stats.folders),'Dossiers','Bibliothèque complète'],
      [prettySize(stats.bytes),'Volume','Taille des fichiers indexés']
    ]){
      const card=el('div','stats-metric');
      card.append(el('span','stats-metric-label',label),el('strong','stats-metric-value',value),el('small','stats-metric-note',note));
      cards.append(card);
    }
    dashboard.append(cards);

    const distribution=el('section','stats-section');
    const distHeader=el('div','stats-section-head');
    const distTitle=el('div','');distTitle.append(el('h3','','Types de fichiers'),el('p','','Répartition des documents par extension'));
    const formats=(stats.extensions||[]).filter(x=>Number(x.n)>0);
    const showAll=el('button','stats-link','Afficher tous les types');showAll.type='button';showAll.hidden=formats.length<=8;
    distHeader.append(distTitle,showAll);distribution.append(distHeader);
    const list=el('div','stats-type-list');distribution.append(list);
    const renderTypes=all=>{
      list.replaceChildren();
      if(!formats.length){list.append(el('p','stats-empty','Aucun document indexé.'));return;}
      const visible=all?formats:formats.slice(0,8);
      const remainder=all?0:formats.slice(8).reduce((sum,item)=>sum+Number(item.n||0),0);
      const max=Math.max(1,...formats.map(x=>Number(x.n||0)));
      const rows=remainder?[...visible,{ext:'Autres',n:remainder,group:true}]:visible;
      for(const item of rows){
        const count=Number(item.n||0),group=Boolean(item.group);
        const row=el('div','stats-type-row');
        const kind=el('span','stats-type-name',group?'Autres types':(item.ext||'Sans extension'));
        const track=el('div','stats-type-track');const fill=el('div','stats-type-fill');
        fill.style.width=(count/max*100)+'%';track.append(fill);
        track.setAttribute('role','meter');track.setAttribute('aria-label',kind.textContent);
        track.setAttribute('aria-valuemin','0');track.setAttribute('aria-valuemax',String(max));track.setAttribute('aria-valuenow',String(count));
        row.append(kind,track,el('span','stats-type-count',statsNumber(count)),el('span','stats-type-pct',statsPercent(count,stats.files)));
        list.append(row);
      }
    };
    let expanded=false;renderTypes(expanded);
    showAll.addEventListener('click',()=>{expanded=!expanded;renderTypes(expanded);showAll.textContent=expanded?'Réduire la liste':'Afficher tous les types';});
    dashboard.append(distribution);

    const recent=el('section','stats-section stats-recent');
    const recentHead=el('div','stats-section-head');const recentTitle=el('div','');
    recentTitle.append(el('h3','','Documents récemment modifiés'),el('p','','Ouvrir un document directement depuis cette liste'));
    recentHead.append(recentTitle);recent.append(recentHead);
    const recentList=el('div','stats-recent-list');
    for(const item of (stats.recent||[])){
      const path=String(item.path||'');const row=el('button','stats-recent-row');row.type='button';
      row.title=path;row.setAttribute('aria-label','Ouvrir '+(item.name||path));
      const fileIcon=el('span','stats-file-icon');fileIcon.append(svg('file'));
      const main=el('span','stats-file-main');main.append(el('strong','stats-file-name',item.name||path));
      main.append(el('small','stats-file-path',parentOf(path)||'Documents'));
      const info=el('span','stats-file-info');info.append(el('time','',statsDate(item.mtime_ns)));
      info.append(el('small','',prettySize(Number(item.size))));
      row.append(fileIcon,main,info);
      row.addEventListener('click',async()=>{
        $('content-modal').close();
        try{await selectItem({name:item.name,path,folder:false,size:Number(item.size||0),modified:Number(item.mtime_ns||0)/1e9,ext:item.ext||''});}
        catch(e){toast('Impossible d’ouvrir ce document : '+e.message,true);}
      });
      recentList.append(row);
    }
    if(!(stats.recent||[]).length)recentList.append(el('p','stats-empty','Aucun document récent.'));
    recent.append(recentList);dashboard.append(recent);
    body.append(dashboard);
  });
  $('content-modal').classList.add('stats-dialog');
}catch(e){toast(e.message,true);}}
let scanTargetFolder='';
async function showScanDialog(){
  if(!state.user.admin&&state.user.role!=='contributor')return toast('Dépôt non autorisé',true);
  scanTargetFolder=currentFolderPath();
  const en=state.lang==='en';
  const tr=(fr,english)=>en?english:fr;
  contentModal(tr('Numériser un document','Scan a document'),body=>{
    const target=el('div','scan-target-row');
    const targetInfo=el('div','scan-target-info');
    const targetCaption=el('span','prefs-field-label',tr('Dossier de destination','Destination folder'));
    const targetName=el('strong','scan-target-path',scanTargetFolder||'Documents');
    targetInfo.append(targetCaption,targetName);
    const choose=el('button','secondary scan-choose-folder',tr('Choisir un dossier…','Choose folder…'));choose.type='button';
    choose.append(svg('folder'));target.append(targetInfo,choose);body.append(target);
    const folderPicker=el('section','scan-folder-picker');folderPicker.hidden=true;body.append(folderPicker);
    let browsePath=scanTargetFolder;
    let browseSequence=0;
    const renderPicker=async()=>{
      const sequence=++browseSequence;
      folderPicker.replaceChildren();
      const pickerHead=el('div','scan-picker-head');
      const pathLabel=el('strong','scan-picker-current',tr('Documents','Documents')+(browsePath?' / '+browsePath:''));
      const up=el('button','secondary scan-folder-up',tr('Remonter','Up'));up.type='button';up.disabled=!browsePath;
      up.addEventListener('click',()=>{browsePath=parentOf(browsePath);void renderPicker();});
      pickerHead.append(pathLabel,up);folderPicker.append(pickerHead);
      const list=el('div','scan-folder-list');list.append(el('p','subtle',tr('Lecture des dossiers…','Loading folders…')));folderPicker.append(list);
      try{
        const result=await api('list?path='+encodeURIComponent(browsePath));
        if(sequence!==browseSequence||!list.isConnected||!folderPicker.isConnected)return;
        list.replaceChildren();
        const folders=(result.items||[]).filter(item=>item.folder);
        if(!folders.length)list.append(el('p','scan-no-folders',tr('Aucun sous-dossier.','No subfolders.')));
        for(const item of folders){
          const link=el('button','scan-folder-entry');link.type='button';link.append(svg('folder'),el('span','',item.name),svg('chevr'));
          link.addEventListener('click',()=>{browsePath=item.path;void renderPicker();});list.append(link);
        }
      }catch(error){if(sequence===browseSequence)list.replaceChildren(el('p','scan-picker-error',error.message));}
      const select=el('button','primary scan-folder-select',tr('Utiliser ce dossier','Use this folder'));select.type='button';
      select.addEventListener('click',()=>{scanTargetFolder=browsePath;targetName.textContent=browsePath||'Documents';folderPicker.hidden=true;});
      folderPicker.append(select);
    };
    choose.addEventListener('click',()=>{
      folderPicker.hidden=!folderPicker.hidden;
      if(!folderPicker.hidden){browsePath=scanTargetFolder;void renderPicker();}
    });
    const intro=el('p','subtle',tr('Choisissez un dossier, puis numérisez depuis un scanner réseau ou importez une photo/PDF.','Choose a folder, then scan from a network scanner or import a photo/PDF.'));body.append(intro);
    const importButton=el('button','secondary scan-import',tr('Photo ou PDF depuis mon appareil','Photo / PDF from my device'));
    importButton.type='button';importButton.append(svg('upload'));
    importButton.addEventListener('click',()=>{$('content-modal').close();$('scan-input').click();});body.append(importButton);
    const section=el('section','scan-server-section');
    section.append(el('h3','',tr('Scanner accessible à LibreGED (SANE)','Scanner available to LibreGED (SANE)')));
    const status=el('p','subtle',tr('Recherche des scanners…','Searching for scanners…'));section.append(status);body.append(section);
    api('scanners?folder='+encodeURIComponent(scanTargetFolder)).then(({devices,pdf})=>{
      if(!section.isConnected)return;
      if(!devices.length){status.textContent=tr('Aucun scanner détecté depuis cette machine. L’import de fichiers reste disponible.','No scanner detected from this host. File import remains available.');return;}
      status.textContent=tr('Vitre : une page. Chargeur ADF : jusqu’à 20 pages assemblées dans un PDF.','Flatbed: one page. ADF: up to 20 pages combined in one PDF.');
      const form=el('form','scan-form');
      const control=(caption,field)=>{const lab=el('label','prefs-control');lab.append(el('span','prefs-field-label',caption),field);return lab;};
      const chooseFrom=(pairs)=>{const select=el('select');for(const [value,label] of pairs){const opt=el('option','',label);opt.value=String(value);select.append(opt);}return select;};
      const selector=chooseFrom(devices.map(d=>[d.id,d.label]));
      const filename=el('input');filename.type='text';filename.required=true;filename.maxLength=150;filename.value='Numerisation-'+new Date().toISOString().slice(0,10);
      const source=chooseFrom([['auto',tr('Automatique','Automatic')],['flatbed',tr('Vitre du scanner','Flatbed')],['adf',tr('Chargeur de documents (ADF)','Document feeder (ADF)')]]);
      const pages=el('input');pages.type='number';pages.min='1';pages.max='20';pages.step='1';pages.value='1';pages.required=true;
      const resolution=chooseFrom([[150,'150 dpi'],[200,'200 dpi'],[300,'300 dpi'],[600,'600 dpi']]);resolution.value='300';
      const color=chooseFrom([['auto',tr('Automatique','Automatic')],['color',tr('Couleur','Color')],['gray',tr('Niveaux de gris','Grayscale')],['lineart',tr('Noir et blanc','Black and white')]]);
      const format=chooseFrom([['pdf','PDF'],['png','PNG']]);if(!pdf){format.value='png';format.querySelector('option[value="pdf"]').disabled=true;}
      selector.value=devices.some(d=>d.id===uiPrefs.scanDevice)?uiPrefs.scanDevice:devices[0].id;
      source.value=uiPrefs.scanSource;pages.value=String(uiPrefs.scanPages);
      resolution.value=uiPrefs.scanResolution;color.value=uiPrefs.scanColor;
      format.value=pdf?uiPrefs.scanFormat:'png';
      const optionsHelp=el('p','scan-options-help subtle','');
      const updateOptions=()=>{
        const count=Number(pages.value)||1;
        const needsAdf=count>1;
        if(needsAdf&&source.value!=='adf')source.value='adf';
        if(needsAdf)format.value='pdf';
        format.querySelector('option[value="png"]').disabled=needsAdf;
        if(!pdf&&needsAdf){pages.value='1';format.value='png';}
        optionsHelp.textContent=source.value==='adf'
          ?tr('Insérez les feuilles dans le chargeur. Le scanner doit accepter le mode ADF ; en cas d’erreur, vérifiez ses options SANE.','Insert sheets into the feeder. The scanner must support ADF; check its SANE options if it fails.')
          :tr('Pour plusieurs pages, choisissez un nombre supérieur à 1 : le chargeur ADF sera sélectionné automatiquement.','For multiple pages, increase the page count: ADF will be selected automatically.');
      };
      pages.addEventListener('change',updateOptions);source.addEventListener('change',()=>{if(source.value!=='adf'&&Number(pages.value)>1)pages.value='1';updateOptions();});
      format.addEventListener('change',updateOptions);
      form.append(control(tr('Scanner','Scanner'),selector),control(tr('Nom du document','Document name'),filename),
                  control(tr('Source','Source'),source),control(tr('Nombre de pages','Page count'),pages),
                  control(tr('Résolution','Resolution'),resolution),control(tr('Couleurs','Color mode'),color),
                  control(tr('Format','Output format'),format));
      optionsHelp.classList.add('scan-wide');form.append(optionsHelp);
      const submit=el('button','primary scan-submit',tr('Numériser et enregistrer','Scan and save'));submit.type='submit';form.append(submit);
      updateOptions();
      form.addEventListener('submit',async event=>{
        event.preventDefault();
        const count=Number(pages.value);
        if(!Number.isInteger(count)||count<1||count>20){toast(tr('Choisissez entre 1 et 20 pages.','Choose 1 to 20 pages.'),true);return;}
        if(count>1&&(source.value!=='adf'||format.value!=='pdf')){toast(tr('Plusieurs pages nécessitent l’ADF et le format PDF.','Multiple pages require ADF and PDF.'),true);return;}
        submit.disabled=true;
        const folder=scanTargetFolder;
        const task=beginProgress('scan',tr('Numérisation','Scanning'),filename.value+' · '+count+' page(s)',null);
        try{
          const info=await api('scan',{method:'POST',json:{folder,device:selector.value,name:filename.value,resolution:Number(resolution.value),pages:count,source:source.value,mode:color.value,output:format.value}});
          task.finish(true,tr('Document enregistré','Document saved'));$('content-modal').close();state.opened.add(folder);
          await openFolderInTree(folder,info.item.path,{preserveOpened:true});
          await refreshTags();toast(info.item.name+' '+tr('enregistré','saved'));
        }catch(error){task.finish(false,error.message);toast(error.message,true);submit.disabled=false;}
      });section.append(form);
    }).catch(error=>{status.textContent=error.message;});
  });
  $('content-modal').classList.add('scan-dialog');
}
// Stable theme keys in localStorage; only the visible labels change with language.
const themeLabels={
  fr:{light:'Clair',dark:'Sombre',brown:'Brun',twilight:'Crépuscule',ocean:'Océan',forest:'Forêt',sunset:'Coucher de soleil',rose:'Rose',arctic:'Arctique',slate:'Ardoise',midnight:'Minuit',sepia:'Sépia'},
  en:{light:'Light',dark:'Dark',brown:'Brown',twilight:'Twilight',ocean:'Ocean',forest:'Forest',sunset:'Sunset',rose:'Rose',arctic:'Arctic',slate:'Slate',midnight:'Midnight',sepia:'Sepia'}
};
// Une fenêtre unique pour le mode autonome et le mode serveur.
// Ne pas présenter les restrictions d'accès comme des préférences locales : elles restent côté serveur.
let activePreferencesTab='general';
function showOptions(){
  const modal=$('content-modal');
  const tr=(fr,en)=>state.lang==='en'?en:fr;
  const availableTabs=()=>[
    ['general',tr('Général','General')],
    ['library',tr('Bibliothèque','Library')],
    ['access',tr('Comptes et accès','Accounts and access')],
    ['scanning',tr('Numérisation','Scanning')],
    ['maintenance',tr('Maintenance','Maintenance')],
    ['about',tr('À propos','About')]
  ];
  const build=body=>{
    $('content-title').textContent=tr('Préférences · LibreGED NG','Preferences · LibreGED NG');
    body.replaceChildren();
    const layout=el('div','ng-settings');
    const tabs=el('nav','ng-settings-nav');tabs.setAttribute('role','tablist');tabs.setAttribute('aria-label',tr('Rubriques des préférences','Preferences sections'));
    const panel=el('section','ng-settings-panel');panel.id='ng-settings-panel';panel.setAttribute('role','tabpanel');
    panel.tabIndex=0;
    for(const [id,title] of availableTabs()){
      const button=el('button','ng-settings-tab'+(activePreferencesTab===id?' active':''),title);
      button.type='button';button.dataset.tab=id;button.id='ng-settings-tab-'+id;
      button.setAttribute('role','tab');button.setAttribute('aria-controls',panel.id);
      button.setAttribute('aria-selected',String(activePreferencesTab===id));button.tabIndex=activePreferencesTab===id?0:-1;
      button.addEventListener('click',()=>{activePreferencesTab=id;build(body);});
      button.addEventListener('keydown',event=>{
        if(!['ArrowDown','ArrowUp','ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
        event.preventDefault();const ids=availableTabs().map(x=>x[0]);let index=ids.indexOf(id);
        if(event.key==='Home')index=0;
        else if(event.key==='End')index=ids.length-1;
        else index=(index+(event.key==='ArrowDown'||event.key==='ArrowRight'?1:-1)+ids.length)%ids.length;
        activePreferencesTab=ids[index];build(body);body.querySelector('#ng-settings-tab-'+activePreferencesTab)?.focus();
      });
      tabs.append(button);
    }
    panel.setAttribute('aria-labelledby','ng-settings-tab-'+activePreferencesTab);
    layout.append(tabs,panel);body.append(layout);
    const heading=(name,description)=>{
      const head=el('div','ng-settings-heading');head.append(el('h3','',name));
      if(description)head.append(el('p','',description));panel.append(head);
    };
    const group=(title)=>{
      const section=el('div','ng-settings-group');if(title)section.append(el('h4','',title));panel.append(section);return section;
    };
    const line=(container,label,control,help)=>{
      const row=el('div','ng-settings-row');
      const text=el('div','ng-settings-row-text');text.append(el('strong','',label));
      if(help)text.append(el('small','',help));row.append(text);
      const slot=el('div','ng-settings-row-control');slot.append(control);row.append(slot);container.append(row);
      return row;
    };
    const select=(pairs,value,onChange)=>{
      const elSelect=el('select','ng-settings-select');
      for(const [key,label] of pairs){const option=el('option','',label);option.value=String(key);elSelect.append(option);}
      if(pairs.some(pair=>String(pair[0])===String(value)))elSelect.value=String(value);
      elSelect.addEventListener('change',()=>onChange(elSelect.value));return elSelect;
    };
    const switcher=(value,onChange,label)=>{
      const input=el('input','ng-settings-switch');input.type='checkbox';input.checked=Boolean(value);
      input.setAttribute('aria-label',label);
      input.addEventListener('change',()=>onChange(input.checked));return input;
    };
    const button=(label,onClick,kind='secondary')=>{const elButton=el('button',kind+' ng-settings-action',label);elButton.type='button';elButton.addEventListener('click',onClick);return elButton;};
    const note=(message)=>panel.append(el('p','ng-settings-note',message));
    const value=(text)=>el('span','ng-settings-value',text);
    const techRow=(container,label,ok,desc)=>{
      const status=el('span','ng-settings-indicator'+(ok?' available':''),ok?tr('Disponible','Available'):tr('Indisponible','Unavailable'));
      line(container,label,status,desc);
    };
    if(activePreferencesTab==='general'){
      heading(tr('Général','General'),tr('Les réglages d’affichage sont propres à ce navigateur.','Display settings apply to this browser only.'));
      const appearance=group(tr('Apparence','Appearance'));
      const themes=allowedThemes.map(key=>[key,themeLabels[state.lang]?.[key]||key]);
      for(const [id,item] of Object.entries(customThemes))themes.push(['custom:'+id,item.name]);
      line(appearance,tr('Thème','Theme'),select(themes,state.theme,v=>{applyTheme(v);build(body);}),tr('Modifie immédiatement les couleurs de l’interface.','Updates the colors immediately.'));
      line(appearance,tr('Langue','Language'),select([['fr','Français'],['en','English']],state.lang,v=>{applyLanguage(v);build(body);}),tr('Français ou anglais.','French or English.'));
      const custom=group(tr('Thème personnel','Personal theme'));
      const actions=el('div','ng-settings-buttons');
      actions.append(button(tr('Créer à partir du thème actuel','Create from current theme'),()=>{
        const id='theme_'+Date.now().toString(36)+'_'+Math.random().toString(36).slice(2,7);
        const mode=document.documentElement.dataset.theme==='dark'?'dark':'light';
        const computed=getComputedStyle(document.documentElement);
        const read=(key,fallback)=>{const c=computed.getPropertyValue('--'+key).trim();return validHex(c)?c:fallback;};
        customThemes[id]={name:tr('Mon thème','My theme'),mode,background:read('bg','#edf0f4'),surface:read('surface','#ffffff'),ink:read('ink','#202531'),accent:read('accent','#2674cf')};
        saveCustomThemes();applyTheme('custom:'+id);build(body);
      }));
      const personal=state.theme.startsWith('custom:')?customThemes[state.theme.slice(7)]:null;
      if(personal){
        actions.append(button(tr('Supprimer ce thème','Delete this theme'),async()=>{
          if(!await askModal(tr('Supprimer ce thème personnel ?','Delete this personal theme?'),tr('Le thème clair sera réactivé.','The light theme will be restored.'),{hideInput:true,danger:true,confirm:tr('Supprimer','Delete')}))return;
          delete customThemes[state.theme.slice(7)];saveCustomThemes();applyTheme('light');build(body);
        }));
      }
      custom.append(actions);
      if(personal){
        const name=el('input','ng-settings-input');name.type='text';name.maxLength=42;name.value=personal.name;
        name.addEventListener('change',()=>{personal.name=name.value.trim().slice(0,42)||tr('Mon thème','My theme');saveCustomThemes();build(body);});
        line(custom,tr('Nom du thème','Theme name'),name);
        line(custom,tr('Style de base','Base style'),select([['light',tr('Clair','Light')],['dark',tr('Sombre','Dark')]],personal.mode,v=>{personal.mode=v;saveCustomThemes();applyTheme(state.theme);build(body);}));
        for(const [key,label] of [['background',tr('Arrière-plan','Background')],['surface',tr('Panneaux','Panels')],['ink',tr('Texte','Text')],['accent',tr('Accentuation','Accent')]]){
          const input=el('input','ng-settings-color');input.type='color';input.value=personal[key];
          input.addEventListener('input',()=>{personal[key]=input.value;saveCustomThemes();applyTheme(state.theme);});
          line(custom,label,input);
        }
      }
      const comfort=group(tr('Confort de lecture','Reading comfort'));
      line(comfort,tr('Affichage des tags','Tag display'),select([['sphere',tr('Sphère','Sphere')],['list',tr('Liste','List')]],uiPrefs.tagLayout,v=>setUIPreference('tagLayout',v)));
      line(comfort,tr('Animer la sphère de tags','Animate tag sphere'),switcher(uiPrefs.animations,v=>setUIPreference('animations',v),tr('Animer la sphère de tags','Animate tag sphere')),tr('Les préférences système de réduction du mouvement restent prioritaires.','System reduced-motion preferences still take precedence.'));
      line(comfort,tr('Faire défiler les noms de fichiers longs','Scroll long filenames'),switcher(uiPrefs.filenameScroll,v=>setUIPreference('filenameScroll',v),tr('Faire défiler les noms de fichiers longs','Scroll long filenames')));
      note(tr('Les modifications sont enregistrées automatiquement. Aucune action « Appliquer » n’est nécessaire.','Changes are saved automatically. No Apply button is needed.'));
    }else if(activePreferencesTab==='library'){
      heading(tr('Bibliothèque','Library'),tr('Emplacement des documents et outils de recherche.','Document location and search tools.'));
      const folder=group(tr('Dossier documentaire','Document folder'));
      const path=el('div','ng-settings-path');path.append(value(state.root||'—'));
      path.append(button(tr('Copier','Copy'),async()=>{try{await navigator.clipboard.writeText(state.root);toast(tr('Chemin copié','Path copied'));}catch(_e){toast(tr('Copie indisponible','Cannot copy'),true);}}));
      line(folder,tr('Chemin utilisé','Current path'),path);
      note(tr('Ce dossier est défini au démarrage de LibreGED. Pour le changer, modifiez la configuration du lancement, pas le navigateur.','This path is set when LibreGED starts. Change its launch configuration, not the browser.'));
      const services=group(tr('Outils disponibles','Available tools'));
      techRow(services,tr('Aperçus Office','Office previews'),Boolean(state.features.libreoffice),tr('Conversion avec LibreOffice si installé sur la machine hôte.','Requires LibreOffice on the host.'));
      techRow(services,tr('Recherche dans les PDF','Search inside PDF'),Boolean(state.features.pdftotext),tr('Extraction du texte des PDF non scannés.','Extracts text from non-scanned PDFs.'));
      if(state.user.admin){const actions=group(tr('Indexation','Indexing'));line(actions,tr('Reconstruire l’index','Rebuild index'),button(tr('Réindexer la bibliothèque','Reindex library'),()=>{void refreshIndex();}),tr('Les documents ne sont pas modifiés.','Documents are not modified.'));}
    }else if(activePreferencesTab==='access'){
      heading(tr('Comptes et accès','Accounts and access'),tr('Les autorisations sont contrôlées par le serveur LibreGED.','Access rules are enforced by the LibreGED server.'));
      const who=group(tr('Session actuelle','Current session'));
      line(who,tr('Utilisateur','User'),value(state.user.username||'admin'));
      line(who,tr('Profil','Role'),value(state.user.admin?tr('Administrateur','Administrator'):state.user.role==='contributor'?tr('Contributeur','Contributor'):tr('Lecteur','Reader')));
      if(state.network)line(who,tr('Connexion','Sign-in'),button(tr('Se déconnecter','Sign out'),()=>{$('content-modal').close();void logout();}));
      else note(tr('Mode autonome : accès local, sans écran de connexion.','Standalone mode: local access, without a sign-in screen.'));
      if(state.user.admin){
        const management=group(tr('Gestion des droits','Access management'));
        line(management,tr('Utilisateurs','Users'),button(tr('Gérer les comptes','Manage accounts'),()=>{$('content-modal').close();void showAccounts();}),tr('Créer des lecteurs ou des contributeurs.','Create readers or contributors.'));
        note(tr('Pour restreindre un répertoire, faites un clic droit sur ce dossier puis « Gérer les accès… ». Le compte admin garde toujours l’accès.','Right-click a folder and select Manage access to restrict it. The admin account always retains access.'));
      }else note(tr('Seul un administrateur peut gérer les comptes et les restrictions de dossiers.','Only administrators can manage users and folder permissions.'));
    }else if(activePreferencesTab==='scanning'){
      heading(tr('Numérisation','Scanning'),tr('Valeurs proposées à l’ouverture de « Numériser ».','Defaults used when opening Scan.'));
      const choices=group(tr('Réglages par défaut','Default settings'));
      const change=(key,value)=>setUIPreference(key,value);
      const scannerLabel=tr('Scanner préféré','Preferred scanner');
      const spinner=el('select','ng-settings-select');spinner.append(el('option','',tr('Premier scanner disponible','First available scanner')));spinner.firstChild.value='';
      spinner.value='';
      line(choices,scannerLabel,spinner,tr('La liste dépend des scanners visibles depuis la machine qui exécute LibreGED.','Available devices depend on the LibreGED host.'));
      if(state.user.admin||state.user.role==='contributor'){
        api('scanners?folder='+encodeURIComponent(currentFolderPath())).then(({devices})=>{
          if(!spinner.isConnected)return;
          for(const d of devices){const opt=el('option','',d.label);opt.value=d.id;spinner.append(opt);}
          spinner.value=devices.some(d=>d.id===uiPrefs.scanDevice)?uiPrefs.scanDevice:'';
        }).catch(()=>{spinner.disabled=true;});
      }else{spinner.disabled=true;}
      spinner.addEventListener('change',()=>change('scanDevice',spinner.value));
      line(choices,tr('Source','Source'),select([['auto',tr('Automatique','Auto')],['flatbed',tr('Vitre','Flatbed')],['adf',tr('Chargeur ADF','ADF')]],uiPrefs.scanSource,v=>{change('scanSource',v);if(v==='flatbed')change('scanPages',1);build(body); }));
      line(choices,tr('Résolution','Resolution'),select([['150','150 dpi'],['200','200 dpi'],['300','300 dpi'],['600','600 dpi']],uiPrefs.scanResolution,v=>change('scanResolution',v)));
      line(choices,tr('Couleur','Color mode'),select([['auto',tr('Automatique','Auto')],['color',tr('Couleur','Color')],['gray',tr('Gris','Gray')],['lineart',tr('Noir et blanc','Black and white')]],uiPrefs.scanColor,v=>change('scanColor',v)));
      line(choices,tr('Format','Format'),select([['pdf','PDF'],['png','PNG']],uiPrefs.scanFormat,v=>{change('scanFormat',v);if(v==='png'){change('scanPages',1);build(body);}}));
      const count=el('input','ng-settings-input ng-settings-count');count.type='number';count.min='1';count.max='20';count.step='1';count.value=String(uiPrefs.scanPages);count.disabled=uiPrefs.scanFormat==='png'||uiPrefs.scanSource==='flatbed';
      count.addEventListener('change',()=>{const v=Math.min(20,Math.max(1,Number(count.value)||1));change('scanPages',v);count.value=String(v);});
      line(choices,tr('Nombre de pages','Page count'),count,tr('Plusieurs pages : chargeur ADF et PDF requis.','Multiple pages require ADF and PDF.'));
      note(tr('La source et les formats réellement disponibles dépendent du pilote SANE. Les PDF numérisés ne sont pas encore soumis à un OCR.','Supported modes depend on SANE. Scanned PDFs do not currently include OCR.'));
    }else if(activePreferencesTab==='maintenance'){
      heading(tr('Maintenance','Maintenance'),tr('Outils de contrôle et de sauvegarde des métadonnées.','Diagnostic and metadata backup tools.'));
      if(!state.user.admin){note(tr('Ces actions sont réservées à l’administrateur.','These actions are for administrators only.'));}
      else{
        const metadata=group(tr('Métadonnées','Metadata'));
        const exportLink=el('a','secondary ng-settings-action',tr('Exporter les métadonnées','Export metadata'));
        exportLink.href='/api/metadata-export';exportLink.download='libreged-metadonnees.json';
        line(metadata,tr('Sauvegarde','Backup'),exportLink,tr('Exporte les métadonnées et les tags, pas les documents eux-mêmes.','Exports metadata and tags, not document files.'));
        line(metadata,tr('Restauration','Restore'),button(tr('Restaurer depuis un fichier…','Restore from file…'),()=>$('restore-input').click()),tr('Vérifiez votre sauvegarde avant toute restauration.','Verify the backup file before restoring.'));
        const diag=group(tr('Diagnostic','Diagnostics'));
        line(diag,tr('Journaux','Logs'),button(tr('Voir les journaux','Open logs'),()=>{$('content-modal').close();void showLogs();}));
        line(diag,tr('Index','Index'),button(tr('Relancer l’indexation','Rebuild index'),()=>{void refreshIndex();}));
        note(tr('Pour une sauvegarde complète, copiez également les documents et la base SQLite après arrêt du service.','For a full backup, include documents and the SQLite database while the service is stopped.'));
      }
    }else if(activePreferencesTab==='about'){
      heading(tr('LibreGED NG','LibreGED NG'),tr('Gestion documentaire autonome et réseau.','Standalone and network document management.'));
      const details=group(tr('Application','Application'));
      line(details,tr('Version','Version'),value(state.version||'—'));
      line(details,tr('Licence','License'),value('MIT'));
      line(details,tr('Mode','Mode'),value(state.network?tr('Serveur / réseau','Server / network'):tr('Autonome','Standalone')));
      line(details,tr('Moteur','Engine'),value('Python · SQLite · HTML / CSS / JavaScript'));
      line(details,tr('Bibliothèque','Library'),value(state.root||'—'));
      const actions=group(tr('Informations complémentaires','More information'));
      actions.append(el('div','ng-settings-buttons'));
      actions.lastChild.append(button(tr('Ouvrir la fiche complète','Full details'),()=>{$('content-modal').close();showInfo();}));
      note(tr('Les documents restent sur le volume configuré. Le logiciel n’envoie pas leur contenu vers un service tiers.','Documents remain on the configured volume. The app does not upload their content to a third-party service.'));
    }
    // La navigation reste au même onglet après les changements de thème ou de langue.
  };
  contentModal('',build);modal.classList.add('preferences-dialog');
}
const aboutLabels={
  fr:{title:'À propos de LibreGED NG',subtitle:'Gestion documentaire locale et réseau',version:'Version',platform:'Architecture',mode:'Mode d’accès',local:'Local',network:'Réseau',library:'Bibliothèque',path:'Dossier documentaire',copyPath:'Copier le chemin',copiedPath:'Chemin de la bibliothèque copié',services:'Services disponibles',office:'Aperçus bureautiques',officeYes:'LibreOffice disponible · conversion PDF à la demande',officeNo:'LibreOffice absent · aperçu texte limité selon le format',pdf:'Indexation PDF',pdfYes:'pdftotext disponible · texte des PDF indexable',pdfNo:'pdftotext absent · recherche PDF limitée',available:'Disponible',unavailable:'Indisponible',functions:'Fonctionnalités',features:['Arborescence et vue par icônes','Recherche multi-critères et dossiers contenant','Aperçus images, PDF et Office','Métadonnées et tags hérités','Dossiers personnalisables','Thèmes personnels et numérisation SANE','Corbeille avec restauration'],security:'Sécurité et limites',securityNote:'Les fichiers restent dans le dossier choisi ou sur un partage monté. En mode réseau, protéger la connexion avec HTTPS et un mot de passe. Les PDF numérisés nécessitent un OCR, non inclus.',validation:'Testez les opérations critiques sur une copie de vos documents. Les distributions macOS restent expérimentales.',log:'Journal des événements',copyTechnical:'Copier le diagnostic',copiedTechnical:'Informations techniques copiées',copyFailed:'Copie indisponible dans ce navigateur.',details:'Informations techniques',engine:'Python standard · SQLite · HTML / CSS / JavaScript',logLocation:'Fichier journal : data/libreged.log',diagnosticTitle:'Diagnostic LibreGED NG'},
  en:{title:'About LibreGED NG',subtitle:'Local and network document management',version:'Version',platform:'Architecture',mode:'Access mode',local:'Local',network:'Network',library:'Library',path:'Document folder',copyPath:'Copy path',copiedPath:'Library path copied',services:'Available services',office:'Office previews',officeYes:'LibreOffice available · on-demand PDF conversion',officeNo:'LibreOffice unavailable · limited text fallback',pdf:'PDF indexing',pdfYes:'pdftotext available · PDF text is searchable',pdfNo:'pdftotext unavailable · limited PDF search',available:'Available',unavailable:'Unavailable',functions:'Features',features:['Folder tree and icon view','Multi-criteria search and containing folders','Image, PDF and Office previews','Metadata and inherited tags','Custom folder colors','Personal themes and SANE scanning','Recoverable recycle bin'],security:'Security and limitations',securityNote:'Files stay in the selected local folder or mounted share. In network mode, protect access with HTTPS and a password. Scanned PDFs require OCR, which is not included.',validation:'Test critical operations on copies of your files. macOS distributions remain experimental.',log:'Event log',copyTechnical:'Copy diagnostics',copiedTechnical:'Diagnostic information copied',copyFailed:'Clipboard unavailable in this browser.',details:'Technical information',engine:'Standard Python · SQLite · HTML / CSS / JavaScript',logLocation:'Log file: data/libreged.log',diagnosticTitle:'LibreGED NG diagnostics'}
};
function showInfo(){
  const l=aboutLabels[state.lang]||aboutLabels.fr;
  contentModal(l.title,body=>{
    const wrap=el('div','about-layout');
    const hero=el('div','about-hero');
    const logo=el('img','about-logo');logo.alt='LibreGED';logo.src=$('logo').src;
    const identity=el('div','about-identity');
    identity.append(el('h3','','LibreGED NG'),el('p','',l.subtitle));
    const version=el('span','about-version',`v${state.version||'—'}`);
    hero.append(logo,identity,version);wrap.append(hero);

    const facts=el('div','about-facts');
    const fact=(label,value)=>{const item=el('div','about-fact');item.append(el('span','about-fact-label',label),el('strong','',value));facts.append(item);};
    fact(l.version,state.version||'—');fact(state.lang==='fr'?'Licence':'License','MIT');fact(l.mode,state.network?l.network:l.local);fact(l.platform,l.engine);
    wrap.append(facts);
    const legal=el('section','about-section');
    legal.append(el('h4','about-heading',state.lang==='fr'?'Licence et crédits':'License and credits'),
      el('p','','Copyright (c) 2026 LibreGED NG contributors'));
    const licenseButton=el('button','secondary about-action',state.lang==='fr'?'Consulter la licence MIT':'Read the MIT license');
    const noticesButton=el('button','secondary about-action',state.lang==='fr'?'Licences des composants tiers':'Third-party licenses');
    for(const button of [licenseButton,noticesButton])button.type='button';
    licenseButton.addEventListener('click',()=>void showLegal(false));
    noticesButton.addEventListener('click',()=>void showLegal(true));
    const legalActions=el('div','about-actions');legalActions.append(licenseButton,noticesButton);legal.append(legalActions);wrap.append(legal);

    const heading=(title)=>el('h4','about-heading',title);
    const library=el('section','about-section');library.append(heading(l.library));
    const pathLine=el('div','about-path-line');
    const path=el('div','about-path',state.root||'—');path.title=state.root||'';
    const pathCopy=el('button','about-icon-button');pathCopy.type='button';pathCopy.title=l.copyPath;pathCopy.setAttribute('aria-label',l.copyPath);pathCopy.append(svg('copy'));
    pathCopy.addEventListener('click',async()=>{
      try{if(!navigator.clipboard?.writeText)throw Error('clipboard unavailable');await navigator.clipboard.writeText(state.root||'');toast(l.copiedPath);}
      catch(e){toast(l.copyFailed,true);}
    });
    pathLine.append(path,pathCopy);library.append(el('div','about-section-caption',l.path),pathLine);wrap.append(library);

    const columns=el('div','about-columns');
    const services=el('section','about-section');services.append(heading(l.services));
    const service=(icon,name,isPresent,yes,no)=>{
      const line=el('div','about-service');
      const emblem=el('span','about-service-icon');emblem.append(svg(icon));
      const labels=el('div','about-service-labels');labels.append(el('strong','',name),el('small','',isPresent?yes:no));
      const flag=el('span','about-service-state'+(isPresent?' is-available':''),isPresent?l.available:l.unavailable);
      line.append(emblem,labels,flag);return line;
    };
    services.append(service('file',l.office,Boolean(state.features.libreoffice),l.officeYes,l.officeNo));
    services.append(service('search',l.pdf,Boolean(state.features.pdftotext),l.pdfYes,l.pdfNo));
    const features=el('section','about-section');features.append(heading(l.functions));
    const featureList=el('ul','about-features');
    for(const feature of l.features)featureList.append(el('li','',feature));
    features.append(featureList);columns.append(services,features);wrap.append(columns);

    const security=el('section','about-security');
    const secHeading=el('div','about-security-title');secHeading.append(svg('shield'),el('strong','',l.security));
    security.append(secHeading,el('p','',l.securityNote),el('p','about-validation',l.validation));wrap.append(security);

    const footer=el('div','about-actions');
    const logButton=el('button','secondary about-action');logButton.type='button';logButton.append(svg('list'),el('span','',l.log));
    logButton.addEventListener('click',()=>{$('content-modal').close();void showLogs();});
    const diagnostic=el('button','secondary about-action');diagnostic.type='button';diagnostic.append(svg('copy'),el('span','',l.copyTechnical));
    diagnostic.addEventListener('click',async()=>{
      const technical=[l.diagnosticTitle,`Version: ${state.version||'—'}`,`Mode: ${state.network?'network':'local'}`,`Library: ${state.root||'—'}`,`Interface language: ${state.lang}`,`Theme: ${state.theme}`,`LibreOffice: ${state.features.libreoffice?'yes':'no'}`,`pdftotext: ${state.features.pdftotext?'yes':'no'}`,'Log: data/libreged.log'].join('\n');
      try{if(!navigator.clipboard?.writeText)throw Error('clipboard unavailable');await navigator.clipboard.writeText(technical);toast(l.copiedTechnical);}catch(e){toast(l.copyFailed,true);}
    });
    footer.append(logButton,diagnostic,el('small','about-log-path',l.logLocation));wrap.append(footer);
    body.append(wrap);
  });
  $('content-modal').classList.add('about-dialog');
}
async function showLegal(thirdParty){
  const fr=state.lang==='fr';
  const title=thirdParty?(fr?'Licences des composants tiers':'Third-party licenses'):(fr?'Licence MIT':'MIT license');
  const panel=el('div','about-section');
  const back=el('button','secondary',fr?'Retour à À propos':'Back to About');back.type='button';
  back.addEventListener('click',()=>showInfo());
  const text=el('pre','legal-text',fr?'Chargement…':'Loading…');
  const selector=el('select','legal-selector');selector.setAttribute('aria-label',title);selector.hidden=true;
  panel.append(back,selector,text);
  contentModal(title,body=>body.append(panel));
  try{
    const result=await api('legal');
    const entries=result.documents.filter(item=>thirdParty?item.title!=='LICENSE':item.title==='LICENSE');
    if(!entries.length)throw Error(fr?'Notice indisponible dans cette distribution.':'Notice unavailable in this distribution.');
    let generation=0;
    async function read(id){
      const current=++generation;
      try{const item=await api('legal/document?id='+encodeURIComponent(id));if(current===generation)text.textContent=item.text;}
      catch(e){if(current===generation)text.textContent=e.message;}
    }
    for(const item of entries){const option=el('option','',item.title);option.value=String(item.id);selector.append(option);}
    selector.hidden=!thirdParty;selector.addEventListener('change',()=>void read(selector.value));
    await read(entries[0].id);
  }catch(e){text.textContent=e.message;}
}
async function restoreMetadata(file){try{
  const count=await runAction('meta-import','Restauration des métadonnées',file.name,async()=>{const text=await file.text();const info=JSON.parse(text);const {count}=await api('metadata-import',{method:'POST',json:info});await refreshTags();if(state.selected&&!state.selected.folder)await selectItem(state.selected);return count;});
  toast(count+' métadonnée(s) restaurée(s)');
}catch(e){toast('Restauration impossible : '+e.message,true);}}
function printSelected(){const item=state.selected;if(!item||item.folder)return;const url='/api/file?path='+encodeURIComponent(item.path);const win=window.open(url,'_blank','noopener,noreferrer');if(!win)toast('Autorisez l’ouverture des fenêtres pour imprimer.',true);}
function copySelected(){if(!state.selected)return;navigator.clipboard?.writeText(state.selected.path).then(()=>toast('Chemin copié')).catch(()=>toast('Copie non autorisée par le navigateur',true));}
function installDrop(){
  const canDrop=()=>state.user.admin||state.user.role==='contributor';
  const stage=$('preview-stage'),side=$('side-drop');let over=0;
  document.addEventListener('dragenter',e=>{if(canDrop()&&e.dataTransfer.types.includes('Files')){over++;side.classList.add('drag-over');}});
  document.addEventListener('dragleave',e=>{if(canDrop()&&e.dataTransfer.types.includes('Files')){over=Math.max(0,over-1);if(over===0)side.classList.remove('drag-over');}});
  document.addEventListener('dragover',e=>{if(canDrop()&&e.dataTransfer.types.includes('Files')){e.preventDefault();stage.classList.add('drag-over');}});
  document.addEventListener('drop',async e=>{
    if(!canDrop()||!e.dataTransfer.files.length)return;
    e.preventDefault();e.stopPropagation();over=0;side.classList.remove('drag-over');stage.classList.remove('drag-over');
    const target=e.target.closest('.folder-row');
    const folder=target?.dataset.path||(state.selected?.folder?state.selected.path:parentOf(state.selected?.path||''));
    await uploadFiles(e.dataTransfer.files,folder);
  });
  document.addEventListener('dragend',()=>{over=0;side.classList.remove('drag-over');stage.classList.remove('drag-over');});
}
function installResizer(){
  const splitter=$('splitter');let dragging=false;
  splitter.addEventListener('pointerdown',e=>{dragging=true;splitter.setPointerCapture(e.pointerId);document.body.style.userSelect='none';});
  splitter.addEventListener('pointermove',e=>{if(!dragging||window.innerWidth<720)return;const rect=$('shell').getBoundingClientRect();const pct=Math.max(22,Math.min(65,(e.clientX-rect.left)/rect.width*100));document.documentElement.style.setProperty('--nav-width',pct+'%');localStorage.setItem('libreged-navwidth',pct);});
  splitter.addEventListener('pointerup',()=>{dragging=false;document.body.style.userSelect='';});
  const saved=Number(localStorage.getItem('libreged-navwidth'));if(saved>=22&&saved<=65)document.documentElement.style.setProperty('--nav-width',saved+'%');
  splitter.addEventListener('keydown',e=>{if(!['ArrowLeft','ArrowRight'].includes(e.key))return;e.preventDefault();const current=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--nav-width'))||34;const next=Math.max(22,Math.min(65,current+(e.key==='ArrowLeft'?-2:2)));document.documentElement.style.setProperty('--nav-width',next+'%');localStorage.setItem('libreged-navwidth',next);});
}
function install(){
  $('search-form').addEventListener('submit',e=>{e.preventDefault();performSearch();});
  $('search').addEventListener('input',()=>{clearTimeout(state.searchTimer);state.searchTimer=setTimeout(performSearch,340);});
  $('tag-filter').addEventListener('change',()=>applyTagFilter($('tag-filter').value));
  $('btn-clear-tag-cloud').addEventListener('click',()=>applyTagFilter(''));
  $('btn-tag-display').addEventListener('click',()=>{setUIPreference('tagLayout',tagCloudMode==='sphere'?'list':'sphere');});
  $('clear-search').addEventListener('click',()=>{const hadSearch=state.search||$('search').value.trim()||$('tag-filter').value;clearTimeout(state.searchTimer);state.searchTimer=null;$('search').value='';$('tag-filter').value='';activeProgress.get('search')?.close();renderTagCloud(state.tagStats);if(hadSearch)resetPreviewAfterSearch();performSearch();});
  $('search').addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();$('clear-search').click();}});
  $('btn-global-menu').addEventListener('click',e=>showToolbarMenu('global',e.currentTarget));
  $('btn-add').addEventListener('click',e=>showToolbarMenu('add',e.currentTarget));
  initializeTagPanel();
  $('btn-create').addEventListener('click',newFolder);
  $('btn-import').addEventListener('click',()=>$('file-input').click());
  $('btn-scan').addEventListener('click',showScanDialog);
  $('scan-input').addEventListener('change',async e=>{const files=Array.from(e.target.files||[]);e.target.value='';if(files.length)await uploadFiles(files,scanTargetFolder);});
  $('btn-folder-import').addEventListener('click',()=>$('dir-input').click());
  $('file-input').addEventListener('change',async e=>{const folder=state.selected?.folder?state.selected.path:parentOf(state.selected?.path||'');await uploadFiles(e.target.files,folder);e.target.value='';});
  $('dir-input').addEventListener('change',async e=>{const folder=state.selected?.folder?state.selected.path:parentOf(state.selected?.path||'');await uploadFiles(e.target.files,folder,true);e.target.value='';});
  $('restore-input').addEventListener('change',async e=>{if(e.target.files[0])await restoreMetadata(e.target.files[0]);e.target.value='';});
  $('btn-reindex').addEventListener('click',refreshIndex);
  $('btn-reset-view').addEventListener('click',()=>{void resetWorkspaceView({refresh:true,announce:true});});
  $('btn-stats').addEventListener('click',showStats);$('btn-trash').addEventListener('click',showTrash);$('btn-logs').addEventListener('click',showLogs);$('btn-backups').addEventListener('click',showBackups);
  $('btn-options').addEventListener('click',showOptions);$('btn-accounts').addEventListener('click',showAccounts);$('btn-session').addEventListener('click',()=>{if(state.csrf)void showProfile();else{$('auth-overlay').hidden=false;$('auth-username').focus();}});$('btn-info').addEventListener('click',showInfo);$('btn-info-library').addEventListener('click',showInfo);
  $('btn-folder-color').addEventListener('click',showFolderColors);
  $('btn-more').addEventListener('click',e=>{if(!state.selected?.path)return;const r=e.currentTarget.getBoundingClientRect();if($('file-context-menu').hidden)showContextMenu(r.right-220,r.bottom+6,state.selected);else hideContextMenu();});
  document.addEventListener('pointerdown',e=>{if(!e.target.closest('#file-context-menu')&&!e.target.closest('#btn-more'))hideContextMenu();if(!e.target.closest('#toolbar-menu')&&!e.target.closest('#btn-global-menu')&&!e.target.closest('#btn-add'))hideToolbarMenu();});
  document.addEventListener('keydown',e=>{
    const popup=e.target.closest?.('#toolbar-menu,#file-context-menu');
    if(popup&&['ArrowDown','ArrowUp','Home','End'].includes(e.key)){
      const entries=[...popup.querySelectorAll('[role="menuitem"]')];
      if(entries.length){e.preventDefault();const pos=entries.indexOf(e.target);
        const next=e.key==='Home'?0:e.key==='End'?entries.length-1:
          ((pos+(e.key==='ArrowDown'?1:-1)+entries.length)%entries.length);
        entries[next].focus();
      }
    }
    if(e.key==='Escape'){
      const activeToolbar=$('btn-add').getAttribute('aria-expanded')==='true'?'btn-add':'btn-global-menu';
      const restore=popup?.id==='file-context-menu'?'btn-more':popup?.id==='toolbar-menu'?activeToolbar:null;
      hideContextMenu();hideToolbarMenu();if(restore)$(restore).focus();
    }
    if(e.key==='ArrowDown'&&e.target.matches('#btn-global-menu,#btn-add')){
      e.preventDefault();showToolbarMenu(e.target.id==='btn-add'?'add':'global',e.target);
    }
    if(e.key==='ArrowDown'&&e.target.id==='btn-more'&&!e.target.disabled){e.preventDefault();const r=e.target.getBoundingClientRect();showContextMenu(r.right-220,r.bottom+6,state.selected);}
  });
  window.addEventListener('resize',()=>{hideContextMenu();hideToolbarMenu();});
  $('btn-rename').addEventListener('click',renameSelected);$('btn-move').addEventListener('click',moveSelected);$('btn-delete').addEventListener('click',deleteSelected);
  $('tab-preview').addEventListener('click',()=>setDocumentTab('preview'));
  $('tab-details').addEventListener('click',()=>setDocumentTab('details'));
  $('tab-metadata').addEventListener('click',()=>setDocumentTab('metadata'));
  wireTabs(['tab-preview','tab-details','tab-metadata'],setDocumentTab);
  initializeUIPreferences();setActions(false);setDocumentTab('preview');
  const tagEntry=$('meta-tag-entry');
  tagEntry.addEventListener('focus',renderTagSuggestions);
  tagEntry.addEventListener('input',renderTagSuggestions);
  tagEntry.addEventListener('keydown',event=>{
    if(event.key==='ArrowDown'||event.key==='ArrowUp'){
      if(!tagSuggestions.open)renderTagSuggestions();
      if(tagSuggestions.open){event.preventDefault();updateTagSuggestionActive(tagSuggestions.active<0?(event.key==='ArrowDown'?0:tagSuggestions.matches.length-1):tagSuggestions.active+(event.key==='ArrowDown'?1:-1));}
    }else if(event.key==='Enter'){
      event.preventDefault();
      if(tagSuggestions.open&&tagSuggestions.active>=0)chooseExistingTag(tagSuggestions.matches[tagSuggestions.active].tag);
      else commitTagEntry();
    }else if(event.key===','){
      event.preventDefault();commitTagEntry();
    }else if(event.key==='Backspace'&&!tagEntry.value){
      const tags=parseTags($('meta-tags').value);
      if(tags.length)setMetaTags(tags.slice(0,-1));
    }else if(event.key==='Escape'){
      if(tagSuggestions.open){event.preventDefault();hideTagSuggestions();}
      else tagEntry.value='';
    }
  });
  tagEntry.addEventListener('blur',()=>{commitTagEntry();hideTagSuggestions();});
  window.addEventListener('resize',positionTagSuggestions);
  document.addEventListener('scroll',positionTagSuggestions,true);
  tagEntry.addEventListener('paste',event=>{
    const text=event.clipboardData?.getData('text')||'';
    if(text.includes(',')||text.includes('\n')){
      event.preventDefault();
      tagEntry.value=(tagEntry.value?tagEntry.value+', ':'')+text.replace(/\r?\n/g,',');
      commitTagEntry();
    }
  });
  $('tag-input-shell').addEventListener('click',event=>{
    if(event.target.closest('button'))return;
    if(!tagEntry.disabled){tagEntry.focus();renderTagSuggestions();}
  });
  renderMetaTagsPreview();
  $('btn-save').addEventListener('click',saveMetadata);$('btn-copy').addEventListener('click',copySelected);$('btn-print').addEventListener('click',printSelected);
  $('content-modal').addEventListener('close',hideHelpTip);
  $('content-close').addEventListener('click',()=>{hideHelpTip();$('content-modal').close();});
  enhancePasswordInput($('auth-password'),'Afficher ou masquer le mot de passe de connexion');
  $('auth-form').addEventListener('submit',async e=>{e.preventDefault();const pwd=$('auth-password').value;const username=$('auth-username').value.trim()||'admin';$('auth-error').textContent='';
    try{const response=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username,password:pwd}),credentials:'same-origin'});const info=await response.json();if(!response.ok)throw Error(info.error||'Connexion refusée');$('auth-password').value='';localStorage.setItem('libreged-last-user',username);await bootstrap();}
    catch(err){$('auth-error').textContent=err.message;}
  });
  applyLanguage(state.lang);installDrop();installResizer();bootstrap();
}
document.addEventListener('DOMContentLoaded',install);
