#!/usr/bin/env python3
"""Build a compact, enriched tooltip dataset for every item in the shared gear pool.

The dataset is scoped to the current BiS rows and imported WoWSims items. Full item
records and source/drop details are taken from the WoW Forever Knowledge Base API.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from source_diagnostics import source_snapshot, list_count, dictionary_count, tooltip_count, icon_evidence

KB_ITEMS_URL = "https://gblaku.github.io/wow-forever-kb/api/items.json"
KB_SOURCES_URL = "https://gblaku.github.io/wow-forever-kb/api/item_sources.json"
SIMS_URL = "https://raw.githubusercontent.com/wowsims/forever/master/assets/database/db.json"
LAST_VERIFIED_WOWSIMS_SOURCE_REF = "98b4a38efcd3cfe77dc5c8004c21ad26121eb413"
LAST_VERIFIED_SIM_TOOLTIPS_URL = (
    "https://raw.githubusercontent.com/wowsims/forever/"
    + LAST_VERIFIED_WOWSIMS_SOURCE_REF + "/assets/database/tooltips.json"
)
SIMS_TOOLTIPS_PATH = "tooltips.json"
SIMS_MECHANICS_PATH = "ui/sim/constants/mechanics.ts"
DEFAULT_RATING_PER_PERCENT = {
    "hit": 10, "crit": 14, "haste": 10, "expertise": 10,
    "dodge": 12, "parry": 15, "block": 5,
}
MECHANICS_CONSTANTS = {
    "hit": "HIT_RATING_PER_HIT_PERCENT",
    "crit": "CRIT_RATING_PER_CRIT_PERCENT",
    "haste": "HASTE_RATING_PER_HASTE_PERCENT",
    "expertise": "EXPERTISE_RATING_PER_EXPERTISE_PERCENT",
    "dodge": "DODGE_RATING_PER_DODGE_PERCENT",
    "parry": "PARRY_RATING_PER_PARRY_PERCENT",
    "block": "BLOCK_RATING_PER_BLOCK_PERCENT",
}
HEADERS = {"User-Agent": "WoWForeverBiS/1.0 (build-time item tooltip metadata)"}

STAT_FIELDS = (
    "agility", "strength", "stamina", "intellect", "spirit",
    "attack_power", "ranged_attack_power", "hit", "crit", "haste",
    "spell_power", "healing", "spell_damage", "mp5", "defense",
    "dodge", "parry", "block", "block_value", "bonus_armor",
    "fire_res", "frost_res", "nature_res", "shadow_res", "arcane_res", "expertise",
)


def normalize(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip()).casefold().replace("’", "'")


def fetch_json(url: str):
    last_error = None
    for attempt in range(3):
        try:
            response = requests.get(url, headers=HEADERS, timeout=(10, 90))
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(attempt + 1)
    print(f"Warning: could not fetch {url} after 3 attempts: {last_error}")
    return None


def fetch_text(url: str) -> str | None:
    last_error = None
    for attempt in range(3):
        try:
            response = requests.get(url, headers=HEADERS, timeout=(10, 90))
            response.raise_for_status()
            return response.text
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(attempt + 1)
    print(f"Warning: could not fetch {url} after 3 attempts: {last_error}")
    return None


def load_stat_display_rules(source_ref: str) -> dict[str, Any]:
    """Read the exact Forever rating conversions from the pinned WoWSims source."""
    url = f"https://raw.githubusercontent.com/wowsims/forever/{source_ref}/{SIMS_MECHANICS_PATH}"
    text = fetch_text(url)
    rules = dict(DEFAULT_RATING_PER_PERCENT)
    source_mode = "verified-fallback"
    missing = list(MECHANICS_CONSTANTS.values())
    if text:
        extracted = {}
        for stat, constant in MECHANICS_CONSTANTS.items():
            match = re.search(rf"export const {re.escape(constant)} = ([0-9]+(?:\.[0-9]+)?);", text)
            if match:
                extracted[stat] = float(match.group(1))
        if len(extracted) == len(MECHANICS_CONSTANTS):
            rules = {key: int(value) if float(value).is_integer() else value for key, value in extracted.items()}
            source_mode = "pinned-upstream-source"
            missing = []
        else:
            missing = [constant for stat, constant in MECHANICS_CONSTANTS.items() if stat not in extracted]
            print("Warning: incomplete WoWSims rating rules; using the last verified Forever values for: " + ", ".join(missing))
    else:
        print("Warning: WoWSims mechanics constants unavailable; using the last verified Forever rating values.")

    return {
        "ratingPerPercent": rules,
        "source": "wowsims-forever",
        "sourceRef": source_ref,
        "sourcePath": SIMS_MECHANICS_PATH,
        "sourceMode": source_mode,
        "missingSourceConstants": missing,
    }


def as_int(value: Any) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def as_float(value: Any) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def split_pipe(value: Any) -> list[str]:
    return [part.strip() for part in str(value or "").split(" | ") if part.strip()]


def class_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(part).strip() for part in value if str(part).strip()]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return []


def icon_url(value: Any) -> str:
    value = str(value or "").strip()
    if not value:
        return ""
    if value.startswith(("https://", "http://")):
        return value
    return "https://wow.zamimg.com/images/wow/icons/large/" + value + ".jpg"


def source_record(source: dict[str, Any]) -> dict[str, Any]:
    record = {
        "kind": str(source.get("kind") or ""),
        "sourceId": as_int(source.get("source_id")),
        "name": str(source.get("name") or "").strip(),
        "minLevel": as_int(source.get("min_level")),
        "maxLevel": as_int(source.get("max_level")),
        "zone": str(source.get("zone") or "").strip(),
        "extra": str(source.get("extra") or "").strip(),
        "chance": as_float(source.get("chance")),
        "wowhead": str(source.get("wowhead") or "").strip(),
    }
    return {key: value for key, value in record.items() if value not in (None, "", [])}



SIMS_STAT_FIELDS = {
    0: "strength", 1: "agility", 2: "stamina", 3: "intellect",
    4: "healing", 5: "spell_damage", 6: "arcane_damage", 7: "fire_damage",
    8: "frost_damage", 9: "holy_damage", 10: "nature_damage", 11: "shadow_damage",
    12: "spell_piercing", 13: "spirit", 14: "attack_power", 15: "ranged_attack_power",
    16: "feral_attack_power", 17: "hit", 18: "crit", 19: "haste",
    20: "armor_penetration", 21: "expertise", 22: "defense", 23: "block",
    24: "block_value", 25: "dodge", 26: "parry", 28: "bonus_armor",
    29: "health", 30: "mana", 31: "mp5", 32: "arcane_res", 33: "fire_res",
    34: "frost_res", 35: "nature_res", 36: "shadow_res", 37: "physical_damage",
    38: "armor_no_mods", 39: "hp5",
}
ITEM_SLOT_NAMES = {
    1:"Head", 2:"Neck", 3:"Shoulder", 4:"Shirt", 5:"Chest", 6:"Waist",
    7:"Legs", 8:"Feet", 9:"Wrist", 10:"Hands", 11:"Finger", 12:"Trinket",
    13:"Weapon", 14:"Ranged", 15:"Back", 16:"Back", 17:"Two-Hand",
    19:"Tabard", 20:"Chest", 21:"Main Hand", 22:"Off Hand", 23:"Held In Off-hand",
    24:"Ammo", 25:"Thrown", 26:"Ranged", 28:"Relic",
}
ARMOR_TYPE_NAMES = {1:"Cloth",2:"Leather",3:"Mail",4:"Plate"}
WEAPON_TYPE_NAMES = {1:"Axe",2:"Dagger",3:"Fist Weapon",4:"Mace",5:"Off-Hand",6:"Polearm",7:"Shield",8:"Staff",9:"Sword"}
RANGED_TYPE_NAMES = {1:"Bow",2:"Crossbow",3:"Gun",4:"Thrown",5:"Wand",6:"Idol",7:"Libram",8:"Totem",9:"Sigil"}
HAND_TYPE_NAMES = {1:"Main Hand",2:"One-Hand",3:"Off-Hand",4:"Two-Hand"}
BINDING_NAMES = {1:"Binds when picked up",2:"Binds when equipped",3:"Binds when used"}
EFFECT_TRIGGER_NAMES = {0:"Use",1:"Equip",2:"Chance on hit",6:"Teaches"}


def flatten_static_spell_description(spell: dict[str, Any]) -> str:
    """Return only fully static spell text; do not invent values for dynamic segments."""
    segments = spell.get("d")
    if isinstance(segments, str):
        return segments.strip()
    if isinstance(segments, list) and all(isinstance(part, str) for part in segments):
        return "".join(segments).strip()
    return ""


def wowsims_source_records(
    item: dict[str, Any],
    zones: dict[int, str],
    npcs: dict[int, str],
) -> list[dict[str, Any]]:
    result = []
    for source in item.get("sources", []) or []:
        if not isinstance(source, dict):
            continue
        for kind, details in source.items():
            if not isinstance(details, dict):
                continue
            npc_id = as_int(details.get("npcId"))
            zone_id = as_int(details.get("zoneId"))
            quest_id = as_int(details.get("id")) if kind == "quest" else None
            spell_id = as_int(details.get("spellId")) if kind == "crafted" else None
            source_id = npc_id or quest_id or spell_id
            zone = zones.get(zone_id, "") if zone_id is not None else ""
            name = (
                details.get("npcName")
                or details.get("otherName")
                or details.get("name")
                or (npcs.get(npc_id) if npc_id is not None else "")
                or ("World Drop" if kind == "drop" else "")
            )
            link = ""
            if kind in {"drop", "soldBy"} and npc_id is not None:
                link = f"https://www.wowhead.com/forever/npc={npc_id}"
            elif kind == "quest" and quest_id is not None:
                link = f"https://www.wowhead.com/forever/quest={quest_id}"
            elif kind == "crafted" and spell_id is not None:
                link = f"https://www.wowhead.com/forever/spell={spell_id}"
            record = {
                "kind": {"soldBy":"vendor"}.get(kind, kind),
                "sourceId": source_id,
                "name": str(name or "").strip(),
                "zone": zone,
                "wowhead": link,
            }
            result.append({key: value for key, value in record.items() if value not in (None, "", [])})
    return result


def wowsims_tooltip_record(
    item: dict[str, Any],
    item_tip: dict[str, Any],
    tooltip_spells: dict[str, Any],
    zones: dict[int, str],
    npcs: dict[int, str],
) -> dict[str, Any]:
    scaling = item.get("scalingOptions") or {}
    scale = scaling.get("0") or next(iter(scaling.values()), {}) or {}
    raw_stats = scale.get("stats") or {}
    stats = {}
    armor = None
    for stat_id, raw_value in raw_stats.items():
        value = as_float(raw_value)
        if value is None or value == 0:
            continue
        try:
            numeric_stat_id = int(stat_id)
        except (TypeError, ValueError):
            continue
        if numeric_stat_id == 27:
            armor = round(value)
        elif numeric_stat_id in SIMS_STAT_FIELDS:
            stats[SIMS_STAT_FIELDS[numeric_stat_id]] = round(value, 3)

    item_type = as_int(item.get("type")) or 0
    armor_type = as_int(item.get("armorType")) or 0
    weapon_type = as_int(item.get("weaponType")) or 0
    ranged_type = as_int(item.get("rangedWeaponType")) or 0
    hand_type = as_int(item.get("handType")) or 0
    if item_type == 14 and ranged_type in {6, 7, 8, 9}:
        slot = "Relic"
        item_class = "Relic"
        subclass = RANGED_TYPE_NAMES.get(ranged_type, "")
    elif item_type == 14:
        slot = "Ranged"
        item_class = "Ranged Weapon"
        subclass = RANGED_TYPE_NAMES.get(ranged_type, "")
    elif item_type == 13:
        slot = HAND_TYPE_NAMES.get(hand_type, "Weapon")
        item_class = "Weapon"
        subclass = WEAPON_TYPE_NAMES.get(weapon_type, "")
    else:
        slot = ITEM_SLOT_NAMES.get(item_type, "")
        item_class = "Armor" if armor_type else ""
        subclass = ARMOR_TYPE_NAMES.get(armor_type, "")

    effects = []
    for effect in item_tip.get("e", []) or []:
        if not isinstance(effect, list) or len(effect) < 2:
            continue
        trigger = as_int(effect[0])
        spell_id = as_int(effect[1])
        if spell_id is None:
            continue
        spell = tooltip_spells.get(str(spell_id), {})
        description = flatten_static_spell_description(spell if isinstance(spell, dict) else {})
        if not description:
            # Preserve the source-backed spell name, but never invent a tooltip sentence.
            description = str(spell.get("n") or "").strip() if isinstance(spell, dict) else ""
        if description:
            label = EFFECT_TRIGGER_NAMES.get(trigger, "Effect")
            effects.append(f"{label}: {description}")

    source_records = wowsims_source_records(item, zones, npcs)
    source_summary = " | ".join(
        f"{source.get('kind','').capitalize()}: {source.get('name','')}"
        + (f" ({source['zone']})" if source.get("zone") else "")
        for source in source_records
        if source.get("name")
    )
    item_id = as_int(item.get("id"))
    wowhead = f"https://www.wowhead.com/forever/item={item_id}" if item_id is not None else ""
    quality = as_int(item.get("quality"))
    result = {
        "itemId": item_id,
        "quality": quality,
        "qualityName": {0:"Poor",1:"Common",2:"Uncommon",3:"Rare",4:"Epic",5:"Legendary",6:"Artifact",7:"Heirloom"}.get(quality),
        "itemLevel": as_int(scale.get("ilvl")),
        "requiredLevel": as_int(item.get("reqLvl")),
        "itemClass": item_class,
        "subclass": subclass,
        "slot": slot,
        "bonding": BINDING_NAMES.get(as_int(item_tip.get("b"))),
        "isUnique": bool(item.get("unique")),
        "speed": as_float(item.get("weaponSpeed")),
        "minDamage": as_int(scale.get("weaponDamageMin")),
        "maxDamage": as_int(scale.get("weaponDamageMax")),
        "dps": as_float(scale.get("unroundedDps")),
        "dpsApprox": False,
        "armor": armor,
        "stats": stats,
        "otherStats": [],
        "effects": effects,
        "itemSet": str(item.get("setName") or "").strip(),
        "sellPriceCopper": as_int(item_tip.get("s")),
        "description": str(item_tip.get("f") or "").strip(),
        "sourceSummary": source_summary,
        "estimated": False,
        "sources": source_records,
        "wowhead": wowhead,
        "dataSource": "wowsims",
    }
    return {key: value for key, value in result.items() if value not in (None, "", [], {})}


def tooltip_record(item: dict[str, Any], sources: list[dict[str, Any]]) -> dict[str, Any]:
    stats = {}
    for key in STAT_FIELDS:
        value = as_int(item.get(key))
        if value not in (None, 0):
            stats[key] = value

    ordered_sources = sorted(
        sources,
        key=lambda source: (
            {"drop": 0, "quest": 1, "vendor": 2, "object": 3, "container": 4, "crafted": 5}.get(
                str(source.get("kind") or ""), 9
            ),
            -(as_float(source.get("chance")) or 0),
            str(source.get("name") or "").casefold(),
        ),
    )
    result = {
        "itemId": as_int(item.get("id")),
        "quality": as_int(item.get("quality")),
        "qualityName": str(item.get("quality_name") or "").strip(),
        "itemLevel": as_int(item.get("item_level")),
        "requiredLevel": as_int(item.get("required_level")),
        "itemClass": str(item.get("item_class") or "").strip(),
        "subclass": str(item.get("subclass") or "").strip(),
        "slot": str(item.get("slot") or "").strip(),
        "classes": class_list(item.get("classes")),
        "classMask": as_int(item.get("class_mask")),
        "bonding": str(item.get("bonding") or "").strip(),
        "isUnique": bool(as_int(item.get("is_unique")) or 0),
        "speed": as_float(item.get("speed")),
        "minDamage": as_int(item.get("min_damage")),
        "maxDamage": as_int(item.get("max_damage")),
        "dps": as_float(item.get("dps")),
        "dpsApprox": bool(as_int(item.get("dps_approx")) or 0),
        "armor": as_int(item.get("armor")),
        "stats": stats,
        "otherStats": split_pipe(item.get("other_stats")),
        "effects": split_pipe(item.get("effects")),
        "itemSet": str(item.get("item_set") or "").strip(),
        "requiredReputation": str(item.get("required_reputation") or "").strip(),
        "repRank": str(item.get("rep_rank") or "").strip(),
        "sellPriceCopper": as_int(item.get("sell_price_copper")),
        "buyPriceCopper": as_int(item.get("buy_price_copper")),
        "startsQuestId": as_int(item.get("starts_quest")),
        "description": str(item.get("description") or "").strip(),
        "sourceSummary": str(item.get("source_summary") or "").strip(),
        "sourceTypes": str(item.get("source_types") or "").strip(),
        "estimated": bool(as_int(item.get("estimated")) or 0),
        "sources": [source_record(source) for source in ordered_sources],
        "wowhead": str(item.get("wowhead") or "").strip(),
    }
    # Empty values are omitted to keep the published model small.
    return {
        key: value
        for key, value in result.items()
        if value not in (None, "", [], {})
    }


def source_policy(value):
    if (not isinstance(value, dict) or set(value) != {"version", "enableRaidDropMatch", "raidZones"}
            or type(value["version"]) is not int or value["version"] != 1
            or type(value["enableRaidDropMatch"]) is not bool
            or not isinstance(value["raidZones"], list) or not value["raidZones"]
            or not all(isinstance(z, str) and re.fullmatch(r"[A-Za-z][A-Za-z '’-]{0,62}[A-Za-z]", z)
                       for z in value["raidZones"])
            or len(set(z.casefold() for z in value["raidZones"])) != len(value["raidZones"])):
        raise ValueError("Invalid item source policy")
    return value


# Observed encounter labels in BiS vs the pinned WoWSims drop records.
RAID_SOURCES = {
    ("Hyjal Summit", "Kathris the Haunted"): ("Hyjal Summit", {"Kathris", "Kathris the Haunted"}),
    ("Hyjal Summit", "Tracker Stillwind"): ("Hyjal Summit", {"Tracker Stillwind"}),
    ("Barrow Deeps", "Ravus and Darlissa"): ("The Barrow Deeps", {"Ravus", "Darlissa"}),
    ("Barrow Deeps", "Sonya Darkhallow"): ("The Barrow Deeps", {"Cache of the Warden", "Sonya Darkhallow"}),
}


def raid_pair(policy, record, kb, sims, zones, npcs):
    """Split only a proven raid/craft pair within an exact-name group."""
    drops = record.get("bisDrops", set())
    if not policy["enableRaidDropMatch"] or kb or len(drops) != 1 or len(sims) != 2:
        return
    match = re.fullmatch(r"Drop: (.+) \(([^()]+)\)", next(iter(drops)))
    if not match or match[2] not in policy["raidZones"]:
        return
    zone, encounters = RAID_SOURCES.get((match[2], match[1]), (match[2], {match[1]}))
    ids = {str(s.get("id")) for s in sims}
    if len(ids) != 2 or not all(re.fullmatch(r"[1-9][0-9]{0,18}", v) for v in ids):
        return
    raid = crafted = None
    for sim in sims:
        sources = wowsims_source_records(sim, zones, npcs)
        if len(sources) != 1:
            return
        src = sources[0]
        cache = zone == "The Barrow Deeps" and src.get("name") == "Cache of the Warden"
        if (src.get("kind") == "drop" and src.get("zone") == zone
                and src.get("name") in encounters and (src.get("sourceId") or cache)):
            raid = sim
        elif src.get("kind") == "crafted" and src.get("sourceId"):
            crafted = sim
    if not raid or not crafted:
        return
    bis = record.get("bisIds", set()) - {""}
    presets = record.get("presetIds", set())
    if bis - {str(raid["id"])} or (presets and (not bis or presets != {str(crafted["id"])})):
        return
    return raid, crafted


# WoWSims equipment type numbers for these armor sets differ from inventory slots.
SET_SLOTS = {1:"Head", 3:"Shoulder", 5:"Chest", 6:"Wrist", 7:"Hands",
             8:"Waist", 9:"Legs", 10:"Feet"}
SET_NAMES = {"Beastmaster Armor", "The Five Thunders", "Darkmantle Armor",
             "Deathmist Raiment", "Feralheart Raiment", "Sorcerer's Regalia",
             "Soulforge Armor", "Vestments of the Virtuous"}


def set_variant(record, candidates, sims, sources, zones, npcs):
    """Return the primary source only when the requested version is unambiguous."""
    if len(candidates) != 1 or len(sims) != 1:
        return
    kb, sim = candidates[0], sims[0]
    old, new = str(kb.get("id")), str(sim.get("id"))
    if old == new or not all(re.fullmatch(r"[1-9][0-9]{0,18}", k) for k in (old, new)):
        return
    if (kb.get("item_set") not in SET_NAMES or sim.get("setName") != kb["item_set"]
            or not kb.get("slot") or SET_SLOTS.get(as_int(sim.get("type"))) != kb["slot"]):
        return
    bis = record.get("bisIds", set()) - {""}
    presets = record.get("presetIds", set())
    if presets and presets != {new}:
        return
    if bis:
        return "sim" if bis == {new} else None
    if not presets:
        return
    if "bisIds" not in record:
        return "sim"
    drops = record.get("bisDrops", set())
    if len(drops) != 1:
        return
    drop = next(iter(drops))
    if drop == "Vendor: Deliana (Ironforge)" and any(
            src.get("kind") == "vendor" and src.get("name") == "Deliana" and src.get("zone") == "Ironforge"
            for src in wowsims_source_records(sim, zones, npcs)):
        return "sim"
    if drop.startswith("Quest: ") and drop.endswith(" (Ironforge / Orgrimmar)"):
        title = drop[7:].removesuffix(" (Ironforge / Orgrimmar)")
        cities = {s.get("zone") for s in sources.get(old, []) if s.get("kind") == "quest"
                  and s.get("name") == title and s.get("source_id")}
        if {"Ironforge", "Orgrimmar"} <= cities and not any(
                s.get("kind") == "quest" for s in wowsims_source_records(sim, zones, npcs)):
            return "kb"


def kb_variant(item, sources):
    key = str(item["id"])
    tip = tooltip_record(item, sources.get(key, []))
    tip["dataSource"] = "wow-forever-kb"
    return {"name": item["name"], "id": int(key), "item_level": tip.get("itemLevel"),
            "slot": tip.get("slot"), "quality": tip.get("quality"), "classes": tip.get("classes", []),
            "item_class": tip.get("itemClass"), "subclass": tip.get("subclass"),
            "icon": icon_url(item.get("icon")), "tooltip": tip, "wowhead": tip.get("wowhead"),
            "fieldSources": {k:"wow-forever-kb" for k in ("id", "tooltip", "icon", "wowhead")}}


def scoped_shoulders(key, record, candidates, sims):
    # Wowhead Forever 18320 is Demondash (mail), despite a stale KB name.
    # Require explicit BiS evidence before selecting the raid variant.
    if key != "demonheart spaulders":
        return candidates, sims, []
    if set(record.get("bisIds", [])) - {""} != {"280882"}:
        raise ValueError("Demonheart raid identity changed; review BiS IDs")
    raid = [v for v in sims if str(v.get("id")) == "280882"]
    crafted = [v for v in sims if str(v.get("id")) == "273942"]
    if len(raid) > 1 or len(crafted) > 1:
        raise ValueError("Duplicate Demonheart variant")
    return [v for v in candidates if str(v.get("id")) == "280882"], raid, crafted


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bis", default="data/current.json")
    parser.add_argument("--wowsims-presets", default="data/wowsims-presets.json")
    parser.add_argument("--output", default="data/bis-items.json")
    args = parser.parse_args()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bis = json.loads(Path(args.bis).read_text(encoding="utf-8"))
    rows = bis.get("data", [])
    if not isinstance(rows, list) or not rows:
        raise ValueError("BiS data must contain a non-empty 'data' array")

    wowsims_payload = {}
    wowsims_path = Path(args.wowsims_presets)
    if wowsims_path.exists():
        loaded = json.loads(wowsims_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            wowsims_payload = loaded

    wanted: dict[str, dict[str, Any]] = {}
    bis_slots: dict[str, set[str]] = defaultdict(set)
    slot_conflicts = []
    fixed_armor_slots = {"Kopf":"Head", "Hals":"Neck", "Schulter":"Shoulder", "Rücken":"Back", "Brust":"Chest", "Handgelenke":"Wrist", "Hände":"Hands", "Taille":"Waist", "Beine":"Legs", "Füße":"Feet", "Finger":"Finger", "Schmuckstück":"Trinket"}
    bis_source = (bis.get("meta") or {}).get("sourceId") or "legacy-bis-seed"
    for row in rows:
        name = str(row.get("item") or "").strip()
        if name:
            record = wanted.setdefault(normalize(name), {"name": name, "fallback": {}, "sim": {}})
            record["fallback"] = row
            record.setdefault("bisDrops", set()).add(str(row.get("dropSource") or "").strip())
            record.setdefault("bisIds", set()).add(str(row.get("itemId") or ""))
            if row.get("slot"):
                bis_slots[normalize(name)].add(row["slot"])
    for item in wowsims_payload.get("items", []):
        name = str(item.get("name") or "").strip()
        if name:
            record = wanted.setdefault(normalize(name), {"name": name, "fallback": {}, "sim": {}})
            record["sim"] = item
            record.setdefault("presetIds", set()).add(str(item.get("id") or ""))

    source_health = {}
    kb_data, source_health["knowledgeBaseItems"] = source_snapshot(fetch_json, [KB_ITEMS_URL], list_count)
    kb_by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if isinstance(kb_data, list):
        for item in kb_data:
            name = str(item.get("name") or "").strip()
            if name:
                kb_by_name[normalize(name)].append(item)

    kb_sources, source_health["knowledgeBaseLoot"] = source_snapshot(fetch_json, [KB_SOURCES_URL], list_count)
    sources_by_item: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if isinstance(kb_sources, list):
        for source in kb_sources:
            item_id = as_int(source.get("item_id"))
            if item_id is not None:
                sources_by_item[str(item_id)].append(source)

    source_ref = str(wowsims_payload.get("source", {}).get("sourceRef") or "").strip()
    if not re.fullmatch(r"[a-f0-9]{40}", source_ref):
        # The preset importer can temporarily fail on GitHub raw-content 503s.
        # Keep the last verified immutable upstream snapshot instead of writing
        # an unversioned "master" ref into the model's tooltip rules.
        source_ref = LAST_VERIFIED_WOWSIMS_SOURCE_REF
        print("Warning: no current WoWSims preset snapshot; using last verified item-data revision " + source_ref)
    sims_base = f"https://raw.githubusercontent.com/wowsims/forever/{source_ref}/assets/database/"
    stat_display_rules = load_stat_display_rules(source_ref)
    sims_data, source_health["wowSimsItems"] = source_snapshot(fetch_json, [sims_base + "db.json", SIMS_URL], lambda value: dictionary_count(value, "items"))
    sims_tooltips, source_health["wowSimsTooltips"] = source_snapshot(fetch_json, [sims_base + SIMS_TOOLTIPS_PATH, LAST_VERIFIED_SIM_TOOLTIPS_URL], tooltip_count)
    source_health["wowSimsRatingRules"] = {"status": "available" if stat_display_rules["sourceMode"] == "pinned-upstream-source" else "fallback",
        "url": f"https://raw.githubusercontent.com/wowsims/forever/{source_ref}/{SIMS_MECHANICS_PATH}" if stat_display_rules["sourceMode"] == "pinned-upstream-source" else None,
        "records": len(stat_display_rules["ratingPerPercent"]), "sourceMode": stat_display_rules["sourceMode"], "attempts": []}
    if not isinstance(sims_tooltips, dict):
        print("Warning: WoWSims item tooltip index unavailable after retries; KB tooltips remain available.")

    sims_by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    sims_by_id: dict[str, dict[str, Any]] = {}
    zones: dict[int, str] = {}
    npcs: dict[int, str] = {}
    tooltip_spells = sims_tooltips.get("spells", {}) if isinstance(sims_tooltips, dict) else {}
    tooltip_items = sims_tooltips.get("items", {}) if isinstance(sims_tooltips, dict) else {}
    if isinstance(sims_data, dict):
        zones = {
            int(record["id"]): str(record.get("name") or "")
            for record in sims_data.get("zones", [])
            if record.get("id") is not None
        }
        npcs = {
            int(record["id"]): str(record.get("name") or "")
            for record in sims_data.get("npcs", [])
            if record.get("id") is not None
        }
        for item in sims_data.get("items", []):
            name = str(item.get("name") or "").strip()
            item_id = as_int(item.get("id"))
            if not name or item_id is None:
                continue
            sims_by_name[normalize(name)].append(item)
            sims_by_id[str(item_id)] = item

    # Imported gear presets supply authoritative numeric IDs, including for
    # names that are duplicated in the upstream database.
    for record in wanted.values():
        sim = record.get("sim") or {}
        item_id = as_int(sim.get("id"))
        if item_id is not None and str(item_id) in sims_by_id:
            record["sim"] = sims_by_id[str(item_id)]

    policy = source_policy(json.loads((Path(__file__).resolve().parents[1] / "data/item-source-policy.json").read_text(encoding="utf-8")))
    output = []
    kb_tooltip_count = 0
    wowsims_tooltip_count = 0
    tooltip_source_count = 0
    ambiguous_count = 0
    for key, wanted_record in sorted(wanted.items(), key=lambda pair: pair[1]["name"].casefold()):
        name = wanted_record["name"]
        fallback = wanted_record.get("fallback") or {}
        candidates = kb_by_name.get(key, [])
        sim_candidates = sims_by_name.get(key, [])
        candidates, sim_candidates, alternates = scoped_shoulders(key, wanted_record, candidates, sim_candidates)
        if key == "demonheart spaulders":
            fallback = dict(fallback, itemId="280882", itemUrl="https://www.wowhead.com/forever/item=280882")
        pair = raid_pair(policy, wanted_record, candidates, sim_candidates, zones, npcs)
        if pair:
            sim_candidates, alternates = [pair[0]], [pair[1]]
        selection = set_variant(wanted_record, candidates, sim_candidates, sources_by_item, zones, npcs)
        if selection == "sim":
            legacy, candidates = candidates[0], []
        elif selection == "kb":
            alternates, sim_candidates = sim_candidates, []
        preferred_ids = {
            str(value)
            for value in (
                as_int(fallback.get("itemId")),
                as_int(wanted_record.get("sim", {}).get("id")),
            )
            if value is not None
        }

        sim = next((candidate for candidate in sim_candidates if str(candidate.get("id")) in preferred_ids), None)
        if sim is None and len(sim_candidates) == 1:
            sim = sim_candidates[0]
        elif sim is None and len(sim_candidates) > 1:
            ambiguous_count += 1

        if sim is not None:
            preferred_ids.add(str(sim.get("id")))
        kb = next((candidate for candidate in candidates if str(candidate.get("id")) in preferred_ids), None)
        if kb is None and len(candidates) == 1:
            kb = candidates[0]
        elif kb is None and len(candidates) > 1:
            ambiguous_count += 1

        scaling = (sim or {}).get("scalingOptions", {})
        default_scale = scaling.get("0", {}) if isinstance(scaling, dict) else {}
        sim_item_tip = tooltip_items.get(str((sim or {}).get("id")), {}) if isinstance(tooltip_items, dict) else {}
        sim_tooltip = (
            wowsims_tooltip_record(sim, sim_item_tip, tooltip_spells, zones, npcs)
            if sim is not None else None
        )
        if selection == "sim":
            sim_tooltip["slot"] = SET_SLOTS[as_int(sim["type"])]
        kb_item_id = as_int((kb or {}).get("id"))
        sims_item_id = as_int((sim or {}).get("id"))
        source_rows = sources_by_item.get(str(kb_item_id), []) if kb_item_id is not None else []
        kb_tooltip = tooltip_record(kb, source_rows) if kb else None
        attribute_conflicts = []
        attribute_validation = "insufficient-sources"
        if kb_tooltip and sim_tooltip:
            if kb_item_id is None or sims_item_id is None or kb_item_id != sims_item_id:
                attribute_validation = "identity-mismatch"
            else:
                attribute_validation = "compared"
                def compare_attribute(field, left, right):
                    if isinstance(left, bool) or isinstance(right, bool):
                        return
                    if isinstance(left, (int, float)) and isinstance(right, (int, float)) and abs(left-right) > 0.01:
                        attribute_conflicts.append({"field": field, "knowledgeBase": left, "wowSims": right})
                for field in ("itemLevel", "requiredLevel", "armor", "speed", "minDamage", "maxDamage"):
                    compare_attribute(field, kb_tooltip.get(field), sim_tooltip.get(field))
                left_stats = kb_tooltip.get("stats") or {}
                right_stats = sim_tooltip.get("stats") or {}
                if isinstance(left_stats, dict) and isinstance(right_stats, dict):
                    for field in sorted(left_stats.keys() & right_stats.keys()):
                        compare_attribute("stats."+field, left_stats[field], right_stats[field])
        if kb_tooltip:
            tooltip = dict(kb_tooltip)
            # Knowledge Base stays authoritative, while WoWSims fills genuine
            # omissions for newer/extended item properties.
            for field in (
                "itemId","quality","qualityName","itemLevel","requiredLevel","itemClass","subclass",
                "slot","bonding","isUnique","speed","minDamage","maxDamage","dps","armor","stats",
                "otherStats","effects","itemSet","requiredReputation","repRank","sellPriceCopper",
                "description","sourceSummary","sources","wowhead",
            ):
                if tooltip.get(field) in (None, "", [], {}) and sim_tooltip and sim_tooltip.get(field) not in (None, "", [], {}):
                    tooltip[field] = sim_tooltip[field]
            tooltip["dataSource"] = "wow-forever-kb"
        else:
            tooltip = sim_tooltip

        quality = (kb or {}).get("quality", (sim or {}).get("quality", fallback.get("quality", 2)))
        level = (kb or {}).get("item_level", default_scale.get("ilvl", fallback.get("item_level", 0)))
        classes = class_list((kb or {}).get("classes")) or class_list(fallback.get("classes"))
        sim_source_summary = (sim_tooltip or {}).get("sourceSummary", "")
        source_summary = fallback.get("dropSource") or (kb or {}).get("source_summary", "") or sim_source_summary
        item_id = kb_item_id or as_int(fallback.get("itemId")) or sims_item_id
        raw_icon, evidence = icon_evidence(item_id, kb or {}, sim or {}, fallback,
            wanted_record.get("bisIds", set()), set() if pair or selection == "kb" else wanted_record.get("presetIds", set()), bis_source)
        if not item_id or evidence["conflict"]:
            # Preserve every same-name variant, including records omitted by name matching.
            evidence["variants"] = [
                {"id": str(record.get("id") or ""), "icon": str(record.get("icon") or ""),
                 "source": source}
                for source, records in (("kb", candidates), ("wowsims", sim_candidates))
                for record in records if normalize(record.get("name")) == key
            ]
        if tooltip:
            if kb_tooltip:
                kb_tooltip_count += 1
            elif sim_tooltip:
                wowsims_tooltip_count += 1
            tooltip_source_count += len(tooltip.get("sources", []))

        field_sources = {
            "id": "wow-forever-kb" if kb_item_id is not None else (bis_source if fallback.get("itemId") else "wowsims" if sims_item_id is not None else None),
            "quality": "wow-forever-kb" if (kb or {}).get("quality") is not None else ("wowsims" if (sim or {}).get("quality") is not None else None),
            "item_level": "wow-forever-kb" if (kb or {}).get("item_level") is not None else ("wowsims" if default_scale.get("ilvl") is not None else None),
            "item_class": "wow-forever-kb" if (kb or {}).get("item_class") else ("wowsims" if (sim or {}).get("type") is not None else None),
            "subclass": "wow-forever-kb" if (kb or {}).get("subclass") else ("wowsims" if (sim or {}).get("armorType") is not None else None),
            "slot": "wow-forever-kb" if (kb or {}).get("slot") else ("wowsims" if (sim or {}).get("type") is not None else None),
            "classes": "wow-forever-kb" if (kb or {}).get("classes") else None,
            "icon": evidence["source"],
            "wowhead": "wow-forever-kb" if (kb or {}).get("wowhead") else (bis_source if fallback.get("itemUrl") else "wowsims" if sims_item_id is not None else None),
            "tooltip": (tooltip or {}).get("dataSource") if tooltip else None,
            "tooltipMatch": "numeric-id" if kb_item_id is not None or sims_item_id is not None else "exact-name",
        }
        effective_slot = (kb or {}).get("slot") or (tooltip or {}).get("slot", "")
        observed_slots = bis_slots.get(normalize(name), set())
        if len(observed_slots) == 1:
            expected_slot = fixed_armor_slots.get(next(iter(observed_slots)))
            if expected_slot and effective_slot != expected_slot:
                slot_conflicts.append({"name": name, "id": item_id, "original": effective_slot, "expected": expected_slot})
                # Explicit, consistent BiS equipment positions override the ambiguous simulator enum.
                effective_slot = expected_slot
                if tooltip:
                    tooltip = dict(tooltip, slot=expected_slot)
                field_sources["slot"] = "consistent-bis-slot"
        output.append({
            "name": name,
            "id": item_id or "",
            "quality": quality,
            "quality_name": (kb or {}).get("quality_name", (sim or {}).get("qualityName", "")),
            "item_level": level,
            "item_class": (kb or {}).get("item_class", (sim or {}).get("typeName", "")),
            "subclass": (kb or {}).get("subclass", ""),
            "slot": effective_slot,
            "classes": classes,
            "icon": icon_url(raw_icon),
            "iconEvidence": evidence,
            "wowhead": (kb or {}).get("wowhead") or fallback.get("itemUrl") or ((tooltip or {}).get("wowhead", "")),
            "source_summary": source_summary,
            "estimated": (kb or {}).get("estimated", 0),
            "tooltip": tooltip,
            "fieldSources": {key: value for key, value in field_sources.items() if value},
            "attributeValidation": {"status": attribute_validation, "conflicts": attribute_conflicts},
        })
        if pair:
            output[-1]["identityResolution"] = {
                "rule": "raid-drop-vs-craft", "drop": next(iter(wanted_record["bisDrops"])),
                "alternatePresets": sorted(wanted_record.get("presetIds", set()))}
        if selection:
            output[-1]["identityResolution"] = {"rule": "equipment-set", "primary": selection,
                "alternatePresets": sorted(wanted_record["presetIds"]) if selection == "kb" else []}
            if selection == "sim":
                output[-1]["alternateItems"] = {str(legacy["id"]): kb_variant(legacy, sources_by_item)}
                output[-1]["item_class"] = tooltip.get("itemClass", "")
                output[-1]["subclass"] = tooltip.get("subclass", "")
        if key == "demonheart spaulders" or pair or selection:
            output[-1]["strictVariant"] = True
            if key == "demonheart spaulders":
                output[-1]["classes"] = ["Warlock"]
                if tooltip:
                    tooltip["classes"] = ["Warlock"]
            for other in alternates:
                other_id = str(other["id"])
                other_tip = wowsims_tooltip_record(other, tooltip_items.get(other_id, {}), tooltip_spells, zones, npcs)
                other_tip["slot"] = effective_slot
                if key == "demonheart spaulders":
                    other_tip["classes"] = ["Warlock"]
                output[-1].setdefault("alternateItems", {})[other_id] = {
                    "name": name, "id": int(other_id), "item_level": other_tip.get("itemLevel"),
                    "slot": effective_slot, "quality": other.get("quality"), "classes": other_tip.get("classes", []),
                    "icon": icon_url(other.get("icon")), "tooltip": other_tip, "wowhead": other_tip.get("wowhead"),
                    "fieldSources": {"id":"wowsims", "tooltip":"wowsims", "icon":"wowsims"}}
        if key == "royal seal of eldre'thalas":
            # Never transfer one class's quest reward to all other classes.
            seal = output[-1]
            seal["strictVariant"] = seal["requiresClass"] = True
            seal["alternateItems"] = {str(v["id"]): kb_variant(v, sources_by_item)
                                      for v in candidates if str(v["id"]) != str(item_id)}
            if kb_tooltip:
                seal["tooltip"] = kb_variant(kb, sources_by_item)["tooltip"]
        if name.casefold() == "idol of the wild court":
            details = tooltip or {}
            print(
                "Tooltip spot-check Idol of the Wild Court: "
                f"itemId={item_id}, source={details.get('dataSource')}, "
                f"itemLevel={details.get('itemLevel')}, effects={len(details.get('effects', []))}, "
                f"sources={len(details.get('sources', []))}"
            )

    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "statDisplayRules": stat_display_rules,
        "itemCount": len(output),
        "tooltipItemCount": kb_tooltip_count + wowsims_tooltip_count,
        "knowledgeBaseTooltipCount": kb_tooltip_count,
        "wowsimsTooltipCount": wowsims_tooltip_count,
        "sourceRowCount": tooltip_source_count,
        "ambiguousItemNames": ambiguous_count,
        "slotCorrections": slot_conflicts,
        "sourcePolicy": policy,
        "sourceHealth": source_health,
        "sources": {
            "items": source_health["knowledgeBaseItems"]["url"],
            "itemSources": source_health["knowledgeBaseLoot"]["url"],
            "icons": source_health["wowSimsItems"]["url"],
            "wowsimsTooltips": source_health["wowSimsTooltips"]["url"],
            "wowsimsPresetCommit": source_ref,
        },
        "items": output,
    }
    output_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with_icons = sum(bool(item["icon"]) for item in output)
    print(
        f"Built {output_path}: {len(output)} shared items, {with_icons} with icons, "
        f"{kb_tooltip_count} Knowledge Base tooltips + {wowsims_tooltip_count} WoWSims fallback tooltips, "
        f"{tooltip_source_count} source rows, {ambiguous_count} ambiguous source/name matches left unmatched"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
