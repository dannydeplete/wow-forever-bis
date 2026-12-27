#!/usr/bin/env python3
"""Import the published WoWSims Forever gear presets into a compact data file.

This importer records gear presets only. It does not label those presets as
simulation-optimized BiS results. Upstream files are referenced for provenance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

RAW_ROOT = ""
SOURCE_REF = ""
DB_PATH = "assets/database/db.json"
SOURCE_URL = "https://github.com/wowsims/forever"
HEADERS = {"User-Agent": "WoWForeverBiS/1.0 (read-only WoWSims preset import)"}
TIMEOUT = (10, 60)

JSON_SLOT_ORDER = [
    "head", "neck", "shoulder", "back", "chest", "wrist", "hands", "waist",
    "legs", "feet", "finger1", "finger2", "trinket1", "trinket2",
    "main_hand", "off_hand", "ranged",
]
SLOT_IDS = {
    "head": "head", "neck": "neck", "shoulder": "shoulder", "back": "back",
    "chest": "chest", "wrist": "wrist", "hands": "hands", "waist": "waist",
    "legs": "legs", "feet": "feet", "finger1": "finger", "finger2": "finger",
    "trinket1": "trinket", "trinket2": "trinket", "main_hand": "main-hand",
    "off_hand": "off-hand", "ranged": "ranged",
}

# The manifest intentionally starts with the specs already represented by the
# first BiS source. More specs can be added without changing the model schema.
PRESETS = [
    # Defaults contain the Phase 1 gear + the simulation configuration.
    {"classId": "druid", "specId": "balance-druid", "specName": "Balance Druid",
     "path": "ui/specs/druid/balance/defaults.siml", "format": "siml-defaults",
     "name": "Phase 1 BiS", "group": "Balance", "tier": "raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/druid/balance/defaults.siml"},
    {"classId": "druid", "specId": "balance-druid", "specName": "Balance Druid",
     "path": "ui/specs/druid/balance/gear_sets/pre_raid.gear.siml", "format": "siml-gear",
     "name": "Pre-Raid BiS", "group": "Balance", "tier": "pre-raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/druid/balance/presets.ts"},

    {"classId": "shaman", "specId": "elemental-shaman", "specName": "Elemental Shaman",
     "path": "ui/specs/shaman/elemental/defaults.siml", "format": "siml-defaults",
     "name": "Phase 1 BiS", "group": "Elemental", "tier": "raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/shaman/elemental/defaults.siml"},
    {"classId": "shaman", "specId": "elemental-shaman", "specName": "Elemental Shaman",
     "path": "ui/specs/shaman/elemental/gear_sets/pre_raid.gear.siml", "format": "siml-gear",
     "name": "Pre-Raid BiS", "group": "Elemental", "tier": "pre-raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/shaman/elemental/presets.ts"},
    {"classId": "shaman", "specId": "elemental-shaman", "specName": "Elemental Shaman",
     "path": "ui/specs/shaman/elemental/gear_sets/pre_raid_budget.gear.siml", "format": "siml-gear",
     "name": "Pre-Raid Budget", "group": "Elemental", "tier": "budget", "phase": "Phase 1",
     "configurationPath": "ui/specs/shaman/elemental/presets.ts"},

    {"classId": "priest", "specId": "shadow-priest", "specName": "Shadow Priest",
     "path": "ui/specs/priest/dps/defaults.siml", "format": "siml-defaults",
     "name": "Phase 1 BiS", "group": "Shadow", "tier": "raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/priest/dps/defaults.siml"},
    {"classId": "priest", "specId": "shadow-priest", "specName": "Shadow Priest",
     "path": "ui/specs/priest/dps/gear_sets/pre_raid.gear.siml", "format": "siml-gear",
     "name": "Pre-Raid BiS", "group": "Shadow", "tier": "pre-raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/priest/dps/presets.ts"},

    # Mage gear sets are explicit JSON files with item IDs and enchant IDs.
    {"classId": "mage", "specId": "arcane-mage", "specName": "Arcane Mage",
     "path": "ui/specs/mage/dps/gear_sets/preraid.gear.json", "format": "json",
     "name": "Pre-Raid Arcane", "group": "Arcane", "tier": "pre-raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/mage/dps/presets.ts"},
    {"classId": "mage", "specId": "fire-mage", "specName": "Fire Mage",
     "path": "ui/specs/mage/dps/gear_sets/preraidFire.gear.json", "format": "json",
     "name": "Pre-Raid Fire", "group": "Fire", "tier": "pre-raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/mage/dps/presets.ts"},
    {"classId": "mage", "specId": "frost-mage", "specName": "Frost Mage",
     "path": "ui/specs/mage/dps/gear_sets/preraidFrost.gear.json", "format": "json",
     "name": "Pre-Raid Frost", "group": "Frost", "tier": "pre-raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/mage/dps/presets.ts"},
    {"classId": "mage", "specId": "arcane-mage", "specName": "Arcane Mage",
     "path": "ui/specs/mage/dps/gear_sets/raidArcane.gear.json", "format": "json",
     "name": "Raid Arcane", "group": "Arcane", "tier": "raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/mage/dps/presets.ts"},
    {"classId": "mage", "specId": "fire-mage", "specName": "Fire Mage",
     "path": "ui/specs/mage/dps/gear_sets/raidFire.gear.json", "format": "json",
     "name": "Raid Fire", "group": "Fire", "tier": "raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/mage/dps/presets.ts"},
    {"classId": "mage", "specId": "frost-mage", "specName": "Frost Mage",
     "path": "ui/specs/mage/dps/gear_sets/raidFrost.gear.json", "format": "json",
     "name": "Raid Frost", "group": "Frost", "tier": "raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/mage/dps/presets.ts"},

    # Warlock presets are grouped by build style and separately mark P1/pre-raid.
    {"classId": "warlock", "specId": "affliction-warlock", "specName": "Affliction Warlock",
     "path": "ui/specs/warlock/dps/gear_sets/aff_wrack_preraid.gear.json", "format": "json",
     "name": "Pre-Raid Affliction (Wrack)", "group": "Aff (Wrack)", "tier": "pre-raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/warlock/dps/presets.ts"},
    {"classId": "warlock", "specId": "affliction-warlock", "specName": "Affliction Warlock",
     "path": "ui/specs/warlock/dps/gear_sets/aff_wrack.gear.json", "format": "json",
     "name": "P1 Affliction (Wrack)", "group": "Aff (Wrack)", "tier": "raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/warlock/dps/presets.ts"},
    {"classId": "warlock", "specId": "demonology-warlock", "specName": "Demonology Warlock",
     "path": "ui/specs/warlock/dps/gear_sets/demo_fire_brand_preraid.gear.json", "format": "json",
     "name": "Pre-Raid Demonology (Fire Brand)", "group": "Demo (Fire Brand)", "tier": "pre-raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/warlock/dps/presets.ts"},
    {"classId": "warlock", "specId": "demonology-warlock", "specName": "Demonology Warlock",
     "path": "ui/specs/warlock/dps/gear_sets/demo_fire_brand.gear.json", "format": "json",
     "name": "P1 Demonology (Fire Brand)", "group": "Demo (Fire Brand)", "tier": "raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/warlock/dps/presets.ts"},
    {"classId": "warlock", "specId": "demonology-warlock", "specName": "Demonology Warlock",
     "path": "ui/specs/warlock/dps/gear_sets/demo_shadow_brand_preraid.gear.json", "format": "json",
     "name": "Pre-Raid Demonology (Shadow Brand)", "group": "Demo (Shadow Brand)", "tier": "pre-raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/warlock/dps/presets.ts"},
    {"classId": "warlock", "specId": "demonology-warlock", "specName": "Demonology Warlock",
     "path": "ui/specs/warlock/dps/gear_sets/demo_shadow_brand.gear.json", "format": "json",
     "name": "P1 Demonology (Shadow Brand)", "group": "Demo (Shadow Brand)", "tier": "raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/warlock/dps/presets.ts"},
    {"classId": "warlock", "specId": "destruction-warlock", "specName": "Destruction Warlock",
     "path": "ui/specs/warlock/dps/gear_sets/destro_preraid.gear.json", "format": "json",
     "name": "Pre-Raid Destruction", "group": "Destro", "tier": "pre-raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/warlock/dps/presets.ts"},
    {"classId": "warlock", "specId": "destruction-warlock", "specName": "Destruction Warlock",
     "path": "ui/specs/warlock/dps/gear_sets/destro.gear.json", "format": "json",
     "name": "P1 Destruction", "group": "Destro", "tier": "raid", "phase": "Phase 1",
     "configurationPath": "ui/specs/warlock/dps/presets.ts"},,

    # Additional active gear presets verified against the upstream presets.ts.
    # Excludes commented-out gear and one-item swaps; hunter sets keep their
    # upstream Weave/Turret/Melee group distinctions.
    {"classId":"hunter","specId":"survival-hunter","specName":"Survival Hunter","path":"ui/specs/hunter/dps/gear_sets/prebis_weave.gear.siml","format":"siml-gear","name":"Pre-BiS","group":"Weave","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"survival-hunter","specName":"Survival Hunter","path":"ui/specs/hunter/dps/gear_sets/prebis_weave_cheap.gear.siml","format":"siml-gear","name":"Pre-BiS (Cheap)","group":"Weave","tier":"budget","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"survival-hunter","specName":"Survival Hunter","path":"ui/specs/hunter/dps/gear_sets/prebis_turret.gear.siml","format":"siml-gear","name":"Pre-BiS","group":"Turret","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"survival-hunter","specName":"Survival Hunter","path":"ui/specs/hunter/dps/gear_sets/prebis_turret_cheap.gear.siml","format":"siml-gear","name":"Pre-BiS (Cheap)","group":"Turret","tier":"budget","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"beast-mastery-hunter","specName":"Beast Mastery Hunter","path":"ui/specs/hunter/dps/gear_sets/prebis_turret.gear.siml","format":"siml-gear","name":"Pre-BiS","group":"Turret","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"beast-mastery-hunter","specName":"Beast Mastery Hunter","path":"ui/specs/hunter/dps/gear_sets/prebis_turret_cheap.gear.siml","format":"siml-gear","name":"Pre-BiS (Cheap)","group":"Turret","tier":"budget","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"marksmanship-hunter","specName":"Marksmanship Hunter","path":"ui/specs/hunter/dps/gear_sets/prebis_turret.gear.siml","format":"siml-gear","name":"Pre-BiS","group":"Turret","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"marksmanship-hunter","specName":"Marksmanship Hunter","path":"ui/specs/hunter/dps/gear_sets/prebis_turret_cheap.gear.siml","format":"siml-gear","name":"Pre-BiS (Cheap)","group":"Turret","tier":"budget","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"survival-hunter","specName":"Survival Hunter","path":"ui/specs/hunter/dps/gear_sets/prebis_melee.gear.siml","format":"siml-gear","name":"Pre-BiS","group":"Melee","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"survival-hunter","specName":"Survival Hunter","path":"ui/specs/hunter/dps/gear_sets/prebis_melee_cheap.gear.siml","format":"siml-gear","name":"Pre-BiS (Cheap)","group":"Melee","tier":"budget","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"survival-hunter","specName":"Survival Hunter","path":"ui/specs/hunter/dps/gear_sets/bis_weave.gear.siml","format":"siml-gear","name":"BiS","group":"Weave","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"marksmanship-hunter","specName":"Marksmanship Hunter","path":"ui/specs/hunter/dps/gear_sets/bis_turret.gear.siml","format":"siml-gear","name":"BiS","group":"Turret","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"hunter","specId":"survival-hunter","specName":"Survival Hunter","path":"ui/specs/hunter/dps/gear_sets/bis_melee.gear.siml","format":"siml-gear","name":"BiS","group":"Melee","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/hunter/dps/presets.ts"},
{"classId":"rogue","specId":"combat-rogue","specName":"Combat Rogue","path":"ui/specs/rogue/dps/gear_sets/backstab/backstab_preraid.gear.json","format":"json","name":"Pre-raid","group":"Backstab","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/rogue/dps/presets.ts"},
{"classId":"rogue","specId":"combat-rogue","specName":"Combat Rogue","path":"ui/specs/rogue/dps/gear_sets/backstab/backstab.gear.json","format":"json","name":"BiS","group":"Backstab","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/rogue/dps/presets.ts"},
{"classId":"rogue","specId":"subtlety-rogue","specName":"Subtlety Rogue","path":"ui/specs/rogue/dps/gear_sets/hemo/hemo_preraid.gear.json","format":"json","name":"Pre-raid","group":"Hemorrhage","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/rogue/dps/presets.ts"},
{"classId":"rogue","specId":"subtlety-rogue","specName":"Subtlety Rogue","path":"ui/specs/rogue/dps/gear_sets/hemo/hemo.gear.json","format":"json","name":"BiS","group":"Hemorrhage","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/rogue/dps/presets.ts"},
{"classId":"rogue","specId":"assassination-rogue","specName":"Assassination Rogue","path":"ui/specs/rogue/dps/gear_sets/muti/muti_preraid.gear.json","format":"json","name":"Pre-raid","group":"Mutilate","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/rogue/dps/presets.ts"},
{"classId":"rogue","specId":"assassination-rogue","specName":"Assassination Rogue","path":"ui/specs/rogue/dps/gear_sets/muti/muti.gear.json","format":"json","name":"BiS","group":"Mutilate","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/rogue/dps/presets.ts"},
{"classId":"rogue","specId":"combat-rogue","specName":"Combat Rogue","path":"ui/specs/rogue/dps/gear_sets/sinister/sinister_preraid.gear.json","format":"json","name":"Pre-raid","group":"Sinister Strike","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/rogue/dps/presets.ts"},
{"classId":"rogue","specId":"combat-rogue","specName":"Combat Rogue","path":"ui/specs/rogue/dps/gear_sets/sinister/sinister_ar.gear.json","format":"json","name":"BiS","group":"Sinister Strike","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/rogue/dps/presets.ts"},
{"classId":"warrior","specId":"arms-warrior","specName":"Arms Warrior","path":"ui/specs/warrior/dps/gear_sets/prebis_arms.gear.json","format":"json","name":"Pre-BiS","group":"Arms","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/warrior/dps/presets.ts"},
{"classId":"warrior","specId":"arms-warrior","specName":"Arms Warrior","path":"ui/specs/warrior/dps/gear_sets/bis_arms.gear.json","format":"json","name":"BiS","group":"Arms","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/warrior/dps/presets.ts"},
{"classId":"warrior","specId":"fury-warrior","specName":"Fury Warrior","path":"ui/specs/warrior/dps/gear_sets/prebis_fury.gear.json","format":"json","name":"Pre-BiS","group":"Fury","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/warrior/dps/presets.ts"},
{"classId":"warrior","specId":"fury-warrior","specName":"Fury Warrior","path":"ui/specs/warrior/dps/gear_sets/bis_fury.gear.json","format":"json","name":"BiS","group":"Fury","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/warrior/dps/presets.ts"},
{"classId":"shaman","specId":"enhancement-shaman","specName":"Enhancement Shaman","path":"ui/specs/shaman/enhancement/defaults.siml","format":"siml-defaults","name":"Phase 1 BiS","group":"Enhancement","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/shaman/enhancement/defaults.siml"},
{"classId":"shaman","specId":"enhancement-shaman","specName":"Enhancement Shaman","path":"ui/specs/shaman/enhancement/gear_sets/pre_raid.gear.siml","format":"siml-gear","name":"Pre-Raid BiS","group":"Enhancement","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/shaman/enhancement/presets.ts"},
{"classId":"paladin","specId":"retribution-paladin","specName":"Retribution Paladin","path":"ui/specs/paladin/retribution/gear_sets/default.gear.siml","format":"siml-gear","name":"Pre-BiS","group":"Unsealed Wrath","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/paladin/retribution/presets.ts"},
{"classId":"paladin","specId":"retribution-paladin","specName":"Retribution Paladin","path":"ui/specs/paladin/retribution/gear_sets/holy_shock.gear.siml","format":"siml-gear","name":"Pre-BiS","group":"Holy Shock","tier":"pre-raid","phase":"Phase 1","configurationPath":"ui/specs/paladin/retribution/presets.ts"},
{"classId":"paladin","specId":"retribution-paladin","specName":"Retribution Paladin","path":"ui/specs/paladin/retribution/gear_sets/p1_holy_shock.gear.siml","format":"siml-gear","name":"P1 BiS","group":"Holy Shock","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/paladin/retribution/presets.ts"},
{"classId":"paladin","specId":"retribution-paladin","specName":"Retribution Paladin","path":"ui/specs/paladin/retribution/gear_sets/p1_unsealed_wrath.gear.siml","format":"siml-gear","name":"P1 BiS","group":"Unsealed Wrath","tier":"raid","phase":"Phase 1","configurationPath":"ui/specs/paladin/retribution/presets.ts"}
]


def fetch_text(path: str) -> str:
    last_error = None
    for attempt in range(5):
        try:
            response = requests.get(RAW_ROOT + path, headers=HEADERS, timeout=TIMEOUT)
            response.raise_for_status()
            return response.text
        except requests.RequestException as exc:
            last_error = exc
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status is not None and status not in {429, 500, 502, 503, 504}:
                break
            if attempt < 4:
                time.sleep(min(2 ** attempt, 12))
    raise RuntimeError(f"Unable to fetch WoWSims file {path}: {last_error}")


def clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").replace("\xa0", " ")).strip()


def slug(value: Any) -> str:
    value = unicodedata.normalize("NFKD", clean(value))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = value.replace("’", "").replace("'", "")
    return re.sub(r"[^a-zA-Z0-9]+", "_", value).strip("_").lower()


def parse_siml_gear(text: str, defaults_file: bool) -> list[dict[str, Any]]:
    lines = text.splitlines()
    gear_started = not defaults_file
    output = []
    for line in lines:
        stripped = line.strip()
        if defaults_file and stripped == "gear:":
            gear_started = True
            continue
        if not gear_started:
            continue
        if not stripped:
            if defaults_file and output:
                break
            continue
        if stripped.startswith("#") or stripped.startswith("//") or stripped == "siml 1":
            continue
        match = re.match(r"^\s*([a-zA-Z0-9_]+)\s+(.+?)\s*$", line)
        if not match:
            continue
        slot_key, value = match.groups()
        if slot_key not in SLOT_IDS:
            continue
        parts = [part.strip() for part in value.split(" + ") if part.strip()]
        if not parts:
            continue
        output.append({"slotKey": slot_key, "slotId": SLOT_IDS[slot_key],
                       "rawItemToken": parts[0], "modifiers": parts[1:]})
    return output


def index_items(items: list[dict[str, Any]]) -> tuple[dict[int, dict[str, Any]], dict[str, dict[str, Any]]]:
    by_id: dict[int, dict[str, Any]] = {}
    by_slug: dict[str, dict[str, Any]] = {}
    for item in items:
        try:
            item_id = int(item.get("id"))
        except (TypeError, ValueError):
            continue
        by_id[item_id] = item
        name_slug = slug(item.get("name"))
        if name_slug:
            by_slug.setdefault(name_slug, item)
    return by_id, by_slug


def resolve_siml_item(token: str, by_slug: dict[str, dict[str, Any]]) -> tuple[dict[str, Any] | None, str | None]:
    target = slug(token)
    if target in by_slug:
        return by_slug[target], None

    # Some gear names encode the item-level variant or random-enchant suffix.
    stripped = re.sub(r"_ilvl\d+$", "", target)
    if stripped in by_slug:
        return by_slug[stripped], target[len(stripped):].lstrip("_") or None

    candidates = [candidate for candidate in by_slug if target.startswith(candidate + "_")]
    if candidates:
        best = max(candidates, key=len)
        return by_slug[best], target[len(best):].lstrip("_") or None
    return None, None


def db_item_record(item: dict[str, Any]) -> dict[str, Any]:
    scaling = item.get("scalingOptions") or {}
    scale = scaling.get("0") or next(iter(scaling.values()), {})
    icon = clean(item.get("icon"))
    return {
        "id": int(item["id"]),
        "name": clean(item.get("name")),
        "quality": item.get("quality"),
        "itemLevel": scale.get("ilvl"),
        "requiredLevel": item.get("reqLvl"),
        "type": item.get("type"),
        "armorType": item.get("armorType"),
        "weaponType": item.get("weaponType"),
        "icon": (
            icon if icon.startswith(("http://", "https://")) else
            f"https://wow.zamimg.com/images/wow/icons/large/{icon}.jpg" if icon else None
        ),
        "sources": item.get("sources", []),
        "setName": item.get("setName"),
        "setId": item.get("setId"),
        "sourceId": "wowsims",
    }


def parse_preset(definition: dict[str, Any], text: str, by_id: dict[int, dict[str, Any]],
                 by_slug: dict[str, dict[str, Any]]) -> dict[str, Any]:
    gear = []
    if definition["format"] == "json":
        payload = json.loads(text)
        raw_items = payload.get("items", [])
        for index, raw in enumerate(raw_items):
            if index >= len(JSON_SLOT_ORDER):
                continue
            if not raw or not raw.get("id"):
                continue
            slot_key = JSON_SLOT_ORDER[index]
            try:
                item_id = int(raw["id"])
            except (TypeError, ValueError):
                continue
            db_item = by_id.get(item_id)
            gear.append({
                "slotKey": slot_key,
                "slotId": SLOT_IDS[slot_key],
                "itemId": item_id,
                "itemName": clean(db_item.get("name")) if db_item else None,
                "enchantId": raw.get("enchant"),
                "rawItemToken": None,
                "modifiers": [],
                "resolved": bool(db_item),
            })
    else:
        raw_gear = parse_siml_gear(text, definition["format"] == "siml-defaults")
        for raw in raw_gear:
            db_item, variant = resolve_siml_item(raw["rawItemToken"], by_slug)
            gear.append({
                **raw,
                "itemId": int(db_item["id"]) if db_item else None,
                "itemName": clean(db_item.get("name")) if db_item else None,
                "variant": variant,
                "enchantId": None,
                "resolved": bool(db_item),
            })

    resolved = sum(1 for entry in gear if entry.get("resolved"))
    config_text = text if definition["format"] == "siml-defaults" else ""
    duration_match = re.search(r"^\s*duration\s+(\d+)", config_text, re.M)
    iterations_match = re.search(r"^\s*sim:\s*iterations\s+(\d+)", config_text, re.M)
    zone_match = re.search(r"^\s*zone_id\s+(\d+)", config_text, re.M)
    target_level_match = re.search(r"^\s*targets\([^\n]*?level\s*=\s*(\d+)", config_text, re.M)
    spec_match = re.search(r"^\s*spec\s+([a-zA-Z0-9_]+)", config_text, re.M)
    talents_match = re.search(r'^\s*talents\s+"([^"]+)"', config_text, re.M)
    race_match = re.search(r"^\s*race\s+([a-zA-Z0-9_]+)", config_text, re.M)
    professions = re.findall(r"^\s*profession[12]\s+([a-zA-Z0-9_]+)", config_text, re.M)
    config_fingerprint = hashlib.sha256(config_text.encode("utf-8")).hexdigest() if config_text else None

    return {
        "id": "wowsims:" + definition["classId"] + ":" + definition["specId"] + ":" + slug(definition["name"]) + ":" + slug(definition["group"]),
        "classId": definition["classId"],
        "specId": definition["specId"],
        "specName": definition["specName"],
        "name": definition["name"],
        "group": definition["group"],
        "gearTrackId": definition.get("gearTrackId", "damage"),
        "performanceMetric": definition.get("performanceMetric", "dps"),
        "evidenceType": "static-gear-preset",
        "tier": definition["tier"],
        "phase": definition["phase"],
        "type": "community-simulator-gear-preset",
        "rankingClaim": False,
        "sourceId": "wowsims",
        "sourcePath": definition["path"],
        "sourceRef": SOURCE_REF,
        "sourceUrl": "https://github.com/wowsims/forever/blob/" + SOURCE_REF + "/" + definition["path"],
        "configurationPath": definition.get("configurationPath"),
        "configurationUrl": (
            "https://github.com/wowsims/forever/blob/" + SOURCE_REF + "/" + definition["configurationPath"]
            if definition.get("configurationPath") else None
        ),
        "format": definition["format"],
        "hasSimulationConfiguration": bool(config_text),
        "encounterDurationSeconds": int(duration_match.group(1)) if duration_match else None,
        "simulationIterations": int(iterations_match.group(1)) if iterations_match else None,
        "zoneId": int(zone_match.group(1)) if zone_match else None,
        "simulationConfiguration": ({
            "fingerprintSha256": config_fingerprint,
            "spec": spec_match.group(1) if spec_match else None,
            "talents": talents_match.group(1) if talents_match else None,
            "race": race_match.group(1) if race_match else None,
            "professions": professions,
            "targetLevel": int(target_level_match.group(1)) if target_level_match else None,
            "encounterDurationSeconds": int(duration_match.group(1)) if duration_match else None,
            "iterations": int(iterations_match.group(1)) if iterations_match else None,
            "zoneId": int(zone_match.group(1)) if zone_match else None,
        } if config_text else None),
        "gear": gear,
        "resolution": {
            "slotCount": len(gear),
            "resolvedItemCount": resolved,
            "unresolvedItemCount": len(gear) - resolved,
        },
        "note": "Upstream WoWSims gear preset; not a verified simulation-optimized BiS ranking.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/wowsims-presets.json")
    parser.add_argument("--timeout-retries", type=int, default=2)
    args = parser.parse_args()

    global RAW_ROOT, SOURCE_REF
    if len({(definition["classId"], definition["specId"], slug(definition["name"]), slug(definition["group"])) for definition in PRESETS}) != len(PRESETS):
        raise ValueError("PRESETS manifest contains duplicate preset identifiers")
    for definition in PRESETS:
        if definition["format"] not in {"json", "siml-gear", "siml-defaults"}:
            raise ValueError(f"Unknown preset format for {definition['path']}: {definition['format']}")
    last_ref_error = None
    for attempt in range(3):
        try:
            ref_result = subprocess.run(
                ["git", "ls-remote", "https://github.com/wowsims/forever.git", "refs/heads/master"],
                check=True,
                capture_output=True,
                text=True,
                timeout=60,
            )
            SOURCE_REF = clean(ref_result.stdout.split()[0] if ref_result.stdout.split() else "")
            if not re.fullmatch(r"[a-f0-9]{40}", SOURCE_REF):
                raise ValueError("git ls-remote did not return a valid WoWSims commit SHA")
            break
        except Exception as exc:
            last_ref_error = exc
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    if not SOURCE_REF:
        raise RuntimeError(f"Could not resolve a stable WoWSims commit SHA: {last_ref_error}")
    RAW_ROOT = f"https://raw.githubusercontent.com/wowsims/forever/{SOURCE_REF}/"

    db_text = None
    last_error = None
    for attempt in range(max(1, args.timeout_retries)):
        try:
            db_text = fetch_text(DB_PATH)
            break
        except Exception as exc:
            last_error = exc
            if attempt + 1 < args.timeout_retries:
                time.sleep(2 * (attempt + 1))
    if db_text is None:
        raise RuntimeError(f"Unable to fetch WoWSims item database: {last_error}")

    db_data = json.loads(db_text)
    db_items = db_data.get("items", [])
    by_id, by_slug = index_items(db_items)

    fetched: dict[str, str] = {}
    errors = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        future_map = {pool.submit(fetch_text, definition["path"]): definition for definition in PRESETS}
        for future in as_completed(future_map):
            definition = future_map[future]
            try:
                fetched[definition["path"]] = future.result()
            except Exception as exc:
                errors.append(f"{definition['path']}: {exc}")

    if errors:
        raise RuntimeError("WoWSims preset import aborted; no partial file written: " + "; ".join(errors))

    presets = [parse_preset(definition, fetched[definition["path"]], by_id, by_slug)
               for definition in PRESETS]
    if not presets or any(not preset["gear"] for preset in presets):
        raise ValueError("At least one WoWSims preset contained no usable gear entries")

    referenced_ids = {
        int(entry["itemId"])
        for preset in presets
        for entry in preset["gear"]
        if entry.get("itemId") is not None
    }
    imported_items = [
        db_item_record(by_id[item_id])
        for item_id in sorted(referenced_ids)
        if item_id in by_id
    ]

    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {
            "id": "wowsims",
            "name": "WoWSims Forever",
            "url": SOURCE_URL,
            "license": "MIT",
            "attributionRequired": True,
            "sourceRef": SOURCE_REF,
            "databasePath": DB_PATH,
        },
        "presetCount": len(presets),
        "itemCount": len(imported_items),
        "presets": presets,
        "items": imported_items,
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temporary_path.replace(output_path)

    unresolved_entries = [
        f"{preset['specName']} / {preset['name']} / {gear.get('slotKey')}: {gear.get('rawItemToken') or gear.get('itemId')}"
        for preset in presets
        for gear in preset["gear"]
        if not gear.get("resolved")
    ]
    unresolved = len(unresolved_entries)
    print(
        f"Imported {len(presets)} WoWSims presets with {len(imported_items)} unique items "
        f"from commit {SOURCE_REF}; {unresolved} gear slots need manual item resolution."
    )
    for entry in unresolved_entries:
        print("Unresolved WoWSims gear slot: " + entry)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
