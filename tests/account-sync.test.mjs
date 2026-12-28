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
 const context={cloudBusy:false,accountUser:{},cloudAppReady:true,myBisDirty:false,
  cloudSetBusy:()=>{},cloudSnapshot:async(legacy=false)=>legacy?incoming:local,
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
  cloudBusy:false,accountUser:{},cloudAppReady:true,myBisDirty:false,
  cloudSetBusy:()=>{},cloudSnapshot:async(legacy=false)=>legacy?incoming:local,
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
  cloudAppReady:true,myBisDirty:false,
  localStorage:{setItem:()=>writes++,removeItem:()=>writes++},cloudWriteDb:async()=>writes++
 });
 await assert.rejects(replace(next,previous),/während der Sicherung geändert/);
 assert.equal(backups,1);assert.equal(writes,0);
});
