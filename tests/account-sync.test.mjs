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
