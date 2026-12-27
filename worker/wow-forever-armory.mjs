// Public WoW Forever Armory bridge for the static GitHub Pages frontend.
// No Battle.net credentials are required: this reads the public character page.
// The upstream page structure is unofficial and may change; keep parsing here.
const ARMORY_ORIGIN = "https://worldofwarcraft.blizzard.com";
const LOCALES = "en-gb";
const REGION_SET = new Set(["eu", "us", "kr", "tw"]);
const QUALITY = {
  POOR: 0, COMMON: 1, UNCOMMON: 2, RARE: 3, EPIC: 4,
  LEGENDARY: 5, ARTIFACT: 6, HEIRLOOM: 7,
};
const STAT_KEYS = {
  STRENGTH: "strength", AGILITY: "agility", STAMINA: "stamina",
  INTELLECT: "intellect", SPIRIT: "spirit", ATTACK_POWER: "attack_power",
  RANGED_ATTACK_POWER: "ranged_attack_power", SPELL_POWER: "spell_power",
  SPELL_DAMAGE: "spell_damage", SPELL_HEALING: "healing", HEALING: "healing",
  HIT_RATING: "hit", CRIT_RATING: "crit", HASTE_RATING: "haste",
  EXPERTISE_RATING: "expertise", DEFENSE_SKILL_RATING: "defense",
  DODGE_RATING: "dodge", PARRY_RATING: "parry", BLOCK_RATING: "block",
  BLOCK_VALUE: "block_value", ARMOR: "bonus_armor", MANA_REGEN: "mp5",
  MP5: "mp5", HEALTH_REGEN: "hp5", FIRE_RESISTANCE: "fire_res",
  FROST_RESISTANCE: "frost_res", NATURE_RESISTANCE: "nature_res",
  SHADOW_RESISTANCE: "shadow_res", ARCANE_RESISTANCE: "arcane_res",
  SPELL_PENETRATION: "spell_piercing",
};

function json(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Vary": "Origin",
      ...extraHeaders,
    },
  });
}

function clean(value) { return String(value ?? "").trim(); }
function regionValue(value) {
  const region = clean(value).toLowerCase();
  return REGION_SET.has(region) ? region : null;
}
function embeddedJson(html, regex) {
  const match = String(html || "").match(regex);
  if (!match) return null;
  try { return JSON.parse(match[1]); } catch { return null; }
}
function characterSlug(value) {
  return clean(value).normalize("NFKC").replace(/[\u2019']/g, "")
    .replace(/[^\p{L}\p{N}\s-]/gu, " ").trim().replace(/\s+/g, "-")
    .replace(/-+/g, "-").toLowerCase();
}

export function parseArmoryLink(value) {
  let parsed;
  try { parsed = new URL(value); } catch { return null; }
  if (parsed.hostname !== "worldofwarcraft.blizzard.com") return null;
  const segments = parsed.pathname.split("/").filter(Boolean);
  const foreverIndex = segments.indexOf("forever");
  if (foreverIndex < 0) return null;
  const region = regionValue(segments[foreverIndex + 1]);
  const armoryIndex = segments.indexOf("armory", foreverIndex + 2);
  if (!region || armoryIndex < 0 || segments[armoryIndex + 1] !== "character") return null;
  const slug = clean(decodeURIComponent(segments[armoryIndex + 2] || "")).toLowerCase();
  if (!slug || !/^[\p{L}\p{N}-]+$/u.test(slug)) return null;
  return { region, slug };
}

function iconOf(media) {
  return media?.content?.assets?.find((asset) => asset.key === "icon")?.value || null;
}
function displayText(value) { return value?.display_string || null; }
function parseNumber(value) {
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}
function parseGearStat(stat) {
  const enumName = clean(stat?.type?.type || stat?.type?.enum || stat?.type?.name)
    .toUpperCase().replace(/[^A-Z0-9]+/g, "_");
  const key = STAT_KEYS[enumName];
  const value = parseNumber(stat?.value?.value ?? stat?.value);
  return key && value !== null ? { key, value } : null;
}

function parseGearItem(gear) {
  const stats = {};
  const otherStats = [];
  for (const stat of gear?.stats || []) {
    const parsed = parseGearStat(stat);
    if (parsed) stats[parsed.key] = (stats[parsed.key] || 0) + parsed.value;
    else {
      const line = stat?.display?.display_string ||
        [stat?.type?.name, stat?.value?.value].filter((part) => part != null).join(": ");
      if (line) otherStats.push(line);
    }
  }
  const weapon = gear?.weapon;
  const weaponText = displayText(weapon?.damage) || "";
  const damageMatch = weaponText.match(/([\d,.]+)\s*[-–]\s*([\d,.]+)/);
  const qualityType = clean(gear?.quality?.type).toUpperCase();
  const enchantments = (gear?.enchantments || [])
    .map((enchant) => clean(enchant.display_string).replace(/^Enchanted:\s*/i, ""))
    .filter(Boolean);

  return {
    slot: clean(gear?.slot?.type),
    itemId: gear?.item?.id ?? gear?.id ?? null,
    name: clean(gear?.name || gear?.item?.name),
    quality: QUALITY[qualityType] ?? 2,
    qualityName: gear?.quality?.name || qualityType.toLowerCase() || null,
    itemLevel: parseNumber(gear?.level?.value ?? gear?.item_level ?? gear?.item?.level?.value ?? gear?.item?.level),
    icon: iconOf(gear?.media),
    binding: gear?.binding?.name || null,
    inventoryType: gear?.inventory_type?.name || null,
    itemClass: gear?.item_class?.name || null,
    subclass: gear?.is_subclass_hidden ? null : gear?.item_subclass?.name || null,
    slotName: gear?.slot?.name || null,
    armor: parseNumber(gear?.armor?.value),
    minDamage: damageMatch ? parseNumber(damageMatch[1].replace(/,/g, "")) : null,
    maxDamage: damageMatch ? parseNumber(damageMatch[2].replace(/,/g, "")) : null,
    weaponSpeed: displayText(weapon?.attack_speed),
    dps: displayText(weapon?.dps),
    stats,
    otherStats,
    enchants: enchantments,
    effects: enchantments.map((enchant) => "Enchanted: " + enchant),
    durability: displayText(gear?.durability),
    requirements: [
      displayText(gear?.requirements?.level),
      displayText(gear?.requirements?.playable_classes),
    ].filter(Boolean),
    sellPriceCopper: parseNumber(gear?.sell_price?.value),
  };
}

function parseCharacterStats(stats) {
  const result = {};
  const all = [
    ...(stats?.overview || []),
    ...(stats?.groups || []).flatMap((group) => group.stats || []),
    ...(stats?.basic?.primary || []),
    ...(stats?.basic?.secondary || []),
  ];
  for (const stat of all) {
    if (!stat?.enum || result[stat.enum]) continue;
    const value = stat.value || {};
    const entry = value.type === "RANGE"
      ? { min: value.min?.value ?? null, max: value.max?.value ?? null }
      : { value: value.value ?? null, percent: value.type === "PERCENTAGE" };
    if (stat.details?.type === "ENHANCED") entry.bonus = stat.details.bonus?.value ?? 0;
    entry.name = stat.name || stat.display?.display_string || stat.enum;
    entry.group = stat.group?.name || null;
    result[stat.enum] = entry;
  }
  return result;
}

function parseTalentTrees(specs) {
  return (specs || []).map((tree) => ({
    id: tree.id ?? null,
    name: tree.name || "Unbekannt",
    icon: tree.icon?.url || null,
    points: tree.spentPoints || 0,
    active: Boolean(tree.active),
    talents: (tree.talents || []).map((talent) => ({
      id: talent.id ?? null,
      name: talent.name || "Talent",
      icon: talent.icon?.url || null,
      rank: talent.rank || 1,
      description: talent.description || "",
    })),
  }));
}

function parseProfessions(professions) {
  const map = (list, kind) => (list || []).map((profession) => ({
    name: profession.name || "Unbekannt",
    kind,
    icon: profession.icon?.url || null,
    skill: profession.tiers?.[0]?.skillPoints ?? 0,
    max: profession.tiers?.[0]?.maxSkillPoints ?? 300,
  }));
  return [...map(professions?.primaries, "primary"), ...map(professions?.secondaries, "secondary")];
}

function parseCharacter(character, region) {
  const gear = Object.values(character.gear || {})
    .filter((item) => item?.slot?.type)
    .map(parseGearItem)
    .filter((item) => item.name || item.itemId);
  const talentTrees = parseTalentTrees(character.specs);
  const activeTree = talentTrees.find((tree) => tree.active) || null;
  const power = (character.stats?.basic?.primary || [])
    .map((stat) => stat.enum)
    .find((enumName) => ["MANA", "RAGE", "ENERGY", "FOCUS"].includes(enumName)) || "MANA";

  return {
    slug: character.slug,
    region,
    name: [character.name, character.surname].filter(Boolean).join(" "),
    forename: character.name || "",
    surname: character.surname || "",
    faction: character.faction?.name || character.faction?.slug || null,
    factionId: character.faction?.slug || null,
    race: character.race?.name || null,
    className: character.class?.name || null,
    gender: character.gender?.slug || null,
    level: Math.max(1, Math.min(60, Number(character.level) || 1)),
    ruleset: character.ruleset?.name || character.ruleset?.slug || null,
    rulesetId: character.ruleset?.slug || null,
    updatedAt: character.lastUpdatedTimestamp?.iso8601 || null,
    armoryUrl: ARMORY_ORIGIN + "/" + LOCALES + "/forever/" + region + "/armory/character/" + encodeURIComponent(character.slug) + "/",
    render: {
      background: character.render?.background?.url || character.render?.staticFallback?.url || null,
      foreground: character.render?.foreground?.url || character.media?.["main-raw"]?.url ||
        character.render?.foregroundFallback?.url || null,
    },
    pvp: {
      rank: Number(character.pvp?.rank?.value) || 0,
      honorableKills: Number(character.pvp?.honorableKills?.value) || 0,
    },
    gear,
    showRanged: character.showRangedSlot !== false,
    power,
    stats: parseCharacterStats(character.stats),
    talentTrees,
    activeTalentTree: activeTree?.name || null,
    professions: parseProfessions(character.professions),
    importedAt: new Date().toISOString(),
  };
}

function parseSearchCharacter(character, region) {
  return {
    slug: character.slug || character.character?.slug || null,
    region,
    name: [character.name, character.surname].filter(Boolean).join(" "),
    forename: character.name || "",
    surname: character.surname || "",
    race: character.race?.name || null,
    className: character.class?.name || null,
    faction: character.faction?.name || character.faction?.slug || null,
    level: Number(character.level) || null,
    ruleset: character.ruleset?.name || character.ruleset?.slug || null,
  };
}

async function fetchArmoryPage(url) {
  const response = await fetch(url, {
    headers: {
      "User-Agent": "Mozilla/5.0 (compatible; WoWForeverBiS/1.0; +https://github.com/dannydeplete/wow-forever-bis)",
      "Accept": "text/html,application/xhtml+xml",
      "Accept-Language": "en-GB,en;q=0.9",
    },
    signal: AbortSignal.timeout(12000),
    redirect: "follow",
  });
  if (!response.ok) {
    const error = new Error("Armory request failed with HTTP " + response.status);
    error.status = response.status;
    throw error;
  }
  return response.text();
}

async function cachedJson(cacheKey, ttlSeconds, ctx, loader) {
  const cache = globalThis.caches?.default;
  const request = new Request("https://wow-forever-bis-armory-cache.invalid/" + encodeURIComponent(cacheKey));
  if (cache) {
    const cached = await cache.match(request);
    if (cached) {
      const body = await cached.json();
      return json(body, 200, { "Cache-Control": "public, max-age=" + ttlSeconds });
    }
  }
  const body = await loader();
  const response = json(body, 200, { "Cache-Control": "public, max-age=" + ttlSeconds });
  if (cache && ctx?.waitUntil) ctx.waitUntil(cache.put(request, response.clone()));
  return response;
}

export async function searchArmory(regionInput, query) {
  const region = regionValue(regionInput);
  const search = clean(query);
  if (!region) throw new Error("Region muss EU, US, KR oder TW sein.");
  if (search.length < 3) throw new Error("Bitte mindestens drei Zeichen eingeben.");
  const url = ARMORY_ORIGIN + "/" + LOCALES + "/forever/" + region +
    "/armory?q=" + encodeURIComponent(search);
  const html = await fetchArmoryPage(url);
  const model = embeddedJson(html, /<script id="model">model = (\{[\s\S]*?\});?\s*<\/script>/s);
  const results = model?.categories?.find((category) => category.enum === "CHARACTER")?.results || [];
  return results.map((character) => parseSearchCharacter(character, region)).filter((character) => character.slug);
}

export async function loadArmoryCharacter(regionInput, slugInput) {
  const region = regionValue(regionInput);
  const slug = characterSlug(slugInput);
  if (!region) throw new Error("Region muss EU, US, KR oder TW sein.");
  if (!slug || !/^[\p{L}\p{N}-]+$/u.test(slug)) throw new Error("Charaktername oder Armory-Slug ist ungültig.");
  const url = ARMORY_ORIGIN + "/" + LOCALES + "/forever/" + region +
    "/armory/character/" + encodeURIComponent(slug);
  const html = await fetchArmoryPage(url);
  const state = embeddedJson(html, /var characterProfileInitialState = (\{[\s\S]*?\});\s*<\/script>/s);
  const character = state?.character;
  if (!character?.slug) {
    const error = new Error("Dieses Charakterprofil wurde im öffentlichen Armory nicht gefunden.");
    error.status = 404;
    throw error;
  }
  return parseCharacter(character, region);
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") {
      return new Response(null, {
        status: 204,
        headers: {
          "Access-Control-Allow-Origin": "*",
          "Access-Control-Allow-Methods": "GET, OPTIONS",
          "Access-Control-Allow-Headers": "Content-Type",
          "Access-Control-Max-Age": "86400",
        },
      });
    }
    if (request.method !== "GET") return json({ error: "Nur GET wird unterstützt." }, 405);
    if (url.pathname === "/health") {
      return json({ ok: true, service: "wow-forever-armory", regions: [...REGION_SET] });
    }
    try {
      if (url.pathname === "/search") {
        const region = regionValue(url.searchParams.get("region"));
        const query = clean(url.searchParams.get("q"));
        const key = "search:" + region + ":" + query.toLowerCase();
        return await cachedJson(key, 300, ctx, async () => ({
          region, query, results: await searchArmory(region, query),
        }));
      }
      if (url.pathname === "/profile") {
        const region = regionValue(url.searchParams.get("region"));
        const slug = clean(url.searchParams.get("slug"));
        const key = "profile:" + region + ":" + slug.toLowerCase();
        return await cachedJson(key, 900, ctx, async () => ({
          profile: await loadArmoryCharacter(region, slug),
        }));
      }
      return json({ error: "Unbekannte Route. Nutze /health, /search?region=eu&q=Name oder /profile?region=eu&slug=forename-surname." }, 404);
    } catch (error) {
      const status = error?.status === 404 ? 404 : error?.status === 403 ? 502 : 400;
      return json({ error: error?.message || "Armory-Import fehlgeschlagen." }, status);
    }
  },
};
