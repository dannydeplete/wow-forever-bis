import test from "node:test";
import assert from "node:assert/strict";
import worker, { parseArmoryLink } from "../worker/wow-forever-armory.mjs";

test("parses public Forever Armory URLs", () => {
  assert.deepEqual(
    parseArmoryLink("https://worldofwarcraft.blizzard.com/en-gb/forever/eu/armory/character/lennart-mansdorf/"),
    { region: "eu", slug: "lennart-mansdorf" },
  );
  assert.deepEqual(
    parseArmoryLink("https://worldofwarcraft.blizzard.com/en-us/forever/us/armory/character/arcane-mage"),
    { region: "us", slug: "arcane-mage" },
  );
});

test("rejects links outside the public Forever Armory", () => {
  assert.equal(parseArmoryLink("https://worldofwarcraft.blizzard.com/en-us/character/us/123"), null);
  assert.equal(parseArmoryLink("https://example.com/eu/armory/character/test"), null);
  assert.equal(parseArmoryLink("not a url"), null);
});

test("health route reports available regions without calling Blizzard", async () => {
  const response = await worker.fetch(new Request("https://worker.test/health"), {}, {});
  assert.equal(response.status, 200);
  const body = await response.json();
  assert.equal(body.ok, true);
  assert.deepEqual(body.regions.sort(), ["eu", "kr", "tw", "us"]);
});

test("invalid name-search region is rejected before an upstream request", async () => {
  const response = await worker.fetch(
    new Request("https://worker.test/search?region=realm&q=Test%20Name"),
    {},
    {},
  );
  assert.equal(response.status, 400);
  const body = await response.json();
  assert.match(body.error, /Region/);
});

test("OPTIONS request exposes the public CORS contract", async () => {
  const response = await worker.fetch(new Request("https://worker.test/profile", { method: "OPTIONS" }), {}, {});
  assert.equal(response.status, 204);
  assert.equal(response.headers.get("Access-Control-Allow-Origin"), "*");
});
