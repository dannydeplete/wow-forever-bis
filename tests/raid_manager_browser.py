"""Run the deployed raid controls against local fixtures, never contact Discord or Supabase."""
from pathlib import Path
import shutil
import subprocess
import tempfile

html = Path("index.html").read_text(encoding="utf-8")
css = html.split("<style>", 1)[1].split("</style>", 1)[0]
markup = html[html.index('<section class="view" id="raidView"'):html.index('<section id="itemView"')]
markup = html[html.index('<header class="top top-compact"'):html.index('</nav>')+6]+'<section id="adminView"><div class="panel-head"></div><div id="ownerDirectory" hidden></div></section>'+markup
logic = html[html.index("function rmCodeValue("):html.index("function navigationViewFromUrl()")].replace('https://render.worldofwarcraft.com/us/icons/56/', 'data:image/jpeg,')
logic += html[html.index("function farmPriority("):html.index("function farmSources(")]
logic += html[html.index("function agendaCalendar("):html.index("function dashboardRender(")]
markup += html[html.index('<section id="accentPanel"'):html.index('</section>',html.index('<section id="accentPanel"'))+10]
logic += html[html.index("function myBisRef("):html.index("function myBisRemember(")]
logic += html[html.index("function myBisFits("):html.index("function myBisCandidates(")]
logic += html[html.index("const MY_BIS_SLOTS="):html.index("let myBisLists=")]
logic += html[html.index("const QUICK_KEY="):html.index("const cloudKeyPrefixes=")]
logic += html[html.index("const ACCENT_KEY="):html.index("const PLAYER_PROFILE_KEY=")]
logic += html[html.index("let accentSaved="):html.index("accountProfileHasDraft=()=>{")]
markup += html[html.index('<section class="matrix-collapsible-panel matrix-preset-panel"'):html.index('</section>',html.index('<section class="matrix-collapsible-panel matrix-preset-panel"'))+10]+'<div id="matrixFavorites"></div>'
logic += html[html.index("let matrixSource="):html.index("const MATRIX_CASTER_SPEC_IDS=")]
esc = next(line for line in html.splitlines() if line.startswith("const esc = "))
logic += html[html.index('function mountForgeNavigation('):html.index("mountForgeNavigation(primaryTabs);")]
logic += html[html.index("const MATRIX_RAIDS="):html.index("const MATRIX_PANEL_STORAGE_KEY=")]
logic += html[html.index("function matrixNormalizeSourceText("):html.index("function matrixItemRaidIds(")]
logic += html[html.index("function gearSourceFactionAllowed("):html.index("function gearLootKindLabel(")]
logic += html[html.index("const SPEC_SOURCE_CATEGORIES="):html.index("function specSourceItemSources(")]
logic += html[html.index("function farmSources("):html.index("let raidMode=")]
fixture = """
const armoryMyBisFaction=p=>p.faction||'',armorySpecsForProfile=()=>[{id:'frost-mage'}],ARMORY_BIS_SLOT_BY_ARMORY_SLOT={HEAD:'head'},armorySlotGear=p=>p.gear[0];
const activeFaction='Horde';
const $=id=>document.getElementById(id);
const accountGet=$,cloudBusy=false,cloudAppReady=true,cloudPrefix='fixture',accountDialog=new EventTarget();
let tint=null,matrixPresets=[];
const MATRIX_PRESET_STORAGE_KEY='view';
let surfaces=null;
let bookRaw=null;
const accountStorage={getItem:k=>k===QUICK_KEY?JSON.stringify([{id:'item:647',name:'Test Gear',favorite:true,farm:true}]):k===RC_BOOK?bookRaw:k===THEME_KEY?surfaces:tint,setItem:(key,v)=>{if(key===RC_BOOK)bookRaw=v;else if(key===THEME_KEY)surfaces=v;else tint=v;},removeItem:key=>{if(key===THEME_KEY)surfaces=null;else tint=null;}};
const id="998707032230203474",link="https://discord.com/channels/"+[id,id,id].join('/');
const loadNormalizedModel=async()=>({bisEntries:[{specId:'frost-mage',itemId:'item:647',rank:1,factionId:'alliance',gearTrackId:'damage'},{specId:'frost-mage',itemId:'item:647',rank:3,factionId:'horde',gearTrackId:'healing'}],items:[{name:'Excluded gear',itemId:'812',tooltip:{itemId:812}},{itemId:'647',name:'Test Gear',quality:4,tooltip:{itemId:647}}]});
const armoryProfilesCache=[{key:'a',name:'Gear Test',region:'eu',gear:[{itemId:647}]}];
let normalizedModel=null;
const SEARCH_MIN_LENGTH=3,itemCatalogLoaded=true,itemCatalogError=false,itemCatalog=[];
const modelClassSpecEntries=()=>[],accountCanView=id=>id!=='adminView';
let myBisMode='standard',quickView='',changedDraft=false;
const setView=id=>{quickView=id;},myBisRemember=()=>{},myBisDirtyNow=()=>{changedDraft=true;},myBisRenderSlots=()=>{},myBisStatus=()=>{};
const initializeMyBis=()=>{},myBisStorageError=false,myBisDirty=true,myBisDraft={slots:{},name:'Draft',faction:'Alliance'};
const myBisRead=()=>[{id:'my-list',specId:'frost-mage',name:'List',faction:'Alliance',trackId:'damage',slots:{head:{id:'item:647',priority:'high'}}}];
let sharedItems={};const ledger=[];let resItems=[],liveCalls=0;
let savedPlayer={id:'p',revision:1,attendance:'yes',placement:'open',spec:'frost-mage',character_name:'<Test>'};
// Headless --dump-dom can finish while Blob.text() still waits for file IO.
// Inspect the exact bytes passed to the native Blob before virtual time expires.
const files=[],exportBytes=new WeakMap();
const Blob=class extends window.Blob{
 constructor(parts,opts){
  super(parts,opts);
  if(parts.length!==1||typeof parts[0]!=='string')throw Error('export encoding');
  const bytes=new TextEncoder().encode(parts[0]);
  if(bytes.length!==this.size)throw Error('export size');
  exportBytes.set(this,bytes);
 }
};
function readExport(){return new TextDecoder().decode(exportBytes.get(files.pop()))}
URL.createObjectURL=blob=>{files.push(blob);return 'blob:fixture'};
let png=false;
HTMLAnchorElement.prototype.click=function(){this.dataset.clicked='true';if(this.download.endsWith('.png'))png=this.href.startsWith('data:image/png;base64,iVBOR');};
let allowed=false,labCalls=0;const accountIsAdmin=()=>allowed,accountRefreshRole=async()=>allowed;
let approval='hidden',approvalVer=0;
let saved=null,accountUser={id:'fixture'},accountReloading=false;
const accountDeadline=p=>p;
let feedbackRecord;
const accountClient={rpc:async(name,args)=>{
 if(name==='submit_feedback'){feedbackRecord={id:'fixture',category:args.p_category,area:args.p_area,message:args.p_message,created_at:new Date().toISOString(),state:'open',revision:1};return {data:true};}
 if(name==='manage_feedback'){if(args.p_id)feedbackRecord.state=args.p_state;return {data:feedbackRecord?[feedbackRecord]:[]};}
 if(name==='raid_agenda')return {data:[{...saved,title:'<Agenda>',leader:true,attendance:'yes',seat:7,phase:'open',used:1,sr_limit:2}]};
 if(name==='raid_test_fixture'){labCalls++;return {data:{scenario:args.p_scenario,capacity:20,rows:Array.from({length:20},(_,i)=>({id:'test-'+(i+1),seat:i+1,spec:'frost-mage'}))}}}
 liveCalls++;
 if(name==='raid_wish_share'){
  if(args.p_action==='withdraw')sharedItems={};
  if(args.p_action==='share')sharedItems=args.p_items;
  if(args.p_action==='compare')return {data:sharedItems[647]?[{rank:1,name:'<Mage>',spec:'frost-mage',seat:7}]:[]};
  return {data:{version:1,items:sharedItems,signup:1,zone:'all'}};
 }
 if(name==='raid_loot_log'){
  if(args.p_action==='award')ledger.push({seq:1,itemId:args.p_item,recipient:args.p_recipient,boss:args.p_boss,recordedAt:'2027-01-01',reverses:null});
  if(args.p_action==='reverse')ledger.push({...ledger[0],seq:2,reverses:args.p_reverse});
  return {data:{seq:ledger.length,entries:ledger}};
 }
 if(name==='raid_reservations'){
  if(args.p_action==='add')resItems=[{item:647,mine:true,count:1,hr:false}];
  if(args.p_action==='remove')resItems=[];
  return {data:{zone:'hyjal-summit',allowed:[647],signupSpec:'frost-mage',version:1,signupRevision:1,phase:'open',eligible:true,items:resItems,limit:1}};
 }
 if(name==='raid_lineup'){
  const row={seat:3,spec:'frost-mage'},full={...row,name:'<Secret>'};
  if(!args.p_action)return {data:approval==='hidden'?null:{mode:approval,rows:[approval==='names'?full:row],capacity:20,changed:'2027-01-01'}};
  if(args.p_action!=='preview'){
   if(args.p_version!==approvalVer)return {error:{message:'stale'}};
   approval=args.p_action;approvalVer++;
  }
  return {data:{mode:approval,version:approvalVer,event:1,published:true,rows:[full],capacity:20,lineup:[[3,'id',1]]}};
 }
 if(name==='raid_by_code')return {data:saved};
 if(name==='raid_move_seat'||name==='raid_pin_seat'){
  if(args.p_revision!==savedPlayer.revision)return {error:{message:'signup changed'}};
  const patch=name==='raid_move_seat'?{placement:args.p_place,seat:args.p_seat}:{seat_locked:args.p_locked};
  savedPlayer={...savedPlayer,...patch,revision:savedPlayer.revision+1};
  return {data:[savedPlayer]};
 }
 if(name==='raid_roster')return {data:[savedPlayer]};
 if(name==='raid_my_signup')return {data:args.p_name?{character_name:args.p_name,spec:args.p_spec,attendance:args.p_attendance,revision:1,placement:'open'}:null};
 throw Error(name);
},from:()=>({
 insert:async v=>{saved={...v,code:'ABCD12345678',revision:1};return {error:null}},
 select:()=>({order:async()=>({data:saved?[saved]:[]})})
})};
const fetch=async()=>({ok:true,text:async()=>JSON.stringify({id,serverId:id,channelId:id,title:'Hyjal',startTime:1800000000,signUps:[{name:'<Danny>',className:'Druid',status:'queued'}]})});
"""
checks = """
(async()=>{
 function check(v,msg){if(!v)throw Error(msg)}
 try{
  const nav=document.querySelector('nav.tabs'),originalTabs=[...nav.querySelectorAll('.tab')];
  mountForgeNavigation(nav);
  const triggers=nav.querySelectorAll('.nav-trigger'),dbButton=triggers[0],sheet=$('nav-database');
  check(originalTabs.length===10&&triggers.length===5&&triggers[1].parentElement.hidden&&triggers[4].parentElement.hidden,'guest menu');
  check(!nav.querySelector('.nav-more')&&sheet.hidden&&nav.scrollWidth<=nav.clientWidth+1&&getComputedStyle(nav).position==='sticky','collapsed sticky navigation');
  dbButton.click();
  check(sheet.querySelectorAll('.tab:not([hidden])').length===3&&sheet.scrollWidth<=sheet.clientWidth+1,'database menu');
  dbButton.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true}));
  check(document.activeElement.dataset.view==='itemView','focus first');
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true}));
  check(document.activeElement.dataset.view==='matrixView','focus next');
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
  check(sheet.hidden&&document.activeElement===dbButton,'escape menu');
  for(const t of nav.querySelectorAll('[data-account-only]'))t.hidden=false;
  await Promise.resolve();triggers[1].click();
  check(!triggers[1].parentElement.hidden&&triggers[4].parentElement.hidden,'account menu');
  const adminButton=nav.querySelector('.admin-tab');adminButton.hidden=false;
  const bi=nav.querySelector('[data-view=myBisView]');
  nav.querySelector('.tab.active').classList.remove('active');bi.classList.add('active');bi.click();
  await Promise.resolve();
  check($('nav-character').hidden&&triggers[1].classList.contains('active')&&bi.getAttribute('aria-current')==='page','section active');
  check(nav.scrollWidth<=nav.clientWidth+1,'all groups fit');
  triggers[4].click();check(adminButton.offsetWidth>0,'admin appears');
  check($('nav-admin').getBoundingClientRect().right<=innerWidth+1,'admin inside screen');
  document.body.dispatchEvent(new Event('pointerdown',{bubbles:true}));
  check($('nav-admin').hidden,'outside menu');
  triggers[4].click();adminButton.hidden=true;await Promise.resolve();
  check(triggers[4].parentElement.hidden&&$('nav-admin').hidden,'role revocation closes menu');
  nav.remove();
  $('raidView').classList.add('active');
  $('fbPanel').open=true;await new Promise(ok=>setTimeout(ok,20));
  $('fbList').value='my-list';$('fbOut').click();
  check($('fbCode').value==='FB1;B;647:1;END','personal addon code');
  $('fbList').value='';
  $('fbInput').value='FB1;C,Danny,MAGE;G,1,647;R,2,<Danny>,MAGE;L,1800000000,647,Alice,Test;END,4';
  $('fbRead').click();
  check($('fbData').textContent.includes('Alice')&&$('fbReview').textContent.includes('<Danny>')&&!$('fbReview').querySelector('danny'),'snapshot preview');
  check($('fbReview').querySelector('button').disabled,'require spec');
  $('fbReset').click();$('fbPanel').open=false;
  $('rmDiscord').value=link;
  await rmImport(false);
  check($('rmPreview').textContent.includes('<Danny>'),'preview');
  $('rmApply').click();
  check($('rmTitle').value==='Hyjal','apply');
  $('rmZone').value='hyjal-summit';
  await $('rmForm').onsubmit({preventDefault(){}});
  check($('rmList').textContent.includes('Privater Entwurf'),'save');
  check(!$('rmList').querySelector('[data-rm=link]'),'draft sharing');
  saved.published=true;await rmList();
  check($('rmList').querySelector('[data-rm=link]'),'published sharing');
  $('rmCode').value=saved.code;await rmLookup();
  check($('rmGuest').querySelector('a').href===link,'Discord link');
  check(!$('rmGuest').querySelector('button'),'guest actions');
  saved.web_signup=true;await rmList();
  const tick=()=>new Promise(ok=>setTimeout(ok,10));
  siteFeedback('inbox');check(!$('siteFeedback'),'no inbox without role');
  siteFeedback('send');const feedback=$('siteFeedback');
  feedback.querySelector('textarea').value='<img src=x> test';feedback.querySelector('form').requestSubmit();await tick();
  check(feedback.textContent.includes('Danke')&&feedbackRecord.area==='raidView','submit feedback');
  feedback.close();feedback.remove();allowed=true;siteFeedback('inbox');await tick();
  const inbox=$('siteFeedback'),entry=inbox.querySelector('article');
  check(!entry.querySelector('img')&&entry.textContent.includes('<img src=x>'),'escaped feedback');
  entry.querySelector('select').value='done';entry.querySelector('select').onchange();entry.querySelector('button').click();await tick();
  check(feedbackRecord.state==='done','triage');inbox.close();inbox.remove();allowed=false;
  await rcPublish($('rmList').querySelector('article'),saved);
  const share=$('rmList').querySelector('.rc-share');
  check(!share.textContent.includes('<Secret>'),'private preview');
  const publish=async k=>{share.querySelector('[data-share='+k+']').click();await tick()};
  await publish('release');
  check(approval==='specs'&&$('rmShared').textContent.includes('Frost Mage')&&!$('rmShared').textContent.includes('<Secret>'),'public specs');
  const finder=$('rmShared').querySelector('input');
  finder.value='frost';finder.oninput();
  check($('rmShared').querySelectorAll('.rc-match').length===1,'group search');
  finder.value='absent';finder.oninput();check(!$('rmShared').querySelector('.rc-box:not([hidden])'),'group hidden');
  $('rmShared').querySelector('[data-reset-groups]').click();
  check($('rmShared').querySelectorAll('.rc-box:not([hidden])').length===4,'reset groups');
  await publish('discord');
  const message=share.querySelector('.rc-discord textarea').value;
  check(message.includes('Frost Mage')&&!message.includes('Secret')&&message.includes('groups=1'),'discord projection');
  share.querySelector('.rc-names').click();
  check(share.textContent.includes('<Secret>')&&!share.querySelector('secret'),'name escaped');
  window.confirm=()=>false;await publish('release');check(approval==='specs','name cancel');
  window.confirm=()=>true;await publish('release');check($('rmShared').textContent.includes('<Secret>'),'explicit names');
  await publish('hidden');check(!$('rmShared').textContent,'withdraw');
  approvalVer++;await publish('release');check(share.textContent.includes('Stand geändert'),'stale publish');
  share.remove();
  await rmRoster(saved,$('rmList').querySelector('article'));
  check($('rmList').innerText.includes('<Test>'),'roster');
  accountUser=null;
  await rmLookup();
  $('rmChar').value='Test Mage';$('rmClass').value='mage';$('rmClass').onchange();$('rmSpec').value='frost-mage';
  await $('rmJoin').querySelector('form').onsubmit({preventDefault(){}});
  check($('rmJoinNote').textContent.includes('gespeichert')&&!$('rmPrivate').hidden,'guest signup');
  check(!$('rmJoin').innerHTML.includes(rmKeys.get(saved.code)),'guest key');
  const box=$('rmPublicRes');
  await rmReservePanel(box,saved.code,false);
  check(saved.loot_zone==='hyjal-summit'&&box.textContent.includes('BiS #1')&&!box.textContent.includes('Excluded gear'),'loot scope and rank');
  box.querySelector('.rm-display').value='wish';box.querySelector('.rm-display').onchange();
  check(box.querySelector('.rm-loot').textContent.includes('Test Gear'),'guest recommendations');

  box.querySelector('[data-reserve=add]').click();await tick();
  check(box.textContent.includes('Meine SR · 1 / 1'),'reserve');
  box.querySelector('[data-reserve=export]').click();await tick();
  const out=box.querySelector('.rm-export');
  check(!out.hidden&&out.querySelector('textarea').value.includes('Test Gear')&&out.querySelectorAll('[data-file]').length===2,'personal export');
  check(!out.querySelector('textarea').value.includes(rmKeys.get(saved.code)),'private link leak');
  out.querySelector('[data-file=json]').click();
  check(JSON.parse(readExport()).scope==='personal','personal json');
  box.querySelector('[data-reserve=remove]').click();await tick();
  check(box.textContent.includes('Meine SR · 0 / 1')&&box.querySelector('.rm-export').hidden,'withdraw');
  resItems=[{item:647,mine:false,count:2,hr:false,names:['Member A','Member B']}];
  const leader=document.createElement('article');$('rmPublicRes').append(leader);
  await rmReservePanel(leader,saved.code,true,saved.starts_at);
  leader.querySelector('[data-reserve=export]').click();await tick();
  const preview=leader.querySelector('.rm-export textarea').value;
  check(leader.querySelector('.rm-export details:last-child textarea').value==='FB1;R;647:1;END','anonymous addon reserve');
  check(preview.includes('2× SR')&&!preview.includes('Member'),'anonymous Discord text');
  leader.querySelector('[data-file=csv]').click();
  const csv=readExport();
  check(csv.includes('Member A')&&csv.includes('Member B')&&!csv.includes(saved.code),'leader csv');
  leader.querySelector('[data-reserve=desk]').click();await tick();
  const desk=leader.querySelector('.rm-desk'),lookup=desk.querySelector('input');
  lookup.value='item:647';lookup.oninput();
  check(desk.textContent.includes('Member A')&&!desk.querySelector('form'),'open desk');
  check(!box.querySelector(':scope > .rm-reserve [data-reserve=desk]'),'guest desk');
  const award=rmLedger(desk,saved.code,new Map());await tick();
  await award(647,'Alice','<Boss>',1);
  check(desk.textContent.includes('Alice')&&!desk.querySelector('boss'),'history escaped');
  desk.querySelector('.rm-ledger .rm-names button').click();await tick();
  check(desk.textContent.includes('Korrektur für #1'),'reverse logged');
  resItems=[];leader.remove();
  check(!box.querySelector('.rm-goals')&&!box.querySelector('.rm-gear')&&!box.querySelector('.rm-wishes option[value="my-list"]'),'guest gear isolated');
  accountUser={id:'fixture'};
  const opts=document.createElement('section');$('rmPublicRes').append(opts);
  rmOfferWishes(opts,saved.code,{spec:'frost-mage',revision:1});
  const details=opts.querySelector('details');details.open=true;await tick();
  const wishList=opts.querySelector('select');wishList.value='0';wishList.onchange();
  check(!sharedItems[647],'consent first');
  opts.querySelector('button').click();await tick();check(sharedItems[647]===1,'wish share');
  const compare=document.createElement('div');opts.append(compare);rmCompareWishes(compare,saved.code,647);
  compare.querySelector('button').click();await tick();
  check(compare.textContent.includes('<Mage>')&&!compare.querySelector('mage'),'wish projection');
  opts.querySelector('[data-revoke]').click();await tick();check(!sharedItems[647],'withdraw wish');opts.remove();
  const extra=document.createElement('article');$('rmPublicRes').append(extra);
  await rmReservePanel(extra,'AAAA11112222',false);
  const setChoice=(sel,v)=>{const el=extra.querySelector(sel);el.value=v;el.onchange()};
  setChoice('.rm-display','goals');
  const panel=extra.querySelector('.rm-goals');
  check(!panel.hidden&&extra.querySelector('.rm-loot').textContent.includes('★ Favorit'),'private goals');
  panel.querySelector('[data-goal=gain]').click();
  check(!extra.querySelector('.rm-loot [data-item]'),'no rank claim without profile');
  panel.querySelector('[data-clear-goals]').click();
  check(extra.querySelector('.rm-loot [data-item]')&&panel.scrollWidth<=panel.clientWidth+1,'goal reset and layout');
  setChoice('.rm-gear','a');check(!extra.querySelector('.rm-loot [data-item]'),'equipped target hidden');
  setChoice('.rm-gear','');setChoice('.rm-display','all');
  setChoice('.rm-faction','horde');check(extra.textContent.includes('BiS #3'),'horde filter');
  setChoice('.rm-track','damage');check(!extra.textContent.includes('BiS #3'),'track filter');
  setChoice('.rm-gear','a');check(extra.textContent.includes('Ausgerüstet'),'equipped');
  const picks=extra.querySelector('.rm-wishes');picks.value='my-list';picks.onchange();
  check(extra.textContent.includes('Prio hoch')&&!extra.textContent.includes('BiS #1'),'private preferences');
  setChoice('.rm-display','needed');check(!extra.querySelector('[data-item]'),'hide equipped');
  setChoice('.rm-gear','');check(extra.querySelector('[data-item]'),'restore wish');
  check($('raidView').clientWidth>0&&$('raidView').scrollWidth<=$('raidView').clientWidth+1,'layout');
  await rcOpen();
  const board=$('rcBoard');
  check(board.querySelectorAll('.rc-groups .rc-box').length===4,'20 seats');
  const press=selector=>board.querySelector(selector).click();
  press('[data-cmd=add]');press('[data-cmd=add]');
  press('[data-cmd=suggest]');check(rcFree.rows[1].seat===2,'suggestion is read only');
  press('[data-cmd=applyPlan]');check(rcFree.rows[1].seat===6,'spread mages');
  press('[data-cmd=undo]');check(rcFree.rows[1].seat===2,'undo plan');
  const dialogNow=()=>document.querySelector('dialog.rc-dialog[open]');
  press('[data-cmd=lock]');
  check(!board.querySelector('.rc-palette')&&board.querySelector('[data-seat="1"]').disabled,'lineup frozen');
  await rcOpen(null,null,[{spec:'fire-mage'}]);check(rcFree.rows.length===2&&rcFree.locked,'import guarded');
  press('[data-cmd=png]');
  check(dialogNow().querySelector('canvas').width===2628&&!dialogNow().querySelector('input').checked,'anonymous canvas');
  dialogNow().querySelector('[data-cmd=download]').click();check(png,'valid PNG download');dialogNow().close();
  press('[data-cmd=lock]');
  board.querySelector('[data-seat="1"]').dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true}));
  press('[data-cmd=edit]');
  const editForm=dialogNow().querySelector('form');
  editForm.elements.player.value='Testname';editForm.elements.cls.value='priest';editForm.elements.cls.onchange();editForm.elements.spec.value='holy-priest';
  editForm.requestSubmit();check(rcFree.rows[0].seat===1&&rcFree.rows[0].spec==='holy-priest'&&rcFree.rows[0].character_name==='Testname','rename and respec');press('[data-cmd=undo]');
  press('[data-duplicate="0"]');dialogNow().querySelector('[data-cmd=duplicate]').click();
  check(rcFree.rows.length===4&&rcFree.rows[2].seat===6,'duplicate group');press('[data-cmd=undo]');
  press('[data-cmd=book]');dialogNow().querySelector('input[type=text]').value='My raid';
  dialogNow().querySelector('[data-cmd=saveNew]').click();check(bookRaw&&!bookRaw.includes('Spieler'),'anonymous template');
  dialogNow().querySelector('[data-cmd=load]').click();dialogNow().querySelector('[data-cmd=load]').click();
  check(rcFree.rows.length===2&&rcFree.rows[0].id!=='local-1','load template');press('[data-cmd=undo]');
  check(rcFree.rows[0].id==='local-1','undo load');
  board.querySelector('.rc-advice').open=true;press('[data-advice]');
  check(board.querySelector('.rc-choose')&&rcFree.rows.length===2,'suggest without mutation');press('[data-reset-palette]');
  board.querySelector('.rc-effects').open=true;
  check(board.querySelector('.rc-coverage').textContent.includes('Mage · Spieler 1'),'coverage');
  check(board.querySelectorAll('.rc-effect img').length===8,'buff icons');
  $('rcScope').value='2';$('rcScope').dispatchEvent(new Event('change',{bubbles:true}));
  check(board.querySelectorAll('.rc-effect img').length===5,'party icons');
  press('[data-provider=shaman]');press('.rc-choose [data-template="restoration-shaman"]');
  check(rcFree.rows.at(-1).seat===6,'buff group placement');press('[data-cmd=undo]');
  press('[data-seat="1"]');press('[data-seat="6"]');
  check($('rcScope').value==='2'&&board.querySelector('.rc-effects').open,'keep group');
  board.querySelector('.rc-effects').open=false;
  check(board.querySelector('[data-seat="6"]').dataset.player==='local-1','click move');
  press('[data-seat="6"]');press('[data-cmd=pin]');
  check(!board.querySelector('[data-seat="6"]').draggable,'pin');
  press('[data-seat="2"]');press('[data-seat="6"]');
  check(rcFree.rows[0].seat===6,'protect pin');
  press('[data-cmd=undo]');press('[data-cmd=redo]');check(rcFree.rows[0].seat_locked,'redo');
  press('[data-cmd=undo]');check(!rcFree.rows[0].seat_locked,'undo');
  const dt=new DataTransfer();
  function drag(selector,event){board.querySelector(selector).dispatchEvent(new DragEvent(event,{bubbles:true,cancelable:true,dataTransfer:dt}))}
  drag('[data-seat="6"]','dragstart');drag('[data-seat="2"]','dragover');drag('[data-seat="2"]','drop');
  check(board.querySelector('[data-seat="2"]').dataset.player==='local-1','drag swap');
  board.querySelector('[data-seat="2"]').dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true}));
  press('[data-cmd=bench]');
  check(!board.querySelector('[data-seat="2"]').dataset.player&&rcFree.rows[0].placement==='bench','bench');
  check(board.scrollWidth<=board.clientWidth+1,'comp width');
  check(board.querySelectorAll('.rc-line').length===9&&board.querySelectorAll('.rc-tile').length===45,'class and spec icons');
  press('[data-role-filter=Heal]');
  check([...board.querySelectorAll('.rc-tile .rc-badge')].every(x=>rcRole(x.parentElement.dataset.template)==='Heal'),'heal picker');
  press('[data-role-filter=Heal]');
  drag('[data-template="holy-priest"]','dragstart');drag('[data-seat="6"]','drop');
  check(rcFree.rows.length===2,'prevent replacement');
  drag('[data-template="holy-priest"]','dragstart');drag('[data-seat="3"]','dragover');drag('[data-seat="3"]','drop');
  check(rcFree.rows.at(-1).spec==='holy-priest'&&rcFree.rows.at(-1).seat===3,'drop spec');
  press('[data-cmd=undo]');
  drag('[data-template="druid"]','dragstart');drag('[data-seat="4"]','drop');
  check(rcFree.rows.length===2&&board.querySelector('.rc-choose'),'class requires spec');
  press('.rc-choose [data-template="feral-bear-druid"]');
  check(rcFree.rows.at(-1).seat===4&&rcFree.rows.at(-1).spec==='feral-bear-druid','resolve class');
  press('[data-cmd=undo]');
  press('[data-seat="5"]');press('[data-template="arcane-mage"]');
  check(rcFree.rows.at(-1).seat===5,'tap seat then spec');press('[data-cmd=undo]');
  press('[data-template="protection-warrior"]');check(rcFree.rows.at(-1).seat===1,'next free seat');press('[data-cmd=undo]');
  drag('[data-template="fire-mage"]','dragstart');drag('[data-dest="bench"]','drop');
  check(rcFree.rows.at(-1).placement==='bench','drop on bench');press('[data-cmd=undo]');
  await rcOpen(saved);check(!board.querySelector('.rc-palette'),'no palette in online raid');press('[data-player=p]');press('[data-seat="3"]');await tick();
  check(board.querySelector('[data-seat="3"]').dataset.player==='p','saved seat');
  press('[data-cmd=undo]');await tick();check(savedPlayer.placement==='open','online undo');
  press('[data-cmd=redo]');await tick();check(savedPlayer.seat===3,'online redo');
  press('[data-player=p]');press('[data-cmd=pin]');await tick();check(savedPlayer.seat_locked,'online pin');
  savedPlayer={...savedPlayer,revision:savedPlayer.revision+1};
  press('[data-cmd=undo]');await tick();check(savedPlayer.seat_locked&&$('rcMessage').textContent.includes('aktualisieren'),'stale undo');
  await rcOpen();check(rcFree.rows.length===2,'separate local state');
  press('[data-cmd=close]');
  labLaunch();check($('labHost').hidden,'denied lab');
  const beforeLab=liveCalls;allowed=true;labLaunch();$('labScenario').value='reserve';await labGenerate();
  check(labCalls===1&&$('labBoard').querySelectorAll('[data-player]').length>=20,'test players');
  $('labBoard').querySelector('[data-cmd="suggest"]').click();
  check(!$('labBoard').querySelector('.rc-preview').hidden,'group preview');
  $('labBoard').querySelector('[data-cmd="discardPlan"]').click();
  check($('labRes').textContent.includes('Test 002')&&!$('labRes').textContent.includes('Export vorbereiten'),'simulated reserves');
  $('labPlayer').click();await tick();
  $('labRes').querySelector('[data-reserve=add]').click();await tick();
  check(liveCalls===beforeLab&&$('labRes').querySelector('[data-reserve=remove]'),'local only');
  $('labRes').querySelector('[data-reserve=increase]').click();await tick();
  check($('labRes').textContent.includes('Meine SR · 2 / 2')&&!$('labRes').querySelector('[data-reserve=increase]'),'multi full');
  $('labRes').querySelector('[data-reserve=remove]').click();await tick();
  check($('labRes').textContent.includes('Meine SR · 1 / 2'),'remove one');
  $('labLead').click();await tick();
  $('labRes').querySelector('[data-reserve=locked]').click();await tick();
  $('labRes').querySelector('[data-reserve=desk]').click();await tick();
  const testDesk=$('labRes').querySelector('.rm-desk'),query=testDesk.querySelector('input');
  query.value='278204';query.oninput();
  const grant=testDesk.querySelector('form');grant.querySelector('input').value='Test 002';
  await grant.onsubmit({preventDefault(){}});
  check(testDesk.querySelector('.rm-records').textContent.includes('Test 002')&&!testDesk.querySelector('[data-save]'),'local record');
  testDesk.querySelector('[data-back]').click();check(!testDesk.querySelector('[data-back]')&&liveCalls===beforeLab,'undo record');
  $('labScenario').value='blind';await labGenerate();
  $('labPlayer').click();await tick();
  check($('labRes').textContent.includes('Verdeckte SR')&&!$('labRes').textContent.includes('Test 002')&&!$('labRes').querySelector('[value=conflict]'),'concealed');
  $('labClear').click();check(!labSession&&rcFree.rows.length===2,'lab clear');
  $('labEnd').click();check($('labHost').hidden,'end test');
  $('rmCheckComp').click();
  const review=$('rmReview'),apply=review.querySelector('button'),spec=review.querySelector('select');
  check(apply.disabled,'unresolved spec');
  spec.value='balance-druid';spec.onchange();apply.click();
  check(rcFree.rows.length===3&&rcFree.rows.at(-1).placement==='bench','import bench');
  check(apply.disabled,'prevent duplicate');
  press('[data-cmd=undo]');check(rcFree.rows.length===2&&!apply.disabled,'undo import');
  press('[data-cmd=redo]');check(rcFree.rows.length===3&&apply.disabled,'redo import');
  $('rmJson').value=JSON.stringify({id,serverId:id,channelId:id,title:'Hyjal',startTime:1800000000,signUps:[{name:'<Danny>',className:'Druid',status:'absent'}]});
  await rmImport(true);
  check($('rmPreview').textContent.includes('Abgesagt')&&!$('rmPreview').querySelector('danny'),'escaped cancellation');
  $('rmPreview').querySelector('[data-check-player]').click();
  check(rcFree.rows.length===3&&$('rcBoard').querySelector('[aria-pressed=true]').textContent.includes('<Danny>'),'manual review without removal');
  press('[data-cmd=undo]');check(rcFree.rows.length===2,'undo import after refresh');
  $('rcTextImport').open=true;
  $('rcPasteText').value='Gruppe 2 · — | Nova (Frost Mage) | — | — | —';
  $('rcReadText').click();$('rcTextReview').querySelector('button').click();
  check(rcFree.rows.at(-1).seat===7&&rcFree.rows.at(-1).character_name==='Nova','paste group position');
  $('rcClearText').click();check(!$('rcTextReview').textContent,'clear text');
  $('rmClear').click();check(!$('rmPreview').textContent,'clear');
  if(!$('dashboardView'))document.body.insertAdjacentHTML('beforeend','<section id="dashboardView"><section id="raidAgenda"></section></section>');
  $('dashboardView').classList.add('active');await agendaLoad();
  const agenda=$('raidAgenda');
  check(agenda.textContent.includes('<Agenda>')&&agenda.textContent.includes('Gruppe 2')&&!agenda.querySelector('agenda'),'private agenda');
  agenda.querySelector('[data-agenda=maybe]').click();check(!agenda.querySelector('[data-calendar]'),'agenda filter');
  agenda.querySelector('[data-agenda=sr]').click();agenda.querySelector('[data-calendar]').click();
  check(readExport().includes('BEGIN:VEVENT'),'calendar file');
  const targets=document.createElement('div');agenda.append(targets);
  const target={status:'open',verified:true,slot:{key:'head'},target:{name:'<Wish>',priority:'high'}};
  dashboardFarm(targets,[{category:'raid',location:'Hyjal Summit',locationKey:'hyjal',bosses:[{key:'test',label:'Boss',rows:new Map([['head',target]])}]}],{key:'hero'},{id:'test'});
  targets.querySelector('[data-source=raid]').click();
  check(targets.textContent.includes('<Wish>')&&!targets.querySelector('wish')&&targets.querySelector('[data-step-index="0"]'),'dashboard targets');
  accentSetup();
  const themes=$('themePresets').querySelectorAll('button');
  check(themes.length===6&&$('themeFields').children.length===6,'appearance options');
  themes[2].click();check(!surfaces&&document.documentElement.hasAttribute('data-custom-theme'),'palette draft');
  $('accentCancel').click();check(!document.documentElement.hasAttribute('data-custom-theme'),'palette cancel');
  themes[1].click();$('accentSave').click();check(JSON.parse(surfaces).bg==='#060e19'&&tint==='#80d9ff','save ice');
  $('theme-panel').value='#ffffff';$('theme-panel').oninput();check(document.documentElement.style.getPropertyValue('--panel')==='#414141','limit bright panel');
  surfaces=null;$('accentSave').click();check(!surfaces&&tint==='#80d9ff','surface conflict');
  $('accentReset').click();$('accentSave').click();check(tint===null&&!surfaces,'theme reset');
  const ice=$('accentColors').querySelector('[aria-label=Eisblau]');
  ice.click();check(!tint&&$('accentPicker').value==='#80d9ff','preview');
  accountDialog.dispatchEvent(new Event('close'));check($('accentPicker').value==='#e5b95c','cancel');
  ice.click();$('accentSave').click();check(tint==='#80d9ff','accent save');
  $('accentReset').click();tint='#abcdef';$('accentSave').click();check(tint==='#abcdef'&&$('accentPicker').value===tint,'accent stale');
  $('accentReset').click();$('accentSave').click();check(tint===null,'accent reset');
  tint=JSON.stringify([{id:'one',name:'Old',state:{search:'ring'}}]);
  matrixPresets=readMatrixPresets();renderMatrixPresetOptions('one');matrixViewEdit('star');matrixFavorites();
  check($('matrixFavorites').textContent.includes('Old'),'star');
  $('matrixPresetName').value='New';matrixViewEdit('rename');
  check(JSON.parse(tint)[0].favorite&&JSON.parse(tint)[0].name==='New'&&JSON.parse(tint)[0].state.search==='ring','rename');
  tint='[]';matrixViewEdit('star');check(tint==='[]'&&!matrixPresets.length,'stale tab');
  document.body.prepend(nav);
  const mem=new Map();
  accountStorage.getItem=k=>mem.get(k);
  accountStorage.setItem=(k,v)=>mem.set(k,v);
  normalizedModel={items:[{id:'item:647',name:'Test <helm>',catalogSlot:'Head'}]};
  accountUser={id:'fixture'};
  quickSetup();
  $('quickOpen').click();
  check($('quickBox').open&&!$('quickResults').textContent.includes('Admin'),'quick guest admin filter');
  $('quickQuery').value='647';$('quickQuery').oninput();
  $('quickQuery').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
  await new Promise(resolve=>setTimeout(resolve,10));
  check($('quickTarget').options.length===1&&$('quickSlot').options.length===1&&!$('quickResults').querySelector('helm'),'dirty draft and text escaping');
  $('quickFavorite').click();$('quickPlan').click();$('quickFavorite').click();
  check(quickRead()[0].farm&&!quickRead()[0].favorite&&quickRead(QUICK_RECENT).length===1,'independent quick toggles');
  check($('quickBox').scrollWidth<=$('quickBox').clientWidth+1,'quick width');
  const popped=new Promise(resolve=>window.addEventListener('popstate',resolve,{once:true}));
  history.back();await popped;
  check(!$('quickBox').open,'back closes search');
  const slotRoot=document.createElement('div');slotRoot.id='myBisSlots';document.body.append(slotRoot);
  myBisDraft.slots.back={id:'item:123'};
  const testItem=document.createElement('button');testItem.dataset.itemId='item:647';document.body.append(testItem);
  testItem.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true}));
  await tick();
  const applied=new Promise(resolve=>window.addEventListener('popstate',resolve,{once:true}));
  $('quickApply').click();await applied;await tick();
  check(quickView==='myBisView'&&changedDraft&&myBisDraft.slots.head.id==='item:647'&&myBisDraft.slots.back.id==='item:123','right-click updates only compatible slot');
  check(!mem.has('wowForeverBis.myBisLists.v1'),'draft not persisted');
  const farmHost=document.createElement('details');farmHost.id='quickFarm';farmHost.open=true;document.body.append(farmHost);
  normalizedModel.items[0].tooltip={sources:[{kind:'drop',zone:'Hyjal Summit',name:'Boss A'},{kind:'drop',zone:'Dire Maul',name:'Boss B'}]};
  quickFarmRender();
  const routeEl=selector=>farmHost.querySelector(selector);
  check(farmHost.querySelectorAll('.quick-row').length===2&&routeEl('small').textContent.startsWith('1 / 1'),'two paths count once');
  routeEl('[data-category=raid]').click();
  check(routeEl('[data-route]').textContent.includes('Boss A')&&!routeEl('[data-route]').textContent.includes('Boss B'),'raid only');
  routeEl('[data-star]').click();check(routeEl('[data-copy]').disabled,'no favorites');
  routeEl('[data-reset]').click();routeEl('input').value='maul helm';routeEl('input').oninput();
  check(routeEl('[data-route]').textContent.includes('Boss B')&&farmHost.querySelectorAll('.quick-row').length===1,'combined source search');
  check(farmHost.scrollWidth<=farmHost.clientWidth+1,'farm route width');
  accountUser=null;quickFarmRender();check(farmHost.hidden&&!farmHost.textContent,'clear guest route');
  document.body.dataset.result='pass';
 }catch(e){document.body.dataset.result=String(e)}
})();
"""
chrome = shutil.which("google-chrome") or shutil.which("chromium")
with tempfile.TemporaryDirectory() as tmp:
    page = Path(tmp) / "raid.html"
    page.write_text('<!doctype html><meta charset="utf-8"><style>'+css+'</style><body>'+markup+
                    '<script>'+esc+fixture+logic+checks+'</script></body>',encoding="utf-8")
    for width in (380, 768, 1280):
        run = subprocess.run([chrome, "--headless", "--disable-gpu", "--no-sandbox",
                              f"--user-data-dir={tmp}/profile{width}", f"--window-size={width},950",
                              "--virtual-time-budget=10000", "--dump-dom", page.as_uri()],
                             capture_output=True, text=True, timeout=30)
        if '<body data-result="pass">' not in run.stdout:
            raise RuntimeError(str(width)+" "+run.stdout.partition("<body")[2][:120]+run.stderr[-240:])
        print("Raid Manager checks passed",width)
