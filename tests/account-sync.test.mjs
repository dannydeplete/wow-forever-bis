import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

// Test the exact inline implementation without booting auth/network/browser APIs.
const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
function extract(start, end) {
  const a = html.indexOf(start), b = html.indexOf(end, a);
  assert.ok(a >= 0 && b > a, `missing source: ${start}`);
  return html.slice(a, b);
}
const plan = runInNewContext(extract("function cloudPlan(", "async function cloudRun(") + "\ncloudPlan");
const validate = runInNewContext(
  extract("const cloudKeys=", "function cloudStatus(") +
  "\n" + extract("function cloudValidate(", "async function cloudSnapshot(") + "\ncloudValidate",
  { TextEncoder },
);

test("cloud decision matrix does not silently overwrite independent changes", () => {
  const cases = [
    [true, "a", null, undefined, null, "first"],
    [false, "a", null, undefined, { revision: "r1", hash: "a" }, "conflict"],
    [false, "a", "a", "r1", null, "equal"],
    [true, "empty", "b", "r1", null, "pull"],
    [false, "a", "b", "r1", null, "conflict"],
    [false, "b", "a", "r1", { revision: "r1", hash: "a" }, "push"],
    [false, "a", "b", "r2", { revision: "r1", hash: "a" }, "pull"],
    [false, "c", "b", "r2", { revision: "r1", hash: "a" }, "conflict"],
    [false, "c", "b", "r1", { revision: "r1", hash: "a" }, "conflict"],
    [false, "a", "b", "r1", { revision: "r1", hash: "a" }, "pull"],
  ];
  for (const [empty, local, remote, revision, meta, expected] of cases)
    assert.equal(plan(empty, local, remote, revision, meta), expected);
});
const payload = (storage = {}, characters = []) => ({ version: 1, storage, characters });
test("cloud payload accepts only recognized personal settings", () => {
  const good = payload({"wowForeverBis.myBisLists.v1":"[]","wowForeverBis.farmOwned.v1:profile":"{}"});
  assert.equal(validate(good), good);
  assert.throws(() => validate(payload({ "unrelated": "secret" })), /Ungültige Cloud/);
  assert.throws(() => validate(payload({ "wowForeverBis.myBisLists.v1": [] })), /Ungültige Cloud/);
});
test("cloud payload rejects malformed and duplicate character records", () => {
  assert.throws(() => validate(payload({}, [{key:"a", name:"A"},{key:"a", name:"A"}])), /Ungültige Charakter/);
  assert.throws(() => validate(payload({}, [{key:"a"}])), /Ungültige Charakter/);
  assert.throws(() => validate(payload({}, Array.from({length:21},(_,i)=>({key:String(i), name:"A"})))), /Unbekanntes Cloud/);
  assert.throws(() => validate({ ...payload(), version:2 }), /Unbekanntes Cloud/);
});

const merge = runInNewContext(
  extract("const cloudKeys=", "function cloudStatus(") +
  "\n" + extract("function cloudValidate(", "async function cloudSnapshot(") +
  "\n" + extract("function cloudCanonical(", "async function cloudHash(") +
  "\n" + extract("const cloudMergeListKeys=", "async function cloudLegacy(") + "\ncloudMergeAdditive",
  { TextEncoder },
);
const bisKey="wowForeverBis.myBisLists.v1", gearKey="wowForeverBis.gearProgress.v1";
const json = JSON.stringify;
const data = (id,name=id)=>({id,name,specId:"test",trackId:"damage",faction:"Horde",slots:{},ownedItemIds:[]});
const char = (key,name=key)=>({key,name});
test("additive import preserves existing list records, joins new IDs and distinct characters",()=>{
  const local=payload({[bisKey]:json([data("a")]),[gearKey]:json([data("g")])},[char("a")]);
  const legacy=payload({[bisKey]:json([data("a"),data("b")]),"wowForeverBis.farmOwned.v1:profile":"{}"},[char("b")]);
  const before=json(local),old=json(legacy),result=merge(local,legacy);
  assert.equal(result.added,3);
  assert.equal(result.payload.storage[gearKey],local.storage[gearKey]);
  assert.deepEqual(JSON.parse(result.payload.storage[bisKey]),[data("a"),data("b")]);
  assert.deepEqual(JSON.parse(json(result.payload.characters)),[char("a"),char("b")]);
  assert.equal(json(local),before);assert.equal(json(legacy),old);
});
test("additive import refuses differing records and opaque settings without returning a partial payload",()=>{
 const local=payload({[bisKey]:json([data("a")]),"wowForeverBis.armoryOverlay.v1":"one"},[char("a")]);
 const incoming=payload({[bisKey]:json([data("a","changed"),data("b")]),"wowForeverBis.armoryOverlay.v1":"two"},[char("a","changed")]);
 const result=merge(local,incoming);
 assert.equal(result.payload,null);assert.equal(result.conflicts.length,3);assert.equal(result.added,0);
});
test("additive import refuses malformed and duplicate ID lists",()=>{
 for(const bad of ["oops",json({id:"a"}),json([data("a"),data("a")]),json([{name:"a"}]),json([{id:"a", name:"a"}])]){
  assert.equal(merge(payload(),payload({[bisKey]:bad})).payload,null);
  assert.equal(merge(payload({[bisKey]:bad}),payload({[bisKey]:bad})).payload,null);
 }
});
test("additive import is idempotent and keeps initial list order",()=>{
 const local=payload({[bisKey]:json([data("a"),data("b")])},[char("a")]);
 const result=merge(local,payload({[bisKey]:json([data("b"),data("a")])},[char("a")]));
 assert.equal(result.added,0);assert.equal(result.payload.storage[bisKey],local.storage[bisKey]);
});
test("additive import rejects merged snapshots above the character and payload limits",()=>{
 const a=Array.from({length:11},(_,i)=>char("a"+i)),b=Array.from({length:10},(_,i)=>char("b"+i));
 assert.throws(()=>merge(payload({},a),payload({},b)),/Unbekanntes Cloud/);
 const large="x".repeat(2000000);
 assert.throws(()=>merge(payload({"wowForeverBis.farmOwned.v1:a":large}),payload({"wowForeverBis.farmOwned.v1:b":large})),/zu groß/);
});

test("legacy import never writes when a conflict is detected or confirmation is declined",async()=>{
 const source=extract("async function cloudLegacy(){","async function cloudExport(){");
 const local=payload({[bisKey]:json([data("a")])});
 let incoming=payload({[bisKey]:json([data("a","different")])});
 let writes=0,confirmations=0,status="";
 const context={cloudBusy:false,accountUser:{},cloudAppReady:true,myBisDirty:false,accountProfileHasDraft:()=>false,
  cloudClearReview:()=>{},cloudSetBusy:()=>{},cloudSnapshot:async(legacy=false)=>legacy?incoming:local,
  cloudEmpty:()=>false,cloudMergeAdditive:merge,cloudStatus:s=>{status=s;},
  window:{confirm:()=>{confirmations++;return false;}},
  cloudHash:async x=>json(x),cloudReplaceLocal:async()=>{writes++;},
  location:{reload:()=>{throw Error("unexpected reload");}}};
 const run=runInNewContext(source+"\ncloudLegacy",context);
 await run();
 assert.match(status,/Import gestoppt/);assert.equal(writes,0);assert.equal(confirmations,0);
 incoming=payload({[bisKey]:json([data("b")])});
 await run();assert.equal(writes,0);assert.equal(confirmations,1);
});
test("legacy import aborts if local data changes while confirmation is open",async()=>{
 const source=extract("async function cloudLegacy(){","async function cloudExport(){");
 let local=payload({[bisKey]:json([data("a")])});
 const incoming=payload({[bisKey]:json([data("b")])});
 let writes=0,status="";
 const run=runInNewContext(source+"\ncloudLegacy",{
  cloudBusy:false,accountUser:{},cloudAppReady:true,myBisDirty:false,accountProfileHasDraft:()=>false,
  cloudClearReview:()=>{},cloudSetBusy:()=>{},cloudSnapshot:async(legacy=false)=>legacy?incoming:local,
  cloudEmpty:()=>false,cloudMergeAdditive:merge,cloudStatus:s=>{status=s;},
  window:{confirm:()=>{local=payload({[bisKey]:json([data("new")])});return true;}},
  cloudHash:async x=>json(x),cloudReplaceLocal:async()=>{writes++;},
  location:{reload:()=>{throw Error("unexpected reload");}}
 });
 await run();assert.equal(writes,0);assert.match(status,/Lokale Daten wurden inzwischen geändert/);
});

test("replacement aborts after backup if local data changed during backup",async()=>{
 const source=extract("async function cloudReplaceLocal(","async function cloudGet(");
 const previous=payload({[bisKey]:json([data("a")])});
 const next=payload({[bisKey]:json([data("a"),data("b")])});
 let local=previous,backups=0,writes=0;
 const replace=runInNewContext(source+"\ncloudReplaceLocal",{
  cloudValidate:validate,cloudBackup:async()=>{backups++;local=payload({[bisKey]:json([data("new")])});},
  cloudHash:async x=>json(x),cloudSnapshot:async()=>local,
  cloudAppReady:true,myBisDirty:false,accountProfileHasDraft:()=>false,
  localStorage:{setItem:()=>writes++,removeItem:()=>writes++},cloudWriteDb:async()=>writes++
 });
 await assert.rejects(replace(next,previous),/während der Sicherung geändert/);
 assert.equal(backups,1);assert.equal(writes,0);
});

const threeWay=runInNewContext(
 extract("const cloudKeys=", "function cloudStatus(")+"\n"+
 extract("function cloudValidate(", "async function cloudSnapshot(")+"\n"+
 extract("function cloudCanonical(", "async function cloudHash(")+"\n"+
 extract("const cloudMergeListKeys=", "async function cloudLegacy(")+"\ncloudMergeThreeWay",{TextEncoder}
);
const parsed=r=>JSON.parse(json(r));
const lists=rows=>payload({[bisKey]:json(rows)});
test("three-way merge combines independent record changes, additions and deletions",()=>{
 const base=lists([data("a"),data("b"),data("c")]);
 const local=lists([data("a","local"),data("b"),data("d")]);
 const remote=lists([data("a"),data("b","cloud"),data("c"),data("e")]);
 const original=[base,local,remote].map(json),out=threeWay(base,local,remote);
 assert.equal(out.unresolved,0);assert.equal(out.conflicts.length,0);
 assert.deepEqual(JSON.parse(out.payload.storage[bisKey]),[data("a","local"),data("b","cloud"),data("d"),data("e")]);
 assert.deepEqual([base,local,remote].map(json),original);
});
test("three-way merge requires independent explicit choices for edit-edit and edit-delete",()=>{
 const base=lists([data("a"),data("b")]),local=lists([data("a","local")]),remote=lists([data("a","cloud"),data("b","cloud")]);
 const preview=threeWay(base,local,remote);
 assert.equal(preview.payload,null);assert.equal(preview.unresolved,2);
 const [a,b]=preview.conflicts;assert.equal(b.local,undefined);
 const partial=threeWay(base,local,remote,new Map([[a.token,"local"]]));
 assert.equal(partial.payload,null);assert.equal(partial.unresolved,1);
 const result=threeWay(base,local,remote,new Map([[a.token,"remote"],[b.token,"local"]]));
 assert.equal(result.unresolved,0);assert.deepEqual(JSON.parse(result.payload.storage[bisKey]),[data("a","cloud")]);
});
test("three-way merge handles distinct characters and opaque setting deletion",()=>{
 const key="wowForeverBis.farmOwned.v1:p";
 const base=payload({[key]:"{}"},[char("a"),char("b")]);
 const local=payload({},[char("a","renamed"),char("b")]);
 const remote=payload({[key]:"{}"},[char("a"),char("b","remote"),char("c")]);
 const out=threeWay(base,local,remote);
 assert.equal(out.unresolved,0);assert.equal(Object.hasOwn(out.payload.storage,key),false);
 assert.deepEqual(parsed(out.payload.characters),[char("a","renamed"),char("b","remote"),char("c")]);
});
test("three-way merge does not resurrect deletions and treats simultaneous same edits as equal",()=>{
 const base=payload({},[char("a"),char("b")]),local=payload({},[char("b","same")]),remote=payload({},[char("b","same")]);
 const out=threeWay(base,local,remote);
 assert.deepEqual(parsed(out.payload.characters),[char("b","same")]);
 assert.equal(out.conflicts.length,0);
});
test("three-way merge treats unrecognized list shapes as whole-setting conflicts",()=>{
 const base=lists([data("a")]),local=payload({[bisKey]:"not-json"}),remote=lists([data("b")]);
 const out=threeWay(base,local,remote);
 assert.equal(out.payload,null);assert.equal(out.unresolved,1);
 const resolved=threeWay(base,local,remote,new Map([[out.conflicts[0].token,"remote"]]));
 assert.equal(resolved.payload.storage[bisKey],remote.storage[bisKey]);
});
test("three-way merge honors character and payload limits rather than truncating",()=>{
 const a=Array.from({length:11},(_,i)=>char("a"+i)),b=Array.from({length:10},(_,i)=>char("b"+i));
 assert.throws(()=>threeWay(payload(),payload({},a),payload({},b)),/Unbekanntes Cloud/);
 const large="z".repeat(2000000);
 assert.throws(()=>threeWay(payload(),payload({"wowForeverBis.farmOwned.v1:a":large}),payload({"wowForeverBis.farmOwned.v1:b":large})),/zu groß/);
});
test("merge base must match both saved revision and verified hash",async()=>{
 const source=extract("async function cloudGetBase(","function cloudOpenDb(");
 const p=payload({},[char("a")]);let row={kind:"sync-base",revision:"r1",hash:json(p),payload:p};
 const getBase=runInNewContext(source+"\ncloudGetBase",{
  cloudReadDb:async()=>[row],cloudBackupDb:"test",cloudValidate:validate,cloudHash:async x=>json(x)
 });
 assert.equal(await getBase({revision:"r1",hash:json(p)}),p);
 assert.equal(await getBase({revision:"r2",hash:json(p)}),null);
 row={...row,payload:payload({},[char("b")])};
 assert.equal(await getBase({revision:"r1",hash:json(p)}),null);
});
function applyHarness({confirm=true,stale=false,failPush=false,failLocal=false,changeDuringBackup=false}={}){
 const base=payload(),local=payload({},[char("a")]),remote=payload({},[char("b")]),meta={revision:"r0",hash:json(base)};
 let current=local,events=[],status="";
 const review={base,local,remote:{revision:"r1",payload:remote},meta,localHash:json(local),remoteHash:json(remote),selects:new Map()};
 const run=runInNewContext(extract("async function cloudMergeApply(","async function cloudLegacy(")+"\ncloudMergeApply",{
  cloudBusy:false,accountUser:{},accountClient:{},accountReloading:false,cloudReview:review,
  cloudMergeThreeWay:threeWay,cloudSetBusy:()=>{},cloudAppReady:true,myBisDirty:false,accountProfileHasDraft:()=>false,
  window:{confirm:()=>confirm},cloudMeta:()=>meta,
  cloudGet:async()=>({revision:stale?"r2":"r1",payload:remote}),
  cloudHash:async x=>json(x),cloudSnapshot:async()=>current,
  cloudBackup:async(kind)=>{events.push(kind);if(changeDuringBackup)current=payload({},[char("changed")]);},
  cloudPush:async()=>{events.push("push");if(failPush)throw Error("CAS rejected");return {revision:"r2"};},
  cloudReplaceLocal:async()=>{events.push("replace");if(failLocal)throw Error("local changed");},
  cloudSetMeta:async()=>events.push("meta"),cloudClearReview:()=>{},cloudStatus:s=>{status=s;},
  location:{reload:()=>events.push("reload")}
 });
 return {run,events,status:()=>status};
}
test("merge confirmation and stale review do not write data",async()=>{
 for(const config of [{confirm:false},{stale:true}]){
  const h=applyHarness(config);await h.run();assert.deepEqual(h.events,[]);
 }
});
test("merge saves both backups before CAS, then applies locally and records base",async()=>{
 const h=applyHarness();await h.run();
 assert.deepEqual(h.events,["local-before-merge","cloud-before-merge","push","replace","meta","reload"]);
});
test("merge CAS rejection leaves local data unchanged; late local failure is reported",async()=>{
 const h=applyHarness({failPush:true});await h.run();assert.deepEqual(h.events,["local-before-merge","cloud-before-merge","push"]);assert.match(h.status(),/CAS rejected/);
 const late=applyHarness({failLocal:true});await late.run();assert.deepEqual(late.events,["local-before-merge","cloud-before-merge","push","replace"]);assert.match(late.status(),/Cloud wurde zusammengeführt/);
});
test("merge stops before CAS when local data changes during backups",async()=>{
 const h=applyHarness({changeDuringBackup:true});await h.run();assert.deepEqual(h.events,["local-before-merge","cloud-before-merge"]);assert.match(h.status(),/während der Sicherung geändert/);
});

test("conflict review renders explicit unselected choices and labels deletions",()=>{
 class Element{
  constructor(tag){this.tagName=tag;this.children=[];this.hidden=true;this.value="";}
  append(...els){this.children.push(...els);}
  replaceChildren(...els){this.children=els;}
 }
 const nodes=new Map();
 const get=id=>{if(!nodes.has(id))nodes.set(id,new Element(id));return nodes.get(id);};
 const render=runInNewContext(extract("function cloudRenderReview(","async function cloudMergePreview(")+"\ncloudRenderReview",{
  accountGet:get,document:{createElement:tag=>new Element(tag)}
 });
 const review={};
 const result=threeWay(payload({},[char("a"),char("b")]),payload({},[char("a","local")]),payload({},[char("a","remote"),char("b","remote")]));
 render(review,result);
 assert.equal(get("cloudMergeReview").hidden,false);
 assert.equal(review.selects.size,2);
 for(const select of review.selects.values())assert.equal(select.children[0].value,"");
 assert.equal([...review.selects.values()][1].children[1].textContent,"Lokal (gelöscht)");
 assert.match(get("cloudMergeSummary").textContent,/2 Konflikte/);
});
test("preview without verified base never reads or writes cloud data",async()=>{
 let status="",calls=0;
 const run=runInNewContext(extract("async function cloudMergePreview(","async function cloudMergeApply(")+"\ncloudMergePreview",{
  cloudBusy:false,accountUser:{},accountClient:{},accountReloading:false,cloudClearReview:()=>{},cloudSetBusy:()=>{},
  cloudAppReady:true,myBisDirty:false,accountProfileHasDraft:()=>false,cloudMeta:()=>null,cloudGetBase:async()=>null,
  cloudSnapshot:async()=>{calls++;},cloudGet:async()=>{calls++;},cloudStatus:s=>{status=s;}
 });
 await run();assert.equal(calls,0);assert.match(status,/Keine verifizierte gemeinsame Basis/);
});

const profileFns=runInNewContext(extract("const cloudKeys=","function cloudStatus(")+"\n({decode:playerProfileDecode,role:playerProfileRole,sort:playerProfileSort,choose:playerProfileDefault,update:playerProfileUpdate})");
const profileKey="wowForeverBis.playerProfile.v1";
const profile=(displayName="",mainKey="")=>({version:1,displayName,mainKey});
const roster=[{key:"us:b",name:"B"},{key:"eu:a",name:"A"},{key:"eu:c",name:"C"}];
test("missing profile is empty and read does not invent a main",()=>{
 assert.deepEqual(JSON.parse(json(profileFns.decode(null))),profile());
 assert.equal(profileFns.role(profile(),roster,"eu:a"),"");
 assert.equal(profileFns.choose(profile(),roster),"us:b");
});
test("profile normalizes display name and designates exactly one existing main",()=>{
 const p=profileFns.update(null,"  Danny Deplete  ","eu:a",roster);
 assert.deepEqual(JSON.parse(json(p)),profile("Danny Deplete","eu:a"));
 assert.equal(profileFns.role(p,roster,"eu:a"),"Main");assert.equal(profileFns.role(p,roster,"us:b"),"Twink");
 assert.equal(profileFns.choose(p,roster),"eu:a");
 assert.deepEqual(Array.from(profileFns.sort(p,roster),c=>c.key),["eu:a","us:b","eu:c"]);
 assert.deepEqual(roster.map(c=>c.key),["us:b","eu:a","eu:c"]);
 const replaced=profileFns.update(json(p),p.displayName,"eu:c",roster);
 assert.equal(profileFns.role(replaced,roster,"eu:a"),"Twink");assert.equal(profileFns.role(replaced,roster,"eu:c"),"Main");
});
test("missing main never silently promotes a twink and can be explicitly cleared",()=>{
 const stale=profile("Danny","eu:missing");
 assert.equal(profileFns.role(stale,roster,"eu:a"),"");
 assert.equal(profileFns.choose(stale,roster),roster[0].key);
 assert.deepEqual(JSON.parse(json(profileFns.update(json(stale),"New name","eu:missing",roster))),profile("New name","eu:missing"));
 assert.deepEqual(JSON.parse(json(profileFns.update(json(stale),"Danny","",roster))),profile("Danny",""));
 assert.throws(()=>profileFns.update(null,"Danny","eu:missing",roster),/nicht mehr verfügbar/);
});
test("profile validation rejects malformed, extra, or overlong data without accepting role fields",()=>{
 for(const bad of ["null","{}",'{"version":2,"displayName":"","mainKey":""}',json({...profile(),role:"owner"}),json(profile("x".repeat(49))),json(profile("x\ny")),json(profile(" leading")),json(profile("", "a".repeat(321)))]){
  assert.throws(()=>profileFns.decode(bad),/Ungültiges persönliches Profil/);
  assert.throws(()=>validate(payload({[profileKey]:bad})),/Ungültiges persönliches Profil/);
 }
 assert.throws(()=>profileFns.decode("invalid"));
 const p=payload({[profileKey]:json(profile("Danny","eu:a"))});
 assert.equal(validate(p),p);
});
test("profile is included in snapshot conflict protection",()=>{
 const base=payload({[profileKey]:json(profile("Name","eu:a"))});
 const local=payload({[profileKey]:json(profile("Changed","eu:a"))});
 const remote=payload({[profileKey]:json(profile("Name","eu:c"))});
 const preview=threeWay(base,local,remote);
 assert.equal(preview.payload,null);assert.equal(preview.conflicts[0].label,"Persönliches Profil");
 const merged=threeWay(base,local,remote,new Map([[preview.conflicts[0].token,"remote"]]));
 assert.equal(merged.payload.storage[profileKey],remote.storage[profileKey]);
});
test("profile save respects account scope, invalid input and stale form data",()=>{
 let raw=null,writes=0;
 const ctx={accountUser:{},playerProfileReady:true,cloudBusy:false,accountReloading:false,PLAYER_PROFILE_KEY:profileKey,
  accountStorage:{getItem:k=>{assert.equal(k,profileKey);return raw;},setItem:(k,v)=>{assert.equal(k,profileKey);raw=v;writes++;},removeItem:k=>{assert.equal(k,profileKey);raw=null;writes++;}},
  armoryProfilesCache:roster,playerProfileUpdate:profileFns.update,playerProfileDecode:profileFns.decode};
 const commit=runInNewContext(extract("function playerProfileCommit(","function playerProfileRefreshViews(")+"\nplayerProfileCommit",ctx);
 assert.equal(commit("","",null),false);assert.equal(writes,0);
 assert.equal(commit("Danny","eu:a",null),true);assert.equal(writes,1);
 const first=raw;assert.throws(()=>commit("stale","eu:c",null),/inzwischen geändert/);assert.equal(raw,first);
 assert.throws(()=>commit("Bad","eu:missing",raw),/nicht mehr verfügbar/);assert.equal(writes,1);
 ctx.cloudBusy=true;assert.throws(()=>commit("Danny","eu:c",raw),/Bitte warte/);
 ctx.cloudBusy=false;ctx.accountUser=null;assert.throws(()=>commit("Danny","eu:c",raw),/Bitte warte/);
 ctx.accountUser={};assert.equal(commit("","",raw),true);assert.equal(raw,null);assert.equal(writes,2);
});
test("profile editor uses safe text options and retains missing main reference",()=>{
 const nodes=new Map();
 class Element{constructor(){this.children=[];this.value="";this.disabled=false;this.dataset={};}replaceChildren(...els){this.children=els;}append(...els){this.children.push(...els);}}
 const get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
 const state={raw:json(profile("<Name>","eu:missing")),value:profile("<Name>","eu:missing"),error:false};
 const render=runInNewContext(extract("function playerProfileRender(","function playerProfileCommit(")+"\nplayerProfileRender",{
  playerProfileRead:()=>state,accountGet:get,playerProfileDraftRaw:null,Option:function(label,value){this.label=label;this.value=value;},
  playerProfileSort:profileFns.sort,armoryProfilesCache:roster,accountUser:{},playerProfileReady:true,playerProfileLoadFailed:false,cloudBusy:false,playerProfileMessage:()=>{}
 });
 render();assert.equal(get("playerDisplayName").value,"<Name>");assert.equal(get("playerMainSelect").value,"eu:missing");assert.equal(get("playerMainSelect").children.at(-1).label,"Bisheriger Main (nicht verfügbar)");
});

test("character list pins Main and labels Twinks with escaped markup",()=>{
 const host={},count={};
 const roster=[{key:"us:b",name:"B <test>",region:"us",level:60,className:"Mage"},{key:"eu:a",name:"A",region:"eu",level:60,className:"Priest"}];
 const p=profile("Name","eu:a");
 const escape=v=>String(v).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
 const render=runInNewContext(extract("function armoryRenderCharacterList(","function armoryClassForProfile(")+"\narmoryRenderCharacterList",{
  $:id=>id==="armoryCharacterList"?host:count,armoryProfilesCache:roster,armoryActiveProfileKey:"us:b",ARMORY_MAX_PROFILES:20,
  playerProfileRead:()=>({value:p,error:false}),playerProfileSort:profileFns.sort,playerProfileRole:profileFns.role,esc:escape
 });
 render();assert.equal(count.textContent,"2 / 20");assert.ok(host.innerHTML.indexOf('data-armory-select="eu:a"')<host.innerHTML.indexOf('data-armory-select="us:b"'));
 assert.match(host.innerHTML,/aria-pressed="true" aria-label="Main-Zuordnung entfernen"/);assert.match(host.innerHTML,/Twink/);
 assert.match(host.innerHTML,/B &lt;test&gt;/);assert.ok(!host.innerHTML.includes("B <test>"));
 assert.equal(profileFns.role(p,roster,"unknown"),"");
});
test("cloud replacement protects an unsaved profile draft",async()=>{
 const source=extract("async function cloudReplaceLocal(","async function cloudGet("),previous=payload(),next=payload({[profileKey]:json(profile("New",""))});
 let writes=0,backups=0;
 const replace=runInNewContext(source+"\ncloudReplaceLocal",{
  cloudValidate:validate,cloudBackup:async()=>backups++,cloudHash:async x=>json(x),cloudSnapshot:async()=>previous,
  cloudAppReady:true,myBisDirty:false,accountProfileHasDraft:()=>true,
  localStorage:{setItem:()=>writes++,removeItem:()=>writes++},cloudWriteDb:async()=>writes++
 });
 await assert.rejects(replace(next,previous),/ungespeicherte Profil- oder BiS-Änderungen/);
 assert.equal(backups,1);assert.equal(writes,0);
});

 
function roleHarness({role="owner",user="account-a",error=null,read=null}={}){
 const nodes=new Map();
 const node=id=>{if(!nodes.has(id))nodes.set(id,{textContent:"",hidden:false,disabled:false,inert:false,clears:0,replaceChildren(){this.clears++;}});return nodes.get(id);};
 const admin=[node("adminView"),node("adminLink")];
 let authCalls=0,roleCalls=0,queryId=null,lost=0;
 const accountClient={auth:{getUser:async()=>{authCalls++;return {data:{user:{id:user}},error};}},from(table){
  assert.equal(table,"admin_roles");return {select(field){assert.equal(field,"role");return {eq(key,id){assert.equal(key,"user_id");queryId=id;return {maybeSingle(){roleCalls++;return read?read():Promise.resolve({data:role?{role}:null,error:null});}};}};}};
 }};
 const api=runInNewContext(`
 let accountUser={id:"account-a"},accountReady=true,accountReloading=false,accountRole="owner",accountRoleCheckFailed=false;
 let accountRoleEpoch=0,accountRolePending=null,accountRoleCheckedAt=null,accountRoleSessionInvalid=false,accountRoleLost=onLost,accountOwnerRoleChanged=()=>{};
 `+extract("function accountIsAdmin()", "let accountNotice=")+`
 ({refresh:accountRefreshRole,invalidate:accountInvalidateRole,isAdmin:accountIsAdmin,
   state:()=>({role:accountRole,failed:accountRoleCheckFailed,pending:!!accountRolePending,checked:accountRoleCheckedAt}),label:accountRoleLabel})
 `,{accountClient,accountDeadline:p=>p,accountGet:node,document:{querySelectorAll:()=>admin,querySelector:()=>({close:()=>node('feedback').hidden=true})},onLost:()=>lost++});
 return {api,node,admin,calls:()=>({authCalls,roleCalls,queryId,lost})};
}
test("admin role recheck verifies Auth user and scoped database row, then publishes role",async()=>{
 const h=roleHarness({role:"admin"});
 assert.equal(await h.api.refresh(),true);
 assert.equal(h.api.state().role,"admin");assert.ok(h.api.state().checked);
 assert.equal(h.node("accountStatus").textContent,"Admin");
 assert.equal(h.admin.every(n=>!n.hidden),true);
 assert.deepEqual(h.calls(),{authCalls:1,roleCalls:1,queryId:"account-a",lost:0});
});
test("feedback inbox closes on loss of privileges",async()=>{
 const h=roleHarness({role:null});
 await h.api.refresh();assert.equal(h.node("feedback").hidden,true);
});
test("role revocation clears admin UI and falls back without changing account data",async()=>{
 for(const role of [null,"unknown","user"]){
  const h=roleHarness({role});assert.equal(await h.api.refresh(),false);
  assert.equal(h.api.isAdmin(),false);assert.equal(h.api.state().failed,false);
  assert.ok(h.admin.every(n=>n.hidden));assert.equal(h.node("adminContent").clears,1);assert.equal(h.calls().lost,1);
 }
});
test("role check fails closed on wrong Auth user, auth error or role query error",async()=>{
 for(const config of [{user:"account-b"},{error:new Error("auth")},{read:()=>Promise.resolve({error:new Error("role")})}]){
  const h=roleHarness(config);assert.equal(await h.api.refresh(),false);
  assert.equal(h.api.state().failed,true);assert.equal(h.api.isAdmin(),false);
  assert.ok(h.admin.every(n=>n.hidden));
  if(!config.read)assert.equal(h.calls().roleCalls,0);
 }
});
test("concurrent role refreshes coalesce and a stale result cannot restore invalidated admin privileges",async()=>{
 let resolve,started;
 const waiting=new Promise(r=>started=r);
 const h=roleHarness({read:()=>{started();return new Promise(r=>resolve=r);}});
 const a=h.api.refresh(),b=h.api.refresh();assert.equal(a,b);
 await waiting;assert.equal(h.node("adminContent").inert,true);
 h.api.invalidate();resolve({data:{role:"owner"},error:null});
 assert.equal(await a,false);assert.equal(h.api.isAdmin(),false);assert.equal(h.api.state().role,null);
 assert.equal(h.node("adminContent").inert,false);assert.equal(await h.api.refresh(),false);
 assert.equal(h.calls().roleCalls,1);assert.ok(h.admin.every(n=>n.hidden));
});
test("transient role failure can be rechecked without page reload",async()=>{
 let count=0;const h=roleHarness({read:()=>Promise.resolve(++count===1?{error:new Error("offline")}:{data:{role:"owner"}})});
 assert.equal(await h.api.refresh(),false);assert.equal(await h.api.refresh(),true);
 assert.equal(h.api.state().failed,false);assert.equal(h.node("accountStatus").textContent,"Owner");
 assert.equal(h.node("accountRoleRefresh").disabled,false);
});

const directoryId=n=>"00000000-0000-4000-8000-"+String(n).padStart(12,"0");
const directoryRow=(n,overrides={})=>({account_id:directoryId(n),email_hint:"f***@example.invalid",account_role:"user",registered_at:"2026-12-29T00:00:00Z",email_confirmed:true,...overrides});
function directoryHarness(rpc,confirmChange=()=>true){
 const nodes=new Map(),calls=[];
 const node=id=>{if(!nodes.has(id))nodes.set(id,{textContent:"",innerHTML:"",hidden:false,disabled:false,replaceChildren(){this.innerHTML="";},classList:{contains:()=>true}});return nodes.get(id);};
 const accountClient={rpc:(name,args)=>{calls.push({name,args});return rpc(args,name);}};
 const escape=v=>String(v).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
 const api=runInNewContext(`
 let accountUser={id:"current-user"},accountRole="owner",accountRolePending=null;
 const accountIsAdmin=()=>["owner","admin"].includes(accountRole);
 `+extract("const ownerDirectoryPageSize=", "accountOwnerRoleChanged=ownerDirectoryReset;")+`
 ({load:ownerDirectoryLoad,reset:ownerDirectoryReset,decode:ownerDirectoryDecode,change:ownerDirectoryChangeRole,history:ownerHistoryLoad,decodeHistory:ownerHistoryDecode,role:r=>{accountRole=r;ownerDirectoryReset();},pending:()=>{accountRolePending=true;ownerDirectoryReset();}})
 `,{$:node,accountClient,accountDeadline:p=>p,esc:escape,confirm:confirmChange});
 return {api,node,calls};
}
test("owner directory loads bounded pages and escapes email hints",async()=>{
 const h=directoryHarness(async({p_after})=>({data:p_after?[directoryRow(26)]:Array.from({length:26},(_,i)=>directoryRow(i+1,i===0?{email_hint:"<x>***@example.invalid"}:{}))}));
 h.api.reset();assert.equal(h.node("ownerDirectory").hidden,false);
 await h.api.load("first");assert.equal(h.calls[0].name,"owner_account_directory");assert.equal(h.calls[0].args.p_limit,26);
 assert.match(h.node("ownerDirectoryRows").innerHTML,/&lt;x&gt;/);assert.doesNotMatch(h.node("ownerDirectoryRows").innerHTML,/<x>/);
 assert.doesNotMatch(h.node("ownerDirectoryRows").innerHTML,new RegExp(directoryId(26)));
 assert.equal(h.node("ownerDirectoryNext").disabled,false);
 await h.api.load("next");assert.equal(h.calls[1].args.p_after,directoryId(25));
 assert.match(h.node("ownerDirectoryRows").innerHTML,new RegExp(directoryId(26)));assert.equal(h.node("ownerDirectoryNext").disabled,true);
 await h.api.load("prev");assert.equal(h.calls[2].args.p_after,null);
});
test("owner directory makes no request for admin, ordinary user or pending role check",async()=>{
 const h=directoryHarness(async()=>({data:[]}));
 for(const role of ["admin","user"]){h.api.role(role);await h.api.load("first");assert.equal(h.node("ownerDirectory").hidden,true);}
 h.api.role("owner");h.api.pending();await h.api.load("first");assert.equal(h.calls.length,0);
});
test("owner directory discards a late response on role change and clears visible records",async()=>{
 let resolve;const h=directoryHarness(()=>new Promise(r=>resolve=r));
 const pending=h.api.load("first");h.api.role("admin");resolve({data:[directoryRow(1)]});
 await pending;assert.equal(h.node("ownerDirectory").hidden,true);assert.equal(h.node("ownerDirectoryRows").innerHTML,"");
});
test("owner directory clears on denied request and rejects malformed or unordered records",async()=>{
 let n=0;const h=directoryHarness(async()=>++n===1?{data:[directoryRow(1)]}:{error:{code:"42501"}});
 await h.api.load("first");assert.ok(h.node("ownerDirectoryRows").innerHTML.length);
 await h.api.load("first");assert.equal(h.node("ownerDirectoryRows").innerHTML,"");assert.match(h.node("ownerDirectoryStatus").textContent,/nicht verfügbar/);
 for(const rows of [[directoryRow(1,{account_role:"root"})],[directoryRow(2),directoryRow(1)],[directoryRow(1),directoryRow(1)],Array.from({length:27},(_,i)=>directoryRow(i+1))])assert.throws(()=>h.api.decode(rows,null),/Invalid directory/);
});

test("owner role changes require selected eligible account and explicit confirmation",async()=>{
 let asked=0;const rows=[directoryRow(1,{account_role:"owner"}),directoryRow(2,{email_confirmed:false}),directoryRow(3),directoryRow(4,{account_role:"admin"})]; 
 const h=directoryHarness(async()=>({data:rows}),()=>{asked++;return false;});
 await h.api.load("first");assert.doesNotMatch(h.node("ownerDirectoryRows").innerHTML,new RegExp('data-owner-role-target="'+directoryId(1)));
 assert.doesNotMatch(h.node("ownerDirectoryRows").innerHTML,new RegExp('data-owner-role-target="'+directoryId(2)));
 await h.api.change(directoryId(1));await h.api.change(directoryId(2));await h.api.change(directoryId(8));assert.equal(asked,0);
 await h.api.change(directoryId(3));assert.equal(asked,1);assert.equal(h.calls.length,1);
});
test("confirmed role update sends targeted expected-role RPC then refreshes list",async()=>{
 let role="user",message="";
 const h=directoryHarness(async(args,name)=>{if(name==="owner_set_account_role"){assert.equal(args.p_target,directoryId(1));assert.equal(args.p_expected_role,role);role=args.p_new_role;return {data:role};}return {data:[directoryRow(1,{account_role:role})]};},m=>{message=m;return true;});
 await h.api.load("first");await h.api.change(directoryId(1));assert.match(message,/zum Admin ernennen/);assert.ok(message.includes('\n'));
 assert.equal(role,"admin");assert.match(h.node("ownerRoleActionStatus").textContent,/geändert und protokolliert/);assert.match(h.node("ownerDirectoryRows").innerHTML,/Admin entziehen/);
 await h.api.change(directoryId(1));assert.equal(role,"user");assert.equal(h.calls.filter(c=>c.name==="owner_set_account_role").length,2);
});
test("uncertain mutation cannot retry automatically and displays explicit uncertainty",async()=>{
 const h=directoryHarness(async(args,name)=>{if(name==="owner_set_account_role")throw new Error("offline");return {data:[directoryRow(1)]};});
 await h.api.load("first");await h.api.change(directoryId(1));assert.match(h.node("ownerRoleActionStatus").textContent,/nicht sicher bestätigt/);
 assert.equal(h.calls.filter(c=>c.name==="owner_set_account_role").length,1);
});
test("role mutation result is discarded after owner access is lost",async()=>{
 let resolve;const h=directoryHarness((args,name)=>name==="owner_set_account_role"?new Promise(r=>resolve=r):Promise.resolve({data:[directoryRow(1)]}));
 await h.api.load("first");const pending=h.api.change(directoryId(1));h.api.role("admin");resolve({data:"admin"});await pending;
 assert.equal(h.node("ownerDirectoryRows").innerHTML,"");assert.equal(h.node("ownerRoleActionStatus").textContent,"");assert.equal(h.calls.length,2);
});
const auditRow=(n)=>({event_id:String(n),changed_at:"2026-12-29T12:00:00Z",actor_id:directoryId(1),target_id:directoryId(2),previous_role:"user",new_role:"admin"});
test("role history paginates descending and blocks unauthorized or malformed records",async()=>{
 const h=directoryHarness(async(args,name)=>({data:args.p_before?[auditRow(1)]:Array.from({length:26},(_,i)=>auditRow(26-i))}));
 await h.api.history();assert.equal(h.calls[0].name,"owner_role_history");assert.match(h.node("ownerHistoryRows").innerHTML,/Benutzer → Admin/);
 await h.api.history(true);assert.equal(h.calls[1].args.p_before,"2");assert.equal(h.node("ownerHistoryNext").disabled,true);
 assert.throws(()=>h.api.decodeHistory([auditRow(1),auditRow(2)],null),/Invalid audit/);
 h.api.role("admin");await h.api.history();assert.equal(h.calls.length,2);assert.equal(h.node("ownerHistoryRows").innerHTML,"");
});

const proposalRow=(n,overrides={})=>({proposal_id:String(n),item_id:"42",item_name:"Fixture Item",field:"armor",observed_value:12,proposed_value:14,source:"Fixture source",reason:"Fixture reason",submitted_by:directoryId(1),created_at:"2026-12-29T12:00:00Z",status:"pending",reviewed_by:null,reviewed_at:null,retired_by:null,retired_at:null,retirement_reason:null,...overrides});
function proposalHarness(rpc,{role="owner",confirmChange=()=>true,promptChange=()=>"Fixture retirement",meta={id:42,name:"Fixture Item",tooltip:{armor:12,stats:{STRENGTH:1}}}}={}){
 const nodes=new Map(),calls=[],copies=[];
 const node=id=>{if(!nodes.has(id))nodes.set(id,{textContent:"",innerHTML:"",hidden:false,disabled:false,value:id==="itemProposalFilter"?"pending":"",replaceChildren(){this.innerHTML="";},classList:{contains:()=>true}});return nodes.get(id);};
 const accountClient={rpc:(name,args)=>{calls.push({name,args});return rpc(name,args);}};
 const escape=v=>String(v).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
 const api=runInNewContext(`
 let accountUser={id:"current-user"},accountRole=initialRole,accountRolePending=null;
 const accountIsAdmin=()=>["owner","admin"].includes(accountRole);
 `+extract("const itemCorrectionSlots=", "accountOwnerRoleChanged=()=>{ownerDirectoryReset();itemProposalReset();};")+`
 ({payload:itemCorrectionPayload,load:itemProposalLoad,submit:itemProposalSubmit,review:itemProposalReview,retire:itemProposalRetire,export:itemProposalExport,entry:itemProposalRegistryEntry,decode:itemProposalDecode,decodePublication:itemProposalDecodePublication,publicationState:itemProposalPublicationState,role:r=>{accountRole=r;itemProposalReset();}})
 `,{$:node,accountClient,accountDeadline:p=>p,esc:escape,confirm:confirmChange,prompt:promptChange,initialRole:role,TextEncoder,bisItemMetadataByName:new Map([["fixture item",meta]]),navigator:{clipboard:{writeText:async s=>copies.push(s)}}});
 return {api,node,calls,copies};
}
test("item correction client validates bounds, exact field types, slots and changes",()=>{
 const h=proposalHarness(async()=>({data:[]}));
 const f=(field,value,observed=12)=>h.api.payload("42","Fixture Item",field,observed,value,"source","reason");
 assert.equal(f("armor",14).p_proposed,14);assert.equal(f("slot","Chest","Head").p_proposed,"Chest");assert.equal(f("stats.STRENGTH",2,1).p_proposed,2);
 for(const [field,value,observed] of [["armor",12,12],["armor",-1,12],["armor",true,12],["stats.__proto__",2,1],["slot","Invalid","Head"],["armor",1e10,12]])assert.throws(()=>f(field,value,observed),/Ungültig/);
});
test("item proposals are bounded, safely escaped and restricted to staff",async()=>{
 const h=proposalHarness(async(name,args)=>({data:args.p_before?[proposalRow(1)]:Array.from({length:26},(_,i)=>proposalRow(26-i,{reason:"<x>"}))}));
 await h.api.load();assert.equal(h.calls[0].name,"list_item_corrections_v2");assert.match(h.node("itemProposalRows").innerHTML,/&lt;x&gt;/);
 await h.api.load(true);assert.equal(h.calls[1].args.p_before,"2");
 h.api.role("user");await h.api.load();assert.equal(h.calls.length,2);assert.equal(h.node("itemProposalRows").innerHTML,"");
});
test("staff can submit; admin cannot review; uncertain submission is not retried",async()=>{
 const h=proposalHarness(async(name)=>{if(name==="submit_item_correction")throw new Error("offline");return {data:[proposalRow(1)]};},{role:"admin"});
 await h.api.submit(h.api.payload("42","Fixture Item","armor",12,14,"source","reason"));
 assert.equal(h.calls.filter(c=>c.name==="submit_item_correction").length,1);assert.match(h.node("itemProposalActionStatus").textContent,/Ergebnis unklar/);
 assert.doesNotMatch(h.node("itemProposalRows").innerHTML,/data-item-review/);await h.api.review("1","approved");assert.equal(h.calls.filter(c=>c.name==="review_item_correction").length,0);
});
test("owner review requires confirmation and current item baseline",async()=>{
 let asked=0;const h=proposalHarness(async()=>({data:[proposalRow(1)]}),{confirmChange:()=>{asked++;return false;}});
 await h.api.load();await h.api.review("1","approved");assert.equal(asked,1);assert.equal(h.calls.length,1);
 const stale=proposalHarness(async()=>({data:[proposalRow(1)]}),{meta:{id:42,name:"Fixture Item",tooltip:{armor:13}}});
 await stale.api.load();await stale.api.review("1","approved");assert.equal(stale.calls.length,1);assert.match(stale.node("itemProposalActionStatus").textContent,/Ausgangswert/);
});
test("owner approves pending proposal without publication and ignores late result after role loss",async()=>{
 let resolve;const h=proposalHarness((name)=>name==="review_item_correction"?new Promise(r=>resolve=r):Promise.resolve({data:[proposalRow(1)]}));
 await h.api.load();const pending=h.api.review("1","approved");assert.equal(h.calls[1].name,"review_item_correction");assert.equal(h.calls[1].args.p_decision,"approved");
 h.api.role("user");resolve({data:"approved"});await pending;assert.equal(h.node("itemProposalRows").innerHTML,"");assert.equal(h.node("itemProposalActionStatus").textContent,"");
 const ok=proposalHarness(async name=>name==="review_item_correction"?{data:"approved"}:{data:[proposalRow(1)]});
 await ok.api.load();await ok.api.review("1","approved");assert.match(ok.node("itemProposalActionStatus").textContent,/Nicht veröffentlicht/);
});
test("approved export yields one release manifest only when live identity and previous value match",async()=>{
 const row=proposalRow(1,{status:"approved",reviewed_by:directoryId(2),reviewed_at:"2026-12-29T12:30:00Z"});
 const h=proposalHarness(async()=>({data:[row]}));h.node("itemProposalFilter").value="approved";await h.api.load();await h.api.export("1");
 assert.equal(h.copies.length,1);assert.deepEqual(JSON.parse(h.copies[0]),{version:1,proposals:[{proposal_id:"1",item_id:"42",item_name:"Fixture Item",field:"armor",observed_value:12,proposed_value:14,source:"Fixture source",reason:"Fixture reason",status:"approved"}]});
 assert.throws(()=>h.api.entry(row,{id:42,name:"Fixture Item",tooltip:{armor:13}}),/Itemdaten/);
 assert.throws(()=>h.api.entry(proposalRow(1),{id:42,name:"Fixture Item",tooltip:{armor:12}}),/Itemdaten/);
});

test("publication receipt distinguishes active, withdrawn, unknown and conflicting proposals",()=>{
 const h=proposalHarness(async()=>({data:[]}));
 const row=proposalRow(1,{status:"approved",reviewed_by:directoryId(2),reviewed_at:"2026-12-29T12:30:00Z"});
 const add={action:"add",proposal_id:"1",item_id:"42",item_name:"Fixture Item",field:"armor",expected:12,value:14};
 const receipt={version:1,commit:"a".repeat(40),run_id:"123",run_attempt:"1",events:[add]};
 const active=h.api.decodePublication(receipt);
 assert.equal(h.api.publicationState(row,active),"active");
 assert.equal(h.api.publicationState({...row,proposed_value:15},active),"conflict");
 assert.equal(h.api.publicationState(row,null),"unverified");
 const withdrawn=h.api.decodePublication({...receipt,events:[add,{action:"withdraw",proposal_id:"1"}]});
 assert.equal(h.api.publicationState(row,withdrawn),"withdrawn");
 assert.throws(()=>h.api.decodePublication({...receipt,events:[add,add]}),/Duplicate/);
 assert.throws(()=>h.api.decodePublication({...receipt,events:[{action:"withdraw",proposal_id:"1"}]}),/withdrawal/);
});

test("owner retirement requires reason and confirmation; retired row is not exportable",async()=>{
 const row=proposalRow(1,{status:"approved",reviewed_by:directoryId(2),reviewed_at:"2026-12-29T12:30:00Z"});
 const retired={...row,status:"retired",retired_at:"2026-12-29T13:00:00Z",retired_by:directoryId(2),retirement_reason:"<test>"};
 let retiredDone=false;
 const h=proposalHarness(async(name)=>{if(name==="retire_item_correction"){retiredDone=true;return {data:"retired"};}return {data:retiredDone?[]:[row]};});
 h.node("itemProposalFilter").value="approved";await h.api.load();assert.match(h.node("itemProposalRows").innerHTML,/data-item-retire/);
 await h.api.retire("1");assert.equal(h.calls[1].name,"retire_item_correction");assert.equal(h.calls[1].args.p_reason,"Fixture retirement");assert.match(h.node("itemProposalActionStatus").textContent,/Live-Daten unverändert/);
 const history=proposalHarness(async()=>({data:[retired]}));history.node("itemProposalFilter").value="retired";await history.api.load();assert.match(history.node("itemProposalRows").innerHTML,/&lt;test&gt;/);assert.doesNotMatch(history.node("itemProposalRows").innerHTML,/data-item-export|data-item-retire/);await history.api.export("1");assert.equal(history.copies.length,0);
 for(const opts of [{role:"admin"},{promptChange:()=>null},{promptChange:()=>"  "},{confirmChange:()=>false}]){
  const blocked=proposalHarness(async()=>({data:[row]}),opts);blocked.node("itemProposalFilter").value="approved";await blocked.api.load();await blocked.api.retire("1");assert.equal(blocked.calls.length,1);
 }
});
test("retired proposal keeps independent live publication state and requires complete audit metadata",()=>{
 const h=proposalHarness(async()=>({data:[]}));
 const row=proposalRow(1,{status:"retired",reviewed_by:directoryId(2),reviewed_at:"2026-12-29T12:30:00Z",retired_at:"2026-12-29T13:00:00Z",retired_by:directoryId(2),retirement_reason:"Reason"});
 const receipt={version:1,commit:"a".repeat(40),run_id:"123",run_attempt:"1",events:[{action:"add",proposal_id:"1",item_id:"42",item_name:"Fixture Item",field:"armor",expected:12,value:14}]};
 assert.equal(h.api.publicationState(row,h.api.decodePublication(receipt)),"active");
 assert.equal(h.api.decode([row],null,"retired").rows.length,1);
 assert.throws(()=>h.api.decode([{...row,retired_by:null}],null,"retired"),/retirement/);
 assert.throws(()=>h.api.decode([{...row,status:"approved"}],null,"approved"),/retirement/);
});

test("icon report validates status totals and fixed-host icon names",()=>{
 const decode=runInNewContext(extract("const iconReportLabels=", "function iconReportReset(")+"\niconReportDecode");
 const report={version:2,total:2,verified:1,counts:{verified:1,"check-unavailable":1},items:[
  {id:"42",name:"Fixture",status:"verified",icon:"inv_test",registryIcon:"inv_test"},
  {id:"43",name:"Other",status:"check-unavailable",icon:"inv_other"}]};
 assert.equal(decode(report).verified,1);
 for(const invalid of [{...report,verified:2},{...report,counts:{verified:1}},{...report,items:[{...report.items[0],icon:"https://bad.example/x"},report.items[1]]},{...report,items:[{...report.items[0],status:"unknown"},report.items[1]]}])assert.throws(()=>decode(invalid),/Invalid|Inconsistent/);
});

test("source health report validates coverage and actual source statuses",()=>{
 const decode=runInNewContext(extract("const sourceHealthLabels=", "function sourceHealthReset(")+"\nsourceHealthDecode");
 const source={status:"fallback",url:"https://example.test/actual",records:2,attempts:[{url:"https://example.test/primary",status:"unavailable"},{url:"https://example.test/actual",status:"available"}]};
 const snapshot={status:"retained",outcome:"skipped",records:2};
 const report={version:1,generatedAt:"2026-12-30T12:00:00Z",sources:Object.fromEntries(["knowledgeBaseItems","knowledgeBaseLoot","wowSimsItems","wowSimsTooltips","wowSimsRatingRules"].map(k=>[k,source])),snapshots:{bis:snapshot,presets:snapshot},coverage:{items:2,identityConflicts:1,tooltips:{missing:2},icons:{verified:1,"missing-icon":1},iconLookups:{"not-attempted":1,"api-unavailable":1}}};
 assert.equal(decode(report).sources.wowSimsItems.status,"fallback");
 assert.throws(()=>decode({...report,coverage:{...report.coverage,icons:{verified:3}}}),/Invalid coverage/);
 assert.throws(()=>decode({...report,sources:{...report.sources,wowSimsItems:{...source,status:"invented"}}}),/Invalid source/);
 assert.throws(()=>decode({...report,snapshots:{...report.snapshots,bis:{...snapshot,records:-1}}}),/Invalid snapshot/);
});

test("icon draft uses exact registry baseline and refuses ambiguous or active override",()=>{
 const api=runInNewContext(extract("function iconDraftEligible(", "function iconDraftAllowed(")+"\n({eligible:iconDraftEligible,payload:iconDraftPayload,same:iconDraftSame})");
 const row={id:"42",topId:"42",tooltipId:"42",name:"Fixture",registryIcon:"old_icon",icon:"effective",status:"verified",reviewable:true,override:false,evidence:{conflict:false}};
 const data={items:[row]};
 const payload=api.payload(data,row,"new_icon","source","reason");
 assert.equal(payload.items["42"].expected,"old_icon");assert.equal(payload.items["42"].icon,"new_icon");
 assert.equal(api.payload({items:[{...row,registryIcon:""}]},{...row,registryIcon:""},"new_icon","source","reason").items["42"].expected,null);
 for(const wrong of [{...row,override:true},{...row,reviewable:false},{...row,topId:"43"},{...row,status:"identity-conflict"},{...row,evidence:{conflict:true}}])assert.equal(api.eligible({items:[wrong]},wrong),false);
 assert.equal(api.eligible({items:[row,row]},row),false);
 for(const icon of ["old_icon","https://bad.example/x","../bad",""])assert.throws(()=>api.payload(data,row,icon,"source","reason"),/Invalid/);
 assert.equal(api.same(row,{...row,registryIcon:"changed"}),false);
});

test("Demonheart lookup keeps crafted and raid levels separate and rejects stale mail ID",()=>{
 const select=runInNewContext(extract("function strictCatalogVariant(", "function catalogItemRecord(")+"\nstrictCatalogVariant");
 const row={id:280882,tooltip:{itemId:280882,itemLevel:70},alternateItems:{"273942":{id:273942,tooltip:{itemId:273942,itemLevel:60}}}};
 assert.equal(select(row,"").itemLevel,70);
 assert.equal(select(row,"item:273942").itemLevel,60);
 assert.equal(select(row,"280882").itemLevel,70);
 assert.equal(select(row,"18320"),null);
 assert.equal(select({...row,tooltip:{itemId:18320}},"280882"),null);
});


test("Armory matches exact IDs before homonyms and refuses ambiguous name-only rewards",()=>{
 const items=[{id:"item:18467",itemId:"18467",name:"Seal"},{id:"item:18468",itemId:"18468",name:"Seal"}];
 const find=runInNewContext(extract("function armoryFindModelItem(","const ARMORY_BIS_SLOT_BY_ARMORY_SLOT=")+
  extract("function armoryUpgradeModelItem(","function armoryUpgradeHasData(")+"\narmoryFindModelItem",
  {normalizedModel:{items},armoryMyBisNumericId:id=>String(id||"").replace(/^item:/,"")});
 assert.equal(find({itemId:18468,name:"Seal"}),items[1]);
 assert.equal(find({itemId:18469,name:"Seal"}),null);
 assert.equal(find({name:"Seal"}),null);
});
test("class-specific rewards never show a default class tooltip by name",()=>{
 const select=runInNewContext(extract("function strictCatalogVariant(", "function catalogItemRecord(")+"\nstrictCatalogVariant");
 const row={requiresClass:true,name:"Seal",id:12,tooltip:{itemId:12,stats:{int:5}},alternateItems:{"13":{id:13,tooltip:{itemId:13}}}};
 assert.equal(select(row,"").tooltip.stats,undefined);
 assert.equal(select(row,"item:13").itemId,"13");
 assert.equal(select(row,"14"),null);
});

const rm=runInNewContext(extract("function rmCodeValue(","let rmEpoch=")+"\n({rmDelta,rmReadEvent,rmCodeValue,rmEventId,rmInvite})");
const eventId="998707032230203474",discordLink="https://discord.com/channels/"+[eventId,eventId,eventId].join("/");
const eventFixture={id:eventId,serverId:eventId,channelId:eventId,title:"Test",startTime:1800000000,signUps:[{name:"Player",className:"Mage",specName:"Frost",userId:"private",status:"queued"}]};
test("raid codes accept grouped hex and reject invalid lengths",()=>{
 assert.equal(rm.rmCodeValue("abcd-1234-EF56"),"ABCD1234EF56");
 for(const bad of ["","ABCD1234","abcd1234ef5g","ABCD1234EF567"])assert.equal(rm.rmCodeValue(bad),"");
});
test("Raid-Helper links preserve snowflake precision and constrain the host",()=>{
 assert.equal(rm.rmEventId(discordLink),eventId);
 for(const bad of [discordLink+"?token=1",discordLink.replace(".com",".com.example"),discordLink+"/","javascript:alert(1)"])assert.equal(rm.rmEventId(bad),"");
});
test("v4 preview checks origin, event and rows and excludes user IDs",()=>{
 const preview=rm.rmReadEvent(eventFixture,discordLink);
 assert.equal(preview.rows[0],"Player · Mage · Frost · queued");
 assert.equal(preview.start.getTime(),1800000000000);
 for(const invalid of [{serverId:"1"},{channelId:"2"},{id:Number(eventId)},{signUps:[{}]},{startTime:0},{signUps:null}])
  assert.throws(()=>rm.rmReadEvent({...eventFixture,...invalid},discordLink));
});
test("Discord invitation prevents mentions and uses an absolute timestamp",()=>{
 const invite=rm.rmInvite({title:"@everyone",rules:"<@1234>",capacity:20,sr_limit:2,starts_at:"2027-01-01T00:00:00Z"},"https://example.org/");
 assert(!invite.includes("@"));assert(invite.includes("<t:1798761600:F>"));
});

const signup=runInNewContext(extract("const rmSpecs=","async function rmJoin(")+"\n({rmClasses,rmSpecOptions,rmEditURL,rmSecret})",
 {location:{origin:"https://example.org",pathname:"/bis/"},URL,accountUser:null,crypto:globalThis.crypto,esc:x=>x});
test("raid guest keys are scoped to one raid and never in query parameters",()=>{
 const a=signup.rmSecret("A");
 assert.match(a,/^[0-9a-f]{64}$/);assert.equal(signup.rmSecret("A"),a);
 assert.notEqual(signup.rmSecret("B"),a);
 const url=new URL(signup.rmEditURL("A",a));
 assert.equal(url.hash,"#raidEdit="+a);assert(!url.search.includes(a));
});
test("signup offers only specs belonging to the selected class in sorted order",()=>{
 const c=Array.from(signup.rmClasses());
 assert.equal(c.length,9);assert.deepEqual(c,[...c].sort());
 const list=signup.rmSpecOptions("mage");
 assert(list.includes("frost-mage")&&!list.includes("druid"));
 assert(list.indexOf("arcane-mage")<list.indexOf("frost-mage"));
});

const loot=runInNewContext(extract("const rmLootIds=","function rmReservePanel(")+"\n({rmLootIndex,rmReserveAction,rmUsed,rmMore})");
test("raid loot catalog requires matching model and tooltip IDs",()=>{
 const record={name:"Item",itemId:"647",tooltip:{itemId:647}};
 assert.equal(loot.rmLootIndex([record]).size,1);
 assert.equal(loot.rmLootIndex([{...record,itemId:"812"},{...record,itemId:"-1",tooltip:{itemId:-1}}]).size,0);
});
test("HR cannot replace SR and SR cannot target HR",()=>{
 const d={phase:"open",eligible:true,items:[],limit:1};
 assert.equal(loot.rmReserveAction(true,d,{count:1}),"");
 assert.equal(loot.rmReserveAction(false,d,{hr:true}),"");
 assert.equal(loot.rmReserveAction(false,d,{count:1}),"+ SR");
 assert.equal(loot.rmReserveAction(true,d,{hr:true}),"− HR");
});
test("reservation controls enforce quota, attendance and lock",()=>{
 const g={mine:true,count:1},d={phase:"open",eligible:true,items:[g],limit:1};
 assert.equal(loot.rmReserveAction(false,d),"");
 assert.equal(loot.rmReserveAction(false,d,g),"− SR");
 assert.equal(loot.rmReserveAction(false,{...d,eligible:false},g),"");
 for(const lead of [false,true])assert.equal(loot.rmReserveAction(lead,{...d,phase:"locked"},g),"");
});

const rec=runInNewContext(extract("const rmLootIds=","function rmReservePanel(")+"\n({rmScopeLoot,rmWishMap,rmEquippedIds})");
test("raid zone selection keeps legacy events unrestricted and fails closed on missing drop IDs",()=>{
 const items=[647,812].map(itemId=>({itemId,tooltip:{itemId},name:"Same"}));
 assert.equal(rec.rmScopeLoot(items,{}).size,2);
 assert.equal(rec.rmScopeLoot(items,{zone:"all",allowed:null}).size,2);
 const scoped=rec.rmScopeLoot(items,{zone:"hyjal-summit",allowed:[812]});
 assert.equal(scoped.size,1);assert(scoped.has(812));
 assert.throws(()=>rec.rmScopeLoot(items,{zone:"hyjal-summit"}));
});
test("standard BiS uses best rank for this spec only, matching numeric IDs",()=>{
 const entries=[{specId:"a",rank:3,itemId:"item:647"},{specId:"a",rank:2,itemId:"647"},{specId:"b",rank:1,itemId:"item:647"},{specId:"a",rank:1,itemId:"name:Same"}];
 const map=rec.rmWishMap(entries,"a");
 assert.equal(map.size,1);assert.equal(map.get(647).label,"BiS #2");
 assert.equal(rec.rmWishMap(entries,"").size,0);
});
test("personal selection replaces standard recommendations and merges duplicate wishes by priority",()=>{
 const list={specId:"a",slots:{one:{id:"item:812",priority:"low"},two:{id:"812",priority:"high"},three:{id:"name:Same"}}};
 const map=rec.rmWishMap([{specId:"a",rank:1,itemId:"item:647"}],"a",list);
 assert.equal(map.size,1);assert.equal(map.get(812).label,"Prio hoch");
 assert.equal(rec.rmWishMap([],"b",list).size,0);
});

const exportsUI=runInNewContext(extract("function rmZoneName(","function rmInvite(")+extract("function rmExportData(","function rmExportUI(")+"\n({rmExportData,rmExportCSV,rmDiscordParts})");
const exportCatalog=new Map([[1,{name:"Helm"}],[2,{name:"Ring"}],[3,{name:"Staff"}]]);
const exportState={version:3,phase:"locked",zone:"hyjal-summit",secret:"PRIVATE",items:[
 {hr:true,count:0,item:1},{hr:false,count:2,item:2,mine:true,names:["Ayla","Bora"]},
 {hr:false,count:1,item:3,mine:false,names:["Caro"]}]};
test("personal export projects only HR and own SR, even when passed a leader response",()=>{
 const data=exportsUI.rmExportData(exportState,exportCatalog,false);
 assert.equal(data.rows.length,2);
 for(const output of [JSON.stringify(data),exportsUI.rmExportCSV(data),exportsUI.rmDiscordParts(data).join("")]){
  assert(!/Ayla|Bora|Caro|Staff|PRIVATE/.test(output));
  assert(output.includes("Helm")&&output.includes("Ring"));
 }
 assert(exportsUI.rmExportCSV(data).includes('"Weitere SR"'));
 assert.throws(()=>exportsUI.rmExportData({...exportState,phase:"draft"},exportCatalog,false));
});
test("leader CSV contains one line per SR plus HR, Discord remains anonymous",()=>{
 const data=exportsUI.rmExportData(exportState,exportCatalog,true);
 const csv=exportsUI.rmExportCSV(data);
 assert.equal(csv.trim().split("\r\n").length,5);
 assert(csv.includes("Bora")&&csv.includes("Caro")&&!csv.includes("PRIVATE"));
 assert(!/Ayla|Bora|Caro/.test(exportsUI.rmDiscordParts(data).join("")));
 assert.throws(()=>exportsUI.rmExportData({...exportState,items:[{hr:false,count:2,item:3,names:["Ayla"]}]},exportCatalog,true));
});
test("spreadsheet metacharacters, quotes and line breaks stay in one safe cell",()=>{
 const data=exportsUI.rmExportData(exportState,new Map([[1,{name:'\t=1;"x"\r\n@everyone'}]]),false);
 const csv=exportsUI.rmExportCSV(data);
 assert(csv.startsWith("\ufeff"));assert(csv.includes("' =1;\"\"x\"\""));assert.equal(csv.trim().split("\r\n").length,3);
 assert(!exportsUI.rmDiscordParts(data)[0].includes("@everyone"));
});
test("Discord parts stay within budget and retain every item ID exactly once",()=>{
 const items=Array.from({length:600},(_,i)=>({item:i+1,hr:true,count:0}));
 const parts=exportsUI.rmDiscordParts(exportsUI.rmExportData({...exportState,items},new Map(),true));
 assert(parts.length>1&&parts.every(x=>x.length<=1900));
 assert.equal(new Set(parts.join("\n").match(/\(#\d+\)/g)).size,600);
 assert.equal(exportsUI.rmDiscordParts(exportsUI.rmExportData({...exportState,items:[]},new Map(),false)).length,0);
});

const rc=runInNewContext(extract("const rcColors=","const rcFree=")+"\n({rcGroups,rcPlan,rcApply,rcRole,rcText,rcInverse,rcBadge,rcCoverage,rcSuggest,rcSpecArt,rcNewPlace,rcAdvice,rcCloneGroup,rcTemplateRows})",{rmSpecs:{"holy-priest":"Holy Priest"}});
const team=[{id:"a",revision:2,attendance:"yes",seat:1,placement:"confirmed",character_name:"Ada",spec:"holy-priest"},
 {id:"b",revision:3,attendance:"yes",seat:null,placement:"bench",character_name:"Ben",spec:"holy-priest"},
 {id:"c",revision:4,attendance:"maybe",seat:null,placement:"open"}];
test("groups are capped at five and respect a partial last group",()=>{
 for(let n=1;n<=40;n++){
  const g=rc.rcGroups(team,n);assert.equal(g.length,Math.ceil(n/5));assert.equal(g.flat().length,n);assert(g.every(x=>x.length<=5));
 }
});
test("moving a substitute swaps the previous occupant back to the bench",()=>{
 const plan=rc.rcPlan(team,6,"b",1);
 assert.equal(plan.p_other_revision,2);assert.equal(plan.p_revision,3);
 const next=rc.rcApply(team,plan);assert.equal(next[0].placement,"bench");assert.equal(next[0].seat,null);
 assert.equal(next[1].seat,1);assert.equal(team[0].seat,1);
 assert(rc.rcText(next,6).includes("Ersatzbank · Ada"));
});
test("only confirmed attendance can be placed, invalid seats are rejected",()=>{
 for(const slot of [0,7,1.5,"bad"])assert.equal(rc.rcPlan(team,6,"b",slot),null);
 assert.equal(rc.rcPlan(team,6,"c",2),null);assert.equal(rc.rcPlan(team,6,"a",1),null);
 assert.equal(rc.rcRole("feral-bear-druid"),"Tank");assert.equal(rc.rcRole("holy-priest"),"Heal");
});

test("test center validates synthetic identities and isolates loot state",()=>{
 const {labCreate,labReserves}=runInNewContext(extract('const labScenarios=', 'let labEpoch=')+'\n({labCreate,labReserves})',{rmSpecs:{mage:1},rmLootIds:new Set([272403,278204,647,648])});
 const data={scenario:'reserve',capacity:20,rows:Array.from({length:20},(_,i)=>({id:'test-'+(i+1),seat:i+1,spec:'mage'}))};
 const raid=labCreate(data), act=labReserves(raid);
 assert.equal(act(false,'add',278204).items[1].count,3);
 assert.throws(()=>act(true,'add',278204));
 assert.throws(()=>act(false,'add',272403));
 assert.equal(act(false,'add',647).items[1].names,null);
 assert.throws(()=>act(false,'add',648));
 act(true,'locked');assert.throws(()=>act(false,'remove',647));
 act(true,'open');assert.equal(act(false,'remove',647).items.length,2);
 assert.equal(labReserves(raid)(true,'read').items[1].count,2);
 data.rows[0].id='other';assert.throws(()=>labCreate(data));
});

test("pinned seats reject either side of swaps and can be released",()=>{
 const pin={p_player:'a',p_revision:2,p_locked:true},locked=rc.rcApply(team,pin);
 assert.equal(rc.rcPlan(locked,20,'b',1),null);
 assert.equal(rc.rcPlan(locked,20,'a','bench'),null);
 const undo=rc.rcInverse(team,locked,pin,20);
 assert.equal(undo.p_locked,false);
 assert.equal(undo.p_revision,3);
 assert.equal(rc.rcApply(locked,undo)[0].seat_locked,false);
 assert.match(rc.rcBadge('feral-bear-druid'),/>BE</);
});
test("undo swaps back displaced player with both current revisions",()=>{
 const op=rc.rcPlan(team,20,'b',1),next=rc.rcApply(team,op);
 const back=rc.rcInverse(team,next,op,20);
 assert.equal(back.p_revision,3);assert.equal(back.p_other_revision,4);
 const restored=rc.rcApply(next,back);
 assert.equal(restored[0].seat,1);assert.equal(restored[1].placement,'bench');
 assert.equal(rc.rcInverse(team,team,op,20),null);
});

test("Raid-Helper preview only imports checked specs and never displaces a seat",()=>{
 const specs={'frost-mage':'Frost Mage','holy-priest':'Holy Priest','holy-paladin':'Holy Paladin'};
 const {rcMatchSignup,rcMergePreview}=runInNewContext(extract('function rcMatchSignup','function rcReview')+'\n({rcMatchSignup,rcMergePreview})',{rmSpecs:specs});
 const p=rm.rmReadEvent(eventFixture,discordLink).players[0];
 assert.equal(JSON.stringify(p).includes('private'),false);
 assert.equal(rcMatchSignup(p).target,'bench');
 assert.equal(rcMatchSignup(p).spec,'frost-mage');
 assert.equal(rcMatchSignup({...p,className:'Priest',specName:'Holy',status:'absent'}).target,'');
 assert.equal(rcMatchSignup({...p,className:'',specName:'Holy'}).spec,'');
 const entry={name:'A',spec:'frost-mage',target:'seat'};
 const list=[entry,{...entry,name:' a '},{...entry,name:'B'},{...entry,name:'C',target:''},{...entry,name:'D',spec:''}];
 const plan=rcMergePreview(list,[{character_name:'Z',seat:1,seat_locked:true}],2);
 assert.equal(plan.additions.length,2);assert.equal(plan.skipped,2);
 assert.equal(plan.additions[0].seat,2);assert.equal(plan.additions[1].placement,'bench');
});

test("pasted roster supports spreadsheet, copied positions, unknown and absent signups",()=>{
 const ctx={rmSpecs:{'holy-priest':'Holy Priest','feral-bear-druid':'Feral Druid (Bear)'}};
 const {rcParseText,rcMatchSignup,rcMergePreview}=runInNewContext(extract('function rcParseText','function rcReview')+'\n({rcParseText,rcMatchSignup,rcMergePreview})',ctx);
 const data=rcParseText("Gruppe 2 · — | Rex (Feral Druid (Bear)) | — | — | —\nErsatzbank · Bee (Holy Priest)\nName;Klasse;Spec;Status\nMay\tPriest\tHoly\nJoe;Priest;Holy;Absage\nSue;Unknown;Holy;Gruppe");
 const plan=rcMergePreview(data.players.map(p=>({...p,...rcMatchSignup(p)})),[],20);
 assert.equal(plan.additions.length,3);assert.equal(plan.skipped,1);
 assert.equal(plan.additions[0].seat,7);assert.equal(plan.additions[1].placement,'bench');assert.equal(plan.additions[2].seat,1);
 assert.throws(()=>rcParseText(''));assert.throws(()=>rcParseText('x\n'.repeat(161)));
 assert.throws(()=>rcParseText('Gruppe 1 · A (unknown)'));
});

test("coverage separates raid, party and debuffs and ignores bench and cancellations",()=>{
 const p=(spec,seat,attendance='yes',placement='confirmed')=>({character_name:'Test',spec,seat,attendance,placement});
 const roster=[p('elemental-shaman',6),p('frost-mage',2,'no'),p('holy-paladin',3,'yes','bench'),p('fury-warrior',21),p('combat-rogue',4)];
 const has=(scope,name)=>rc.rcCoverage(roster,20,scope).find(x=>x.label===name).names.length;
 assert.equal(has('raid','Windfury Totem'),1);assert.equal(has('raid','Arcane Intellect'),0);
 assert.equal(has('1','Mana Spring Totem'),0);assert.equal(has('2','Mana Spring Totem'),1);
 assert.equal(has('1','Devotion Aura'),0);assert.equal(has('debuff','Sunder Armor'),0);
 assert.equal(has('debuff','Expose Armor'),1);
});

test("lineup projection drops all private fields and share URL starts clean",()=>{
 const view=runInNewContext(extract('function rcProjection','async function rcPublic(')+'\n({rcProjection,rcPublicURL})',{URL,location:{href:'https://example.test/raid/?secret=private#key=private',origin:'https://example.test',pathname:'/raid/',hash:'#key=private',search:'?secret=private'}});
 const input={rows:[{spec:'fire-mage',seat:6,name:'Hidden',user_id:'private',id:'private'}]};
 const safe=JSON.stringify(view.rcProjection(input,false));
 assert.doesNotMatch(safe,/Hidden|private/);
 assert.equal(view.rcProjection(input,true)[0].character_name,'Hidden');
 assert.equal(view.rcPublicURL('ABCD12345678'),'https://example.test/raid/?view=raidView&raid=ABCD12345678&groups=1');
});

test("Discord lineup respects publication, neutralizes mentions and keeps groups intact",()=>{
 const render=runInNewContext(extract('function rcGroups(','function rcText(')+extract('function rcProjection','function rcPublishedGrid')+extract('function rcDiscordGroups','async function rcDiscordPreview')+'\nrcDiscordGroups',{rmSpecs:{mage:'Frost Mage'}});
 const rows=Array.from({length:40},(_,i)=>({name:'Secret'+String(i).padStart(2,'0')+'x'.repeat(23),spec:'mage',seat:i+1}));
 const url='https://example.test/groups';
 const safe=render({mode:'specs',rows,capacity:40},'@everyone <@123>',url);
 assert.doesNotMatch(safe.join(''),/Secret|@|</);
 const full=render({mode:'names',rows,capacity:40},'Raid',url);
 assert.ok(full.length>1&&full.every(p=>p.length<=1900&&p.includes(url)));
 assert.equal((full.join('').match(/Secret/g)||[]).length,40);
 assert.equal((full.join('').match(/Gruppe /g)||[]).length,8);
});

test("faction and gear track narrow standard wishes, exact equipped IDs only",()=>{
 const a={specId:'a',rank:1,itemId:'item:647',factionId:'alliance',gearTrackId:'damage'};
 const entries=[a,{...a,rank:3,gearTrackId:'healing'},{...a,rank:2,factionId:'horde'}];
 assert.equal(rec.rmWishMap(entries,'a',null,'alliance','healing').get(647).rank,3);
 assert.equal(rec.rmWishMap(entries,'a',null,'horde','damage').get(647).rank,2);
 assert.equal(rec.rmWishMap(entries,'a',null,'horde','healing').size,0);
 assert.deepEqual([...rec.rmEquippedIds({gear:[{itemId:'item:647'},{itemId:647},{itemId:'812a'},{name:'647'}]})],[647]);
});

test("admin loot comparison checks exact ID, structured drop zone and frontend set",()=>{
 const check=runInNewContext(extract('function rmCatalogDiff','let catalogEpoch=')+'\nrmCatalogDiff',{rmZoneName:k=>k,rmLootIds:new Set([1,2])});
 const data={all:[1,2,3],zones:{'hyjal-summit':[1],'barrow-deeps':[2],'onyxias-lair':[3]}};
 const items=['Hyjal Summit','The Barrow Deeps',"Onyxia's Lair (raid)"].map((zone,i)=>({name:'A',itemId:String(i+1),tooltip:{itemId:i+1,sources:[{kind:'drop',zone}]}}));
 assert.equal(check(items,data).at(-1).missing[0],3);
 assert.ok(check(items,data).slice(0,4).every(r=>!r.extra.length&&!r.missing.length));
 items[0].tooltip.sources[0].kind='quest';
 assert.equal(check(items,data)[1].extra[0],1);
 assert.throws(()=>check([...items,...items],data));
});

test("concealed SR never expose competing counts through participant or Discord exports",()=>{
 const data=exportsUI.rmExportData({...exportState,blind:true,items:[exportState.items[0],{hr:false,count:null,mine:true,item:2}]},exportCatalog,false);
 assert.equal(data.rows[1].srCount,null);
 assert.doesNotMatch(exportsUI.rmDiscordParts(data).join(''),/weitere|null/);
 assert.doesNotMatch(exportsUI.rmExportCSV(data),/-1"/);
 const lead=exportsUI.rmExportData({...exportState,blind:true},exportCatalog,true);
 assert.match(exportsUI.rmExportCSV(lead),/Bora/);
 assert.doesNotMatch(exportsUI.rmDiscordParts(lead).join(''),/#2|#3/);
 assert.throws(()=>exportsUI.rmExportData({...exportState,blind:true},exportCatalog,false));
});
test("blind test scenario keeps all wishes available to the leader only",()=>{
 const act=runInNewContext(extract('const labScenarios=', 'let labEpoch=')+'\nlabReserves',{rmLootIds:new Set([278204])})({blind:true,rows:['A','B','C'].map(character_name=>({character_name}))});
 assert.equal(act(false,'read').items.length,1);
 assert.equal(act(false,'add',278204).items[1].count,null);
 assert.equal(act(true,'read').items[1].count,3);
});

test("stacked reserves cost slots and export own versus competing quantities",()=>{
 const g={mine:true,ownCount:2,item:647,count:3,hr:false,players:2};
 const state={...exportState,phase:'open',eligible:true,items:[g],perItem:3,limit:3};
 assert.equal(loot.rmUsed(state),2);
 assert.ok(loot.rmMore(state,g));
 assert.ok(!loot.rmMore({...state,limit:2},g));
 assert.ok(!loot.rmMore({...state,perItem:2},g));
 const out=exportsUI.rmExportData(state,new Map(),false);
 assert.match(exportsUI.rmExportCSV(out),/"2";"1"/);
 assert.match(exportsUI.rmDiscordParts(out)[0],/×2 · 1 weitere/);
 assert.throws(()=>exportsUI.rmExportData({...state,perItem:2,items:[{...g,ownCount:3}]},new Map(),false));
});

test("loot desk matches links by numeric ID and groups repeated names",()=>{
 const view=runInNewContext(extract('function rmDropMatches','function rmDesk(')+'\n({rmDropMatches,rmDropSummary})');
 const index=new Map([[647,{n:647,name:'Test Gear',search:'test gear'}]]);
 for(const q of ['647','item:647','|cff881177|Hitem:647:0|h[Test Gear]|h|r','https://www.wowhead.com/forever/item=647/test','[Test Gear]'])assert.equal(view.rmDropMatches(index,q)[0].n,647);
 assert.equal(view.rmDropMatches(index,'#64').length,0);
 const state={items:[{item:647,count:3,names:['B','A','A']}]};
 assert.equal(view.rmDropSummary(state,647).names[0][1],2);
 assert.equal(view.rmDropSummary(state,812).kind,'Keine Reservierung');
 assert.throws(()=>view.rmDropSummary({items:[{item:647,count:2}]},647));
});

test("account agenda filters open SR and produces private, folded calendar entries",()=>{
 const view=runInNewContext(extract('function agendaCalendar','let agendaEpoch=')+'\n({agendaCalendar,agendaMatch})',{TextEncoder,URL,crypto:{randomUUID:()=> 'event-id'}});
 const r={title:'Nächte'.repeat(30)+';Test,\nATTENDEE:user',code:'PRIVATE',starts_at:'2027-01-02T18:00:00+01:00',leader:true,attendance:'yes',phase:'open',used:1,sr_limit:2};
 assert.ok(view.agendaMatch(r,'sr'));
 assert.ok(!view.agendaMatch({...r,phase:'locked'},'sr'));
 assert.ok(!view.agendaMatch({...r,used:2},'sr'));
 const ics=view.agendaCalendar(r,'https://example.test?token=hidden');
 assert.match(ics,/DTSTART:20270102T170000Z/);
 assert.doesNotMatch(ics,/PRIVATE@|hidden|\r\nATTENDEE/);
 assert.ok(ics.split('\r\n').every(l=>Buffer.byteLength(l)<=75));
});

test("farm route covers a slot once, prioritizes high targets and keeps duplicate rings",()=>{
 const view=runInNewContext(extract('function farmPriority(','function farmSources(')+extract('function dashboardRoute(','function dashboardFarm(')+'\n({dashboardRoute,dashboardRouteText})');
 const row=(key,priority,status='open')=>({slot:{key},target:{name:'Ring',priority},status,verified:true});
 const location=(name,rows,category='raid')=>({locationKey:name,category,location:name,bosses:[{key:name,label:'Boss',rows:new Map(rows.map(x=>[x.slot.key,x]))}]});
 const r1=row('ring1','high'),r2=row('ring2','normal');
 const locations=[location('A',[r2,row('head','normal')]),location('B',[r1,r2,row('back','high','equipped')]),location('C',[r1],'dungeon'),location('D',[row('hands','high')],'unknown')];
 const plan=view.dashboardRoute(locations);
 assert.equal(plan.length,2);assert.equal(plan[0].place,'B');
 assert.equal(plan[0].rows.length,2);assert.equal(plan[1].rows.length,1);
 assert.equal(view.dashboardRoute(locations,'dungeon')[0].place,'C');
 assert.match(view.dashboardRouteText(plan),/Ring \(hoch\)/);
});

test("accent accepts only full RGB values and protects text contrast",()=>{
 const colors=runInNewContext(extract('const ACCENT_KEY=','const PLAYER_PROFILE_KEY=')+'\n({accentValue,accentReadable})');
 assert.equal(colors.accentValue(null),'#e5b95c');
 assert.equal(colors.accentReadable('#80D9FF'),'#80d9ff');
 assert.notEqual(colors.accentReadable('#000000'),'#000000');
 for(const value of ['#fff','red','#ffffff; color:red','url(foo)','#12345678'])assert.throws(()=>validate(payload({'wowForeverBis.accent.v1':value})));
});
test("accent conflicts stay explicit across devices and unrelated edits merge",()=>{
 const key='wowForeverBis.accent.v1',local=payload({[key]:'#abcdef'}),remote=payload({[key]:'#0099ff'});
 const plan=threeWay(payload(),local,remote);
 assert.equal(plan.unresolved,1);
 assert.equal(threeWay(payload(),local,remote,new Map([[plan.conflicts[0].token,'remote']])).payload.storage[key],'#0099ff');
 const other=payload({[profileKey]:json(profile('New',''))});
 assert.equal(threeWay(payload(),local,other).payload.storage[key],'#abcdef');
});

test("matrix panels sync with conflict checks and strict shape",()=>{
 const key='wowForeverBis.matrixPanels.v1';
 const local=payload({[key]:json({matrixFilterPanel:true})});
 const remote=payload({[key]:json({matrixFilterPanel:false})});
 assert.equal(threeWay(payload(),local,remote).unresolved,1);
 for(const v of [[],{other:true},{matrixPresetPanel:1}])assert.throws(()=>validate(payload({[key]:json(v)})));
});
test("matrix views reject corrupt data and duplicate identities",()=>{
 const parse=runInNewContext(extract('function matrixParseViews','function readMatrixPresets')+'\nmatrixParseViews');
 const row={id:'a',name:'One',state:{slots:['Kopf']}};
 assert.equal(parse(json([row]))[0].state.slots[0],'Kopf');
 for(const bad of ['{',json([row,row]),json([{}])])assert.throws(()=>parse(bad));
});

test("loot history keeps corrections, rejects stale or inconsistent records",()=>{
 const ledger=runInNewContext(extract('function rmLedgerRows','function rmLedger(')+'\nrmLedgerRows');
 const award={seq:1,itemId:647,boss:'Test',recipient:'Alice',recordedAt:'2027-01-01T10:00:00Z',reverses:null};
 const reverse={...award,seq:2,reverses:1};
 assert.equal(ledger({seq:2,entries:[award,reverse]})[0].reversed,true);
 assert.throws(()=>ledger({seq:2,entries:[award]}));
 assert.throws(()=>ledger({seq:3,entries:[award,reverse,{...reverse,seq:3}]}));
});

test("raid wish release contains only eligible IDs and their highest priority",()=>{
 const view=runInNewContext(extract('function rmWishMap','function rmExportData')+extract('function rmWishChoice','function rmOfferWishes')+'\nrmWishChoice');
 const list={name:'private',specId:'a',slots:{head:{id:'item:647',priority:'low'},ring:{id:'item:647',priority:'high'},feet:{id:'item:812'}}};
 assert.equal(JSON.stringify(view(list,'a',new Map([[647,{}]]))),'{"647":1}');
 assert.equal(JSON.stringify(view(list,'b',new Map([[647,{}]]))),'{}');
});

test('Group suggestions keep fixed seats, reserves, absences and confirmed slots; spread healers',()=>{
 const rows=Array.from({length:14},(_,id)=>({id,attendance:id===12?'maybe':'yes',spec:id<2?'holy-priest':'frost-mage',placement:id===11?'bench':id<7?'confirmed':'open',seat:id<7?id+1:null,seat_locked:id===4}));
 const plan=rc.rcSuggest(rows,10);
 assert.equal(plan[4].seat,5);
 assert.equal(plan[11].seat,null);
 assert.equal(plan[12].seat,null);
 assert.equal(new Set(plan.filter(p=>p.seat).map(p=>p.seat)).size,10);
 assert.ok(plan.slice(0,7).every(p=>p.seat));
 assert.notEqual(Math.ceil(plan[0].seat/5),Math.ceil(plan[1].seat/5));
 assert.equal(rows[1].seat,2);
});

test('Raid-Helper refresh distinguishes missing, cancelled, ambiguous, bench and spec changes',()=>{
 const p=(name,status='yes',specName='Fire')=>({name,status,specName,className:'Mage'});
 const a=['A','B','C','D','E','F','F'].map(k=>p(k));
 const b=[p('a'),p('B','absent'),p('C','queued'),p('D','yes','Frost'),p('F'),p('G')];
 assert.deepEqual(Array.from(rm.rmDelta(a,b),d=>d.kind),['Abgesagt','Bank / Warteliste','Geändert','Mehrdeutig','Neu','Nicht mehr gelistet']);
 assert.equal(rm.rmDelta([p('A')],[p('a')]).length,0);
});
const companion=runInNewContext(extract('function fbSnapshot','function fbInitialize')+'\n({fbSnapshot,fbEncode})',{rmClasses:signup.rmClasses});
test('Lua snapshot keeps gear, subgroup and optional recipient separate',()=>{
 const d=companion.fbSnapshot('FB1;C,Danny,MAGE;G,1,647;R,2,Danny,MAGE;L,1800000000,647,Danny,Boss;END,4');
 assert.equal(d.gear[0].slot,'HEAD');
 assert.equal(d.players[0].seat,6);
 assert.equal(d.loot[0].boss,'Boss');
 assert.equal(companion.fbSnapshot('FB1;C,Danny,MAGE;L,1800000000,647,,;END,2').loot[0].who,'');
});
test('Snapshot rejects truncation, duplicate seats, invalid class and overflow',()=>{
 for(const bad of ['C,Danny,MAGE;END,2','C,Danny,MAGE;G,1,2;G,1,3;END,3','C,Danny,UNKNOWN;END,1','C,Danny,MAGE;R,9,Bob,MAGE;END,2','C,Danny,MAGE;R,1,A,MAGE;R,2,a,MAGE;END,3','C,Danny,MAGE;G,1,0;END,2'])
  assert.throws(()=>companion.fbSnapshot('FB1;'+bad));
});
test('Tooltip transfer only includes numeric IDs and strongest mark',()=>{
 assert.equal(companion.fbEncode('R',[[647,1],[647,0]]),'FB1;R;647:0;END');
 assert.equal(companion.fbEncode('B',[[647,3],[647,1]]),'FB1;B;647:1;END');
 assert.throws(()=>companion.fbEncode('B',[[647,0]]));
});

test("BiS workspace matches both sources and avoids ambiguous builds",()=>{
 const pair=runInNewContext(extract("function bisPair(","function mountBisWorkspace(")+"\nbisPair");
 const rows=[{spec:"Frost",specId:"frost-mage"}];
 assert.equal(pair("Frost",true,rows,[]),"frost-mage");
 assert.equal(pair("frost-mage",false,rows,[]),"Frost");
 assert.equal(pair("Arcane",true,rows,[{name:"Arcane",id:"arcane-mage"}]),"arcane-mage");
 assert.equal(pair("Frost",true,rows.concat({spec:"Frost",specId:"other"}),[]),"");
 assert.equal(pair("Unknown",true,rows,[]),"");
});

test("Free planner maps all builds to WoW icons and protects occupied seats",()=>{
 const specs=JSON.parse(html.match(/const rmSpecs=(.*);/)[1]);
 assert.deepEqual(Object.keys(rc.rcSpecArt).sort(),Object.keys(specs).sort());
 assert.equal(new Set(Object.values(rc.rcSpecArt)).size,36);
 for(const id of Object.keys(specs))assert.ok(rc.rcBadge(id).includes("https://render.worldofwarcraft.com/us/icons/56/"+rc.rcSpecArt[id]+".jpg"));
 const roster=[{seat:1,attendance:"yes",seat_locked:true}];
 assert.equal(rc.rcNewPlace(roster,2,"1"),null);
 assert.equal(rc.rcNewPlace(roster,2,"3"),null);
 assert.equal(rc.rcNewPlace(roster,2,"").seat,2);
 assert.equal(rc.rcNewPlace(roster,1,"").placement,"bench");
 assert.equal(rc.rcNewPlace(roster,2,"open").placement,"open");
});

test("Spell artwork covers each raid effect",()=>{
 const effects=JSON.parse(html.match(/const rcEffects=(.*);/)[1]);
 const icons=runInNewContext(extract('const rcSpellArt=','const rcEffects=')+'\nrcSpellArt');
 const names=Object.values(effects).flat().map(x=>x[0]);
 assert.deepEqual(Object.keys(icons).sort(),names.sort());
 for(const key of names)assert.match(icons[key],/^[a-z0-9_]+$/);
});

test("Theme snapshots accept all palettes and reject incomplete or injected CSS",()=>{
 const t=runInNewContext(extract('const ACCENT_KEY=','const PLAYER_PROFILE_KEY=')+'\n({themeDecode,themePreset,themePalettes,themeEffective,accentReadable})');
 const key='wowForeverBis.theme.v1';
 for(const name in t.themePalettes){
  const data=t.themePreset(name);
  assert.doesNotThrow(()=>validate(payload({[key]:JSON.stringify(data)})));
  assert.deepEqual(t.themeDecode(JSON.stringify(data)),data);
 }
 const bad=t.themePreset("Ice");bad.bg="url(bad)";
 for(const value of ["{}","null","[]",JSON.stringify(bad)])assert.throws(()=>validate(payload({[key]:value})));
 assert.equal(t.themeEffective({bg:'#ffffff'}).bg,'#414141');
 assert.equal(t.accentReadable('#000000',['#6c6c6c']).length,7);
});
test("Surface settings take part in the cloud merge",()=>{
 const key='wowForeverBis.theme.v1';
 const data=JSON.stringify({bg:'#010101',panel:'#020202',panel2:'#030303',highlight:'#040404',hover:'#050505',line:'#060606'});
 const p=payload({[key]:data});
 assert.doesNotThrow(()=>validate(p));
 const remote=payload({[key]:data.replace('#010101','#000000')});
 assert.equal(threeWay(payload(),p,remote).unresolved,1);
 assert.equal(threeWay(payload(),p,payload({'wowForeverBis.accent.v1':'#abcdef'})).payload.storage[key],data);
});

test("Accent text keeps 4.5:1 contrast across all five surfaces of each preset",()=>{
 const t=runInNewContext(extract('const ACCENT_KEY=','const PLAYER_PROFILE_KEY=')+'\n({themePreset,themePalettes,themeEffective,accentReadable})');
 function lum(c){
  const [r,g,b]=c.slice(1).match(/../g).map(z=>parseInt(z,16)/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);
  return .2126*r+.7152*g+.0722*b;
 }
 for(const [name,preset] of Object.entries(t.themePalettes)){
  const surfaces=Object.values(t.themeEffective(t.themePreset(name))).slice(0,5);
  for(const a of [preset[0],'#000000','#a5004e','#ff0000','#00ffff']){
   const color=t.accentReadable(a,surfaces);
   for(const bg of surfaces)assert.ok((lum(color)+.05)/(lum(bg)+.05)>=4.5,name+" "+color+" "+bg);
  }
 }
});

test("Raid templates preserve seats, validate pins and merge across devices",()=>{
 const key="wowForeverBis.raidTemplates.v1";
 const player={seat:1,attendance:'yes',seat_locked:true,character_name:'Secret',spec:'holy-priest'};
 const row={id:'a',name:'First',capacity:10,archived:false,players:rc.rcTemplateRows([player],false)};
 const data=r=>payload({[key]:JSON.stringify([r])});
 assert.ok(!JSON.stringify(row).includes("Secret"));
 assert.equal(rc.rcTemplateRows([player],true)[0].name,"Secret");
 assert.doesNotThrow(()=>validate(data(row)));
 for(const place of [0,11,'bench',null])assert.throws(()=>validate(data({...row,players:[{...row.players[0],place}]})));
 assert.throws(()=>validate(data({...row,players:[...row.players,...row.players]})));
 assert.equal(JSON.parse(threeWay(payload(),data(row),data({...row,id:'b'})).payload.storage[key]).length,2);
 assert.equal(threeWay(payload(),data(row),data({...row,name:'Conflict'})).unresolved,1);
});
test("Group copies preserve gaps and never overwrite players",()=>{
 const p={seat:3,attendance:'yes',seat_locked:true,spec:'holy-priest',character_name:'A'};
 const clone=rc.rcCloneGroup([p],10,0,1);
 assert.equal(clone[0].place,8);assert.equal(clone[0].pin,false);assert.equal(clone[0].name,'');
 assert.equal(rc.rcCloneGroup([p,{...p,seat:6}],10,0,1).length,0);
});
test("Buff suggestions use open seats, exclude existing coverage and stop at capacity",()=>{
 const p={seat:1,attendance:'yes',placement:'confirmed',spec:'holy-priest',character_name:'A'};
 const advice=rc.rcAdvice([p],10);
 assert.equal(advice.length,3);assert.equal(advice[0].cls,'shaman');
 assert.ok(advice.every(x=>x.seat!==1&&!x.effects.includes('Power Word: Fortitude')));
 assert.equal(rc.rcAdvice([p],1).length,0);
});

test("quick cloud list validates IDs, flags and duplicates, excluding device history",()=>{
 const r={id:'item:647',name:'Test',farm:false,favorite:true};
 const snapshot=(rows,key='wowForeverBis.quickItems.v1')=>({version:1,characters:[],storage:{[key]:JSON.stringify(rows)}});
 validate(snapshot([r]));
 for(const invalid of [[r,r],[{...r,farm:"1"}],[{...r,id:"name:1"}],[{...r,icon:"url"}]])assert.throws(()=>validate(snapshot(invalid)));
 assert.throws(()=>validate(snapshot([r],'wowForeverBis.recent.v1')));
});
test("quick search ranks item IDs, prefixes and distinct variants",()=>{
 const find=runInNewContext(extract("function quickId(","function quickRead(")+"\nquickFind");
 const rows=[{item_id:31,name:'The Helm'},{id:'item:7',name:'Helm'},{itemId:7,name:'Helm'},{id:8,name:'Helm'}];
 assert.equal(find(rows,'helm').map(x=>x.name).join(','),'Helm,Helm,The Helm');
 assert.equal(find(rows,'#31')[0].name,'The Helm');
});

test("name-only records are searchable but do not get an invented item ID",()=>{
 const {quickFind,quickId}=runInNewContext(extract("function quickId(","function quickRead(")+"\n({quickFind,quickId})");
 const x={name:"Lesser Arcanum of Voracity",id:"item-name:unknown",itemId:null};
 assert.equal(quickFind([x],"voracity")[0],x);
 assert.equal(quickId(x),"");
});

const routeTools=runInNewContext(extract("const MATRIX_RAIDS=","const MATRIX_PANEL_STORAGE_KEY=")+
 extract("function matrixNormalizeSourceText(","function matrixItemRaidIds(")+
 extract("function gearSourceFactionAllowed(","function gearLootKindLabel(")+
 extract("const SPEC_SOURCE_CATEGORIES=","function specSourceItemSources(")+
 extract("function farmPriority(","let raidMode=")+
 extract("function quickLocations(","function quickFarmRender(")+
 "\n({quickLocations,quickRoute})",{normalizedModel:null});
test("farm route counts distinct items, prioritizes stars and exports only visible sources",()=>{
 const rows=['Ring','Crown','Boots','Hidden'].map((name,i)=>({name,id:'item:'+(i+1),farm:i<3,favorite:i===1}));
 const raid={kind:'drop',name:'Boss A',zone:'Hyjal Summit'},dungeon={kind:'drop',name:'Boss B',zone:'Dire Maul'};
 const sources=[[raid,raid,dungeon],[raid],[]];
 const loc=routeTools.quickLocations(rows,'Horde',id=>({tooltip:{sources:sources[Number(id.slice(5))-1]}}));
 const all=routeTools.quickRoute(loc,'all',false,'');
 assert.equal(all.count,3);assert.equal(all.groups.length,3);assert.ok(!all.text.includes('Hidden'));
 assert.equal(routeTools.quickRoute(loc,'raid',false,'').text,'Raids · Hyjal Summit\nBoss A → ★ Crown, Ring');
 assert.equal(routeTools.quickRoute(loc,'all',true,'').count,1);
 assert.equal(routeTools.quickRoute(loc,'other',false,'Boots').count,1);
 assert.equal(routeTools.quickRoute(loc,'dungeon',false,'maul ring').count,1);
 assert.equal(routeTools.quickRoute(loc,'raid',false,'Boss B').text,'');
 assert.equal(routeTools.quickRoute(loc,'all',false,'#1').count,1);
 assert.equal(routeTools.quickRoute(loc,'all',false,'2').count,1);
});
test("quick route excludes faction-locked sources",()=>{
 const resolve=()=>({tooltip:{sources:[{kind:'vendor',name:'Alliance vendor',extra:'Alliance',zone:'City'},{kind:'vendor',name:'Horde vendor',extra:'Horde',zone:'Town'}]}});
 const loc=routeTools.quickLocations([{name:'Item',id:'item:1',farm:true}],'Horde',resolve);
 const text=routeTools.quickRoute(loc,'all',false,'').text;
 assert.match(text,/Horde vendor/);assert.doesNotMatch(text,/Alliance vendor/);
});

const goalTools=runInNewContext(extract("function rmEquippedIds(","function rmWishMap(")+extract("function rmRankGains(","function rmTargetControls(")+extract("const MATRIX_RAIDS=","const MATRIX_PANEL_STORAGE_KEY=")+extract("function matrixNormalizeSourceText(","function matrixItemRaidIds(")+"\n({rmRankGains,rmPersonalTargets})");
test("raid gains require known ranks, consistent tracks and complete paired slots",()=>{
 const rows=[1,2,3].map(rank=>({rank,itemId:'item:'+rank,specId:'s',factionId:'horde',slotId:'finger',gearTrackId:'damage'}));
 const compare=(ids,entries=rows,track='')=>goalTools.rmRankGains(entries,{gear:ids.map(itemId=>({itemId}))},'s','horde',track,{0:'finger',1:'finger'},(p,k)=>p.gear[k]);
 assert.equal(compare([2,3]).get(1).from,3);
 assert.equal(compare([2,3]).size,1);
 assert.equal(compare([1,2]).size,0);
 assert.equal(compare([2]).size,0);
 assert.equal(compare([2,99]).size,0);
 const mixed=[...rows,{...rows[0],gearTrackId:'healing'}];
 assert.equal(compare([2,3],mixed).size,0);
 assert.equal(compare([2,3],mixed,'damage').size,1);
 assert.equal(compare([2,3],rows.map(r=>({...r,factionId:'alliance'}))).size,0);
});
test("private goals respect raid scope, blind SR and HR without leaking others",()=>{
 const index=new Map([1,2,3,4,5].map(id=>[id,{sources:[{kind:'drop',name:'Boss',zone:'Hyjal Summit'},{kind:'drop',name:'Wrong',zone:'Barrow Deeps'}]}]));
 const state={zone:'hyjal-summit',blind:true,items:[{item:1,hr:true},{item:2,mine:true},{item:3,count:4,names:['secret']}]};
 const out=goalTools.rmPersonalTargets(index,new Map([[1,{}],[2,{}]]),[3,4,6].map(id=>({id:'item:'+id,farm:true})),new Set([4]),new Map(),state);
 assert.equal(out.size,3);assert.equal(out.get(1).open,false);assert.equal(out.get(2).open,false);assert.equal(out.get(3).open,true);
 assert.equal([...out.get(3).bosses].join(','),'Hyjal Summit · Boss');
 assert.ok(!JSON.stringify([...out]).includes('secret'));
});
