import test from "node:test";
import assert from "node:assert/strict";
import worker, { loadArmoryCharacter, parseArmoryLink, searchArmory } from "../worker/wow-forever-armory.mjs";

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


test("parses a public character profile into sheet-ready fields", async () => {
  const previousFetch = globalThis.fetch;
  const mockCharacter = {
    slug: "lennart-mansdorf",
    name: "Lennart",
    surname: "Mansdorf",
    level: 60,
    faction: { slug: "horde", name: "Horde" },
    race: { name: "Troll" },
    class: { name: "Mage" },
    ruleset: { slug: "normal", name: "Normal" },
    gender: { slug: "male" },
    gear: {
      head: {
        id: 12345,
        slot: { type: "HEAD", name: "Head" },
        item: { id: 12345 },
        name: "Test Mage Hood",
        quality: { type: "EPIC", name: "Epic" },
        level: { value: 76 },
        media: { content: { assets: [{ key: "icon", value: "https://render.worldofwarcraft.com/test.jpg" }] } },
        stats: [{ type: { type: "INTELLECT", name: "Intellect" }, value: { value: 12 } }],
        enchantments: [{ display_string: "Enchanted: +20 Spell Power" }],
      },
    },
    specs: [{
      id: 1, name: "Arcane", active: true, spentPoints: 51,
      talents: [{ id: 10, name: "Arcane Focus", rank: 3, description: "Test talent" }],
    }],
    professions: {
      primaries: [{ name: "Tailoring", tiers: [{ skillPoints: 300, maxSkillPoints: 300 }] }],
      secondaries: [{ name: "Cooking", tiers: [{ skillPoints: 150, maxSkillPoints: 300 }] }],
    },
    stats: { basic: { primary: [{ enum: "MANA" }], secondary: [] }, overview: [] },
    render: {},
  };
  globalThis.fetch = async () => new Response(
    "var characterProfileInitialState = " + JSON.stringify({ character: mockCharacter }) + ";</script>",
    { status: 200, headers: { "Content-Type": "text/html" } },
  );
  try {
    const profile = await loadArmoryCharacter("eu", "Lennart Mansdorf");
    assert.equal(profile.name, "Lennart Mansdorf");
    assert.equal(profile.className, "Mage");
    assert.equal(profile.level, 60);
    assert.equal(profile.gear[0].slot, "HEAD");
    assert.equal(profile.gear[0].itemId, 12345);
    assert.equal(profile.gear[0].stats.intellect, 12);
    assert.equal(profile.gear[0].effects[0], "Enchanted: +20 Spell Power");
    assert.equal(profile.activeTalentTree, "Arcane");
    assert.equal(profile.professions[0].skill, 300);
    assert.equal(profile.professions[1].name, "Cooking");
  } finally {
    globalThis.fetch = previousFetch;
  }
});

test("searches a character by name and region", async () => {
  const previousFetch = globalThis.fetch;
  const model = {
    categories: [{
      enum: "CHARACTER",
      results: [{
        slug: "lennart-mansdorf",
        name: "Lennart",
        surname: "Mansdorf",
        level: 60,
        race: { name: "Troll" },
        class: { name: "Mage" },
        faction: { name: "Horde" },
        ruleset: { name: "Normal" },
      }],
    }],
  };
  globalThis.fetch = async () => new Response(
    '<script id="model">model = ' + JSON.stringify(model) + ';</script>',
    { status: 200, headers: { "Content-Type": "text/html" } },
  );
  try {
    const results = await searchArmory("eu", "Lennart Mansdorf");
    assert.equal(results.length, 1);
    assert.equal(results[0].slug, "lennart-mansdorf");
    assert.equal(results[0].region, "eu");
    assert.equal(results[0].className, "Mage");
  } finally {
    globalThis.fetch = previousFetch;
  }
});
