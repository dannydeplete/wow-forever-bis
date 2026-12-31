#!/usr/bin/env python3
"""Build a normalized, versioned data model for the WoW Forever BiS site.

The legacy data/current.json remains untouched and continues to drive the
existing UI. This file creates data/model.json as the canonical foundation for
future source merging, class/spec expansion, loot-matrix filters and profiles.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SOURCE_DEFINITIONS = {
    "wow-forever-bis-list": {
        "name": "WoW Forever BiS List",
        "kind": "bis-list",
        "url": "https://wowforeverbislist.com/raidp1/",
        "rankingType": "estimated-stat-weights",
        "note": "The source uses estimated stat weights and estimated effect values; the results are not fully validated in-game."
    },
    "legacy-bis-seed": {
        "name": "Legacy cached BiS snapshot",
        "kind": "legacy-cache",
        "url": None,
        "note": "Last-known-good cached rows retained without the retired external source link."
    },
    "wow-forever-kb": {
        "name": "WoW Forever Knowledge Base",
        "kind": "item-database",
        "url": "https://gblaku.github.io/wow-forever-kb/api/items.json",
    },
    "wowsims": {
        "name": "WoWSims Forever",
        "kind": "simulation-data",
        "url": "https://github.com/wowsims/forever",
    },
}

CLASS_IDS = {
    "Druide": "druid",
    "Schamane": "shaman",
    "Priester": "priest",
    "Magier": "mage",
    "Hexenmeister": "warlock",
    "Krieger": "warrior",
    "Jäger": "hunter",
    "Schurke": "rogue",
    "Paladin": "paladin",
}
CLASS_ENGLISH = {
    "Druide": "Druid",
    "Schamane": "Shaman",
    "Priester": "Priest",
    "Magier": "Mage",
    "Hexenmeister": "Warlock",
    "Krieger": "Warrior",
    "Jäger": "Hunter",
    "Schurke": "Rogue",
    "Paladin": "Paladin",
}
ROLE_BY_SPEC = {
    "balance druid": "dps",
    "elemental shaman": "dps",
    "shadow priest": "dps",
    "arcane mage": "dps",
    "fire mage": "dps",
    "frost mage": "dps",
    "frostfire mage": "dps",
    "affliction warlock": "dps",
    "demonology warlock": "dps",
    "destruction warlock": "dps",
}
SLOT_IDS = {
    "Kopf": "head",
    "Hals": "neck",
    "Schulter": "shoulder",
    "Rücken": "back",
    "Brust": "chest",
    "Handgelenke": "wrist",
    "Hände": "hands",
    "Taille": "waist",
    "Beine": "legs",
    "Füße": "feet",
    "Finger": "finger",
    "Schmuckstück": "trinket",
    "Waffenhand": "main-hand",
    "Nebenhand": "off-hand",
    "Distanz": "ranged",
    "Munition": "ammo",
    "Köcher": "quiver",
}
QUALITY_NAMES = {
    0: "Poor",
    1: "Common",
    2: "Uncommon",
    3: "Rare",
    4: "Epic",
    5: "Legendary",
    6: "Artifact",
    7: "Heirloom",
}


def clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").replace("\xa0", " ")).strip()


def normalize(value: Any) -> str:
    return clean(value).casefold().replace("’", "'")


def slug(value: Any) -> str:
    value = unicodedata.normalize("NFKD", clean(value))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return value or "unknown"


def class_variant(metadata, class_id, explicit_id):
    variants = [metadata, *metadata.get("alternateItems", {}).values()]
    matches = [v for v in variants if [normalize(c) for c in v.get("classes", [])] == [class_id]]
    if len(matches) != 1 or (explicit_id and clean(matches[0]["id"]) != clean(explicit_id)):
        raise ValueError(f"Unresolved class-specific reward for {class_id}: {explicit_id}")
    return matches[0]


def item_key(name: str, item_id: Any) -> str:
    numeric_id = clean(item_id)
    if numeric_id.isdigit():
        return f"item:{numeric_id}"
    digest = hashlib.sha256(normalize(name).encode("utf-8")).hexdigest()[:16]
    return f"item-name:{digest}"


def as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        values = re.split(r"[,;/|]", value)
    elif isinstance(value, (list, tuple, set)):
        values = list(value)
    else:
        values = [value]
    output = []
    for item in values:
        text = clean(item)
        if text and text not in output:
            output.append(text)
    return output


def source_for_url(url: str) -> str:
    if "wowforeverbislist.com" in url:
        return "wow-forever-bis-list"
    return "unknown"


def propagate_reviewed_corrections(item_map, corrections):
    """Preserve reviewed values/provenance on the exact normalized item."""
    by_id = defaultdict(list)
    for record in item_map.values():
        by_id[clean(record.get("itemId"))].append(record)
    for change in corrections:
        key, field, value = change["id"], change["field"], change["value"]
        targets = by_id[key]
        if len(targets) != 1 or normalize(targets[0]["name"]) != normalize(change["name"]):
            raise ValueError(f"Reviewed item missing or ambiguous in normalized model: {key}")
        target = targets[0]
        tooltip = target.get("tooltip") or {}
        tooltip_id = clean(tooltip.get("itemId"))
        if tooltip_id and tooltip_id != key:
            raise ValueError(f"Reviewed tooltip ID mismatch: {key}")
        actual = (tooltip.get("stats") or {}).get(field[6:]) if field.startswith("stats.") else tooltip.get(field)
        if actual != value or isinstance(actual, bool):
            raise ValueError(f"Reviewed field lost in normalized tooltip: {key}/{field}")
        model_field = {"itemLevel": "itemLevel", "slot": "catalogSlot"}.get(field)
        if model_field:
            target[model_field] = value
        target.setdefault("fieldSources", {})[model_field or field] = "reviewed-correction"
        target.setdefault("reviewedCorrections", []).append(change)


def propagate_reviewed_icons(item_map, overrides):
    """Apply the reviewed icon only to a unique, exact numeric model identity."""
    for entry in overrides:
        key, name = clean(entry.get("id")), normalize(entry.get("name"))
        targets = [row for row in item_map.values()
                   if clean(row.get("itemId")) == key or normalize(row.get("name")) == name]
        if len(targets) != 1 or clean(targets[0].get("itemId")) != key or normalize(targets[0].get("name")) != name:
            raise ValueError(f"Reviewed icon missing or ambiguous in normalized model: {key}")
        target = targets[0]
        tip_id = clean((target.get("tooltip") or {}).get("itemId"))
        if tip_id and tip_id != key:
            raise ValueError(f"Reviewed icon tooltip identity mismatch: {key}")
        target["icon"] = entry["icon"]
        target.setdefault("fieldSources", {})["icon"] = "reviewed-icon-override"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bis", default="data/current.json")
    parser.add_argument("--items", default="data/bis-items.json")
    parser.add_argument("--wowsims-presets", default="data/wowsims-presets.json")
    parser.add_argument("--catalog", default="data/class-spec-catalog.json")
    parser.add_argument("--output", default="data/model.json")
    args = parser.parse_args()

    bis_path = Path(args.bis)
    if not bis_path.exists():
        raise FileNotFoundError(f"BiS data file not found: {bis_path}")
    bis = json.loads(bis_path.read_text(encoding="utf-8"))
    rows = bis.get("data", [])
    if not isinstance(rows, list) or not rows:
        raise ValueError("BiS data must contain a non-empty 'data' array")

    catalog_path = Path(args.catalog)
    if not catalog_path.exists():
        raise FileNotFoundError(f"Class/spec catalog not found: {catalog_path}")
    class_spec_catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    catalog_classes = class_spec_catalog.get("classes", [])
    catalog_specs = class_spec_catalog.get("specs", [])
    if not catalog_classes or not catalog_specs:
        raise ValueError("Class/spec catalog must contain classes and specs")

    catalog_class_ids = {clean(record.get("id")) for record in catalog_classes}
    catalog_spec_lookup: dict[str, dict[str, Any]] = {}
    for catalog_spec in catalog_specs:
        catalog_spec_id = clean(catalog_spec.get("id"))
        catalog_class_id = clean(catalog_spec.get("classId"))
        if not catalog_spec_id or catalog_spec_id in catalog_spec_lookup:
            raise ValueError(f"Class/spec catalog has a missing or duplicate spec id: {catalog_spec_id!r}")
        if catalog_class_id not in catalog_class_ids:
            raise ValueError(f"Catalog spec {catalog_spec_id} references unknown class {catalog_class_id!r}")
        catalog_spec_lookup[catalog_spec_id] = catalog_spec

    DEFAULT_TRACK_BY_ROLE = {"dps": "damage", "tank": "tank", "healer": "healing"}

    item_metadata: dict[str, dict[str, Any]] = {}
    item_stat_display_rules: dict[str, Any] = {}
    reviewed_corrections: list[dict[str, Any]] = []
    reviewed_icons: list[dict[str, Any]] = []
    item_file = Path(args.items)
    if item_file.exists():
        payload = json.loads(item_file.read_text(encoding="utf-8"))
        reviewed_corrections = payload.get("reviewedCorrections", [])
        item_stat_display_rules = payload.get("statDisplayRules", {}) if isinstance(payload.get("statDisplayRules"), dict) else {}
        for item in payload.get("items", []):
            if (item.get("fieldSources") or {}).get("icon") == "reviewed-icon-override":
                reviewed_icons.append(item)
            name = clean(item.get("name"))
            if name:
                item_metadata.setdefault(normalize(name), item)

    for entry in reviewed_icons:
        if sum(normalize(other.get("name")) == normalize(entry.get("name")) for other in payload["items"]) != 1:
            raise ValueError("Reviewed icon has ambiguous metadata name")

    profiles: dict[str, dict[str, Any]] = {}
    classes: dict[str, dict[str, str]] = {}
    specs: dict[str, dict[str, str]] = {}
    factions: dict[str, dict[str, str]] = {}
    slot_names: dict[str, str] = {}
    item_map: dict[str, dict[str, Any]] = {}
    entries: list[dict[str, Any]] = []
    source_urls: dict[str, set[str]] = defaultdict(set)
    item_usage: Counter[str] = Counter()
    bis_track_usage: Counter[tuple[str, str]] = Counter()
    entry_ids: Counter[str] = Counter()

    meta = bis.get("meta", {}) if isinstance(bis.get("meta"), dict) else {}
    phase = clean(meta.get("phase")) or "Unspecified"
    active_source_id = clean(meta.get("sourceId"))
    if not active_source_id:
        active_source_id = (
            "wow-forever-bis-list"
            if any(source_for_url(clean(row.get("source"))) == "wow-forever-bis-list" for row in rows)
            else "legacy-bis-seed"
        )
    if active_source_id not in SOURCE_DEFINITIONS:
        raise ValueError(f"Unknown active BiS source id: {active_source_id!r}")
    data_source_name = clean(meta.get("provider")) or SOURCE_DEFINITIONS[active_source_id]["name"]
    data_source_updated = clean(meta.get("sourceUpdatedAt")) or None

    for row_index, row in enumerate(rows, start=1):
        name = clean(row.get("item"))
        slot_name = clean(row.get("slot"))
        class_name = clean(row.get("class"))
        spec_name = clean(row.get("spec"))
        faction_name = clean(row.get("faction")) or "Unknown"
        rank = row.get("rank")

        if not name or not slot_name or not class_name or not spec_name:
            raise ValueError(f"BiS row {row_index} is missing item, slot, class or spec")
        try:
            rank = int(rank)
        except (TypeError, ValueError):
            raise ValueError(f"BiS row {row_index} has an invalid rank: {rank!r}") from None
        if rank < 1:
            raise ValueError(f"BiS row {row_index} rank must be >= 1")

        faction_id = slug(faction_name)
        class_id = CLASS_IDS.get(class_name, slug(class_name))
        spec_id = clean(row.get("specId")) or slug(spec_name)
        catalog_spec = catalog_spec_lookup.get(spec_id, {})
        role = clean(catalog_spec.get("role")) or ROLE_BY_SPEC.get(normalize(spec_name), "unknown")
        gear_track_id = clean(row.get("gearTrackId")) or DEFAULT_TRACK_BY_ROLE.get(role, "unclassified")
        if role == "healer" and gear_track_id not in {"healing", "damage"}:
            raise ValueError(f"BiS row {row_index} has invalid healer gearTrackId: {gear_track_id!r}")
        profile_id = f"{faction_id}:{class_id}:{spec_id}"
        slot_id = SLOT_IDS.get(slot_name, slug(slot_name))
        source_url = clean(row.get("source"))
        source_id = source_for_url(source_url)
        if source_id == "unknown":
            source_id = "legacy-bis-seed" if not source_url else "unknown-source"
        if source_url:
            source_urls[source_id].add(source_url)

        factions.setdefault(faction_id, {"id": faction_id, "name": faction_name})
        classes.setdefault(class_id, {
            "id": class_id,
            "name": class_name,
            "englishName": CLASS_ENGLISH.get(class_name, class_name),
        })
        specs.setdefault(spec_id, {
            "id": spec_id,
            "name": spec_name,
            "classId": class_id,
            "role": role,
        })
        slot_names.setdefault(slot_id, slot_name)
        profiles.setdefault(profile_id, {
            "id": profile_id,
            "factionId": faction_id,
            "classId": class_id,
            "specId": spec_id,
            "className": class_name,
            "specName": spec_name,
            "role": role,
            "phase": phase,
            "sourceIds": [],
            "sourceUrls": [],
            "gearTrackIds": [],
            "entryCount": 0,
        })
        if gear_track_id not in profiles[profile_id]["gearTrackIds"]:
            profiles[profile_id]["gearTrackIds"].append(gear_track_id)
        bis_track_usage[(spec_id, gear_track_id)] += 1
        if source_id not in profiles[profile_id]["sourceIds"]:
            profiles[profile_id]["sourceIds"].append(source_id)
        if source_url and source_url not in profiles[profile_id]["sourceUrls"]:
            profiles[profile_id]["sourceUrls"].append(source_url)

        metadata = item_metadata.get(normalize(name), {})
        if metadata.get("requiresClass"):
            metadata = class_variant(metadata, class_id, row.get("itemId"))
        source_provenance = metadata.get("fieldSources", {})
        if (source_provenance.get("icon") == "reviewed-icon-override" and row.get("itemId")
                and clean(row.get("itemId")) != clean(metadata.get("id"))):
            raise ValueError("Reviewed icon conflicts with BiS item ID")
        stable_item_id = item_key(name, metadata.get("id") or row.get("itemId"))
        if stable_item_id not in item_map:
            quality = metadata.get("quality")
            if quality is None:
                quality = row.get("quality")
            try:
                quality_number = int(quality) if quality is not None else None
            except (TypeError, ValueError):
                quality_number = None

            icon = clean(metadata.get("icon") or row.get("icon"))
            item_id_value = clean(metadata.get("id") or row.get("itemId"))
            wowhead = clean(metadata.get("wowhead") or row.get("itemUrl"))
            item_class = clean(metadata.get("item_class"))
            subclass = clean(metadata.get("subclass"))
            item_slot = clean(metadata.get("slot"))
            item_classes = as_list(metadata.get("classes"))

            item_map[stable_item_id] = {
                "id": stable_item_id,
                "name": name,
                "normalizedName": normalize(name),
                "itemId": item_id_value or None,
                "quality": quality_number,
                "qualityName": clean(metadata.get("quality_name")) or (
                    QUALITY_NAMES.get(quality_number, "") if quality_number is not None else None
                ),
                "itemLevel": metadata.get("item_level"),
                "itemClass": item_class or None,
                "subclass": subclass or None,
                "catalogSlot": item_slot or None,
                "classRestrictions": item_classes,
                "icon": icon or None,
                "wowheadUrl": wowhead or None,
                "sourceSummary": clean(metadata.get("source_summary") or row.get("dropSource")) or None,
                "estimated": bool(metadata.get("estimated", False)),
                "bisSlots": [],
                "bisUsageCount": 0,
                "fieldSources": {
                    "name": source_id,
                    "itemId": source_provenance.get("id") or ("wow-forever-kb" if metadata.get("id") else source_id),
                    "quality": source_provenance.get("quality") or None,
                    "itemLevel": source_provenance.get("item_level") or None,
                    "itemClass": source_provenance.get("item_class") or None,
                    "subclass": source_provenance.get("subclass") or None,
                    "classRestrictions": source_provenance.get("classes") or None,
                    "icon": source_provenance.get("icon") or (source_id if row.get("icon") else None),
                    "wowheadUrl": source_provenance.get("wowhead") or ("wow-forever-kb" if metadata.get("wowhead") else source_id if row.get("itemUrl") else None),
                },
            }

        item_record = item_map[stable_item_id]
        if slot_id not in item_record["bisSlots"]:
            item_record["bisSlots"].append(slot_id)
        item_usage[stable_item_id] += 1
        profiles[profile_id]["entryCount"] += 1

        entry_id_base = f"{profile_id}:{slot_id}:{rank}:{stable_item_id}"
        entry_ids[entry_id_base] += 1
        entry_id = entry_id_base if entry_ids[entry_id_base] == 1 else f"{entry_id_base}:{entry_ids[entry_id_base]}"

        entries.append({
            "id": entry_id,
            "profileId": profile_id,
            "factionId": faction_id,
            "classId": class_id,
            "specId": spec_id,
            "gearTrackId": gear_track_id,
            "slotId": slot_id,
            "slotName": slot_name,
            "rank": rank,
            "itemId": stable_item_id,
            "note": clean(row.get("note")) or None,
            "source": {
                "id": source_id,
                "url": source_url or None,
                "updatedAt": data_source_updated,
            },
        })

    # Merge WoWSims gear items into the same shared item pool. Existing BiS
    # metadata wins; WoWSims fills missing fields and contributes source data.
    wowsims_payload: dict[str, Any] = {}
    wowsims_path = Path(args.wowsims_presets)
    if wowsims_path.exists():
        loaded_wowsims = json.loads(wowsims_path.read_text(encoding="utf-8"))
        if isinstance(loaded_wowsims, dict):
            wowsims_payload = loaded_wowsims

    item_by_normalized_name = {
        record["normalizedName"]: record
        for record in item_map.values()
        if record.get("normalizedName")
    }
    source_item_id_to_model_id: dict[str, str] = {}

    for upstream_item in wowsims_payload.get("items", []):
        try:
            upstream_id = str(int(upstream_item.get("id")))
        except (TypeError, ValueError):
            continue
        upstream_name = clean(upstream_item.get("name"))
        if not upstream_name:
            continue

        stable_id = f"item:{upstream_id}"
        target = item_map.get(stable_id)
        if target is None:
            possible_match = item_by_normalized_name.get(normalize(upstream_name))
            if possible_match and not clean(possible_match.get("itemId")):
                target = possible_match
            else:
                quality = upstream_item.get("quality")
                try:
                    quality_number = int(quality) if quality is not None else None
                except (TypeError, ValueError):
                    quality_number = None
                target = {
                    "id": stable_id,
                    "name": upstream_name,
                    "normalizedName": normalize(upstream_name),
                    "itemId": upstream_id,
                    "quality": quality_number,
                    "qualityName": QUALITY_NAMES.get(quality_number) if quality_number is not None else None,
                    "itemLevel": upstream_item.get("itemLevel"),
                    "itemClass": None,
                    "subclass": None,
                    "catalogSlot": None,
                    "classRestrictions": [],
                    "icon": upstream_item.get("icon"),
                    "wowheadUrl": f"https://www.wowhead.com/forever/item={upstream_id}",
                    "sourceSummary": None,
                    "estimated": False,
                    "bisSlots": [],
                    "bisUsageCount": 0,
                    "fieldSources": {
                        "name": "wowsims",
                        "itemId": "wowsims",
                        "quality": "wowsims" if quality_number is not None else None,
                        "itemLevel": "wowsims" if upstream_item.get("itemLevel") is not None else None,
                        "itemClass": None,
                        "subclass": None,
                        "classRestrictions": None,
                        "icon": "wowsims" if upstream_item.get("icon") else None,
                        "wowheadUrl": "wowsims",
                    },
                }
                item_map[stable_id] = target
                item_by_normalized_name.setdefault(normalize(upstream_name), target)

        if not clean(target.get("itemId")):
            target["itemId"] = upstream_id
            target.setdefault("fieldSources", {})["itemId"] = "wowsims"
        for model_field, upstream_field in (
            ("quality", "quality"),
            ("itemLevel", "itemLevel"),
            ("icon", "icon"),
        ):
            value = upstream_item.get(upstream_field)
            current_value = target.get(model_field)
            if value is not None and current_value in (None, "", []):
                target[model_field] = value
                target.setdefault("fieldSources", {})[model_field] = "wowsims"

        target.setdefault("fieldSources", {})
        target["wowsimsData"] = {
            "type": upstream_item.get("type"),
            "armorType": upstream_item.get("armorType"),
            "weaponType": upstream_item.get("weaponType"),
            "sources": upstream_item.get("sources", []),
            "setName": upstream_item.get("setName"),
            "setId": upstream_item.get("setId"),
        }
        source_item_id_to_model_id[upstream_id] = target["id"]

    # Replace upstream numeric item IDs in gear presets with references to the
    # canonical item pool. Preserve the upstream numeric ID for traceability.
    sim_presets = wowsims_payload.get("presets", [])
    for preset in sim_presets:
        preset_spec = catalog_spec_lookup.get(clean(preset.get("specId")))
        if not preset_spec or clean(preset_spec.get("classId")) != clean(preset.get("classId")):
            raise ValueError(f"WoWSims preset references unknown class/spec: {preset.get('classId')}/{preset.get('specId')}")
        preset_role = clean(preset_spec.get("role"))
        preset_track = clean(preset.get("gearTrackId"))
        if not preset_track:
            if preset_role == "healer":
                raise ValueError(f"Healer WoWSims preset {preset.get('id')} must declare gearTrackId explicitly")
            preset_track = DEFAULT_TRACK_BY_ROLE.get(preset_role, "unclassified")
            preset["gearTrackId"] = preset_track
        if preset_role == "healer":
            declared_tracks = {clean(track.get("id")) for track in preset_spec.get("gearTracks", [])}
            if preset_track not in declared_tracks:
                raise ValueError(f"Healer preset {preset.get('id')} references undeclared gear track {preset_track!r}")
        elif preset_track != DEFAULT_TRACK_BY_ROLE.get(preset_role, "unclassified"):
            raise ValueError(f"Preset {preset.get('id')} has gear track {preset_track!r} incompatible with role {preset_role!r}")
        expected_metric = {"healing": "healing-throughput", "damage": "dps", "tank": "tps"}.get(preset_track)
        if expected_metric and clean(preset.get("performanceMetric")) != expected_metric:
            raise ValueError(f"Preset {preset.get('id')} metric {preset.get('performanceMetric')!r} does not match gear track {preset_track!r}")
        preset["evidenceType"] = preset.get("evidenceType") or "static-gear-preset"
        preset["sourceRef"] = wowsims_payload.get("source", {}).get("sourceRef", "master")
        for gear_entry in preset.get("gear", []):
            upstream_id = clean(gear_entry.get("itemId"))
            if upstream_id:
                gear_entry["sourceItemId"] = upstream_id
                gear_entry["itemId"] = source_item_id_to_model_id.get(upstream_id)
            else:
                gear_entry["itemId"] = None
            if gear_entry.get("itemId"):
                gear_entry["resolved"] = True
            else:
                gear_entry["resolved"] = False

        for profile in profiles.values():
            if profile["classId"] == preset.get("classId") and profile["specId"] == preset.get("specId"):
                profile.setdefault("simPresetIds", []).append(preset.get("id"))

    for stable_id, count in item_usage.items():
        item_map[stable_id]["bisUsageCount"] = count

    # Attach the full Knowledge Base tooltip and loot-source records to each
    # canonical item. The metadata builder only emits items in the shared pool.
    tooltip_count = 0
    for item_record in item_map.values():
        metadata = item_metadata.get(normalize(item_record.get("name")))
        if not metadata:
            continue
        if metadata.get("strictVariant") and clean(item_record.get("itemId")) != clean(metadata.get("id")):
            metadata = metadata.get("alternateItems", {}).get(clean(item_record.get("itemId")))
            if not metadata:
                continue
        tooltip = metadata.get("tooltip")
        source_name = clean((tooltip or {}).get("dataSource")) or clean(metadata.get("fieldSources", {}).get("tooltip")) or "wow-forever-kb"
        metadata_item_id = clean(metadata.get("id"))
        canonical_item_id = clean(item_record.get("itemId"))
        if not canonical_item_id and metadata_item_id:
            item_record["itemId"] = metadata_item_id
            item_record.setdefault("fieldSources", {})["itemId"] = clean(metadata.get("fieldSources", {}).get("id")) or source_name
            canonical_item_id = metadata_item_id
        if isinstance(tooltip, dict) and tooltip:
            if metadata_item_id and canonical_item_id and metadata_item_id != canonical_item_id:
                if metadata.get("reviewedCorrections"):
                    raise ValueError(f"Reviewed tooltip would attach to wrong ID: {metadata_item_id} -> {canonical_item_id}")
                item_record.setdefault("fieldSources", {})["tooltipMatch"] = "exact-name-id-mismatch"
            elif metadata_item_id:
                item_record.setdefault("fieldSources", {})["tooltipMatch"] = "numeric-id"
            else:
                item_record.setdefault("fieldSources", {})["tooltipMatch"] = "exact-name"
            item_record["tooltip"] = tooltip
            item_record.setdefault("fieldSources", {})["tooltip"] = source_name
            tooltip_count += 1
        if not item_record.get("wowheadUrl") and metadata.get("wowhead"):
            item_record["wowheadUrl"] = metadata["wowhead"]
            item_record.setdefault("fieldSources", {})["wowheadUrl"] = clean(metadata.get("fieldSources", {}).get("wowhead")) or source_name
        if not item_record.get("icon") and metadata.get("icon"):
            item_record["icon"] = metadata["icon"]
            item_record.setdefault("fieldSources", {})["icon"] = "wowsims-or-kb"
        if item_record.get("quality") is None and metadata.get("quality") is not None:
            item_record["quality"] = metadata["quality"]
            item_record.setdefault("fieldSources", {})["quality"] = "wow-forever-kb"
        if item_record.get("itemLevel") is None and metadata.get("item_level") is not None:
            item_record["itemLevel"] = metadata["item_level"]
            item_record.setdefault("fieldSources", {})["itemLevel"] = "wow-forever-kb"
        if not item_record.get("itemClass") and metadata.get("item_class"):
            item_record["itemClass"] = metadata["item_class"]
            item_record.setdefault("fieldSources", {})["itemClass"] = "wow-forever-kb"
        if not item_record.get("subclass") and metadata.get("subclass"):
            item_record["subclass"] = metadata["subclass"]
            item_record.setdefault("fieldSources", {})["subclass"] = "wow-forever-kb"
        if not item_record.get("catalogSlot") and metadata.get("slot"):
            item_record["catalogSlot"] = metadata["slot"]
            item_record.setdefault("fieldSources", {})["catalogSlot"] = "wow-forever-kb"
        if not item_record.get("classRestrictions") and metadata.get("classes"):
            item_record["classRestrictions"] = metadata["classes"]
            item_record.setdefault("fieldSources", {})["classRestrictions"] = "wow-forever-kb"

    propagate_reviewed_icons(item_map, reviewed_icons)
    propagate_reviewed_corrections(item_map, reviewed_corrections)

    # Expand the class/spec directory independently of current BiS coverage.
    # This lets the site list every supported specialization before every
    # specialization has a fully curated gear source.
    bis_coverage: dict[str, dict[str, Any]] = {}
    for row in rows:
        spec_id = clean(row.get("specId")) or slug(row.get("spec"))
        faction_id = slug(row.get("faction") or "Unknown")
        source_id = source_for_url(clean(row.get("source"))) or "legacy-bis-seed"
        record = bis_coverage.setdefault(spec_id, {
            "status": "seed-data-present",
            "factions": [],
            "sourceIds": [],
            "entryCount": 0,
        })
        if faction_id not in record["factions"]:
            record["factions"].append(faction_id)
        if source_id not in record["sourceIds"]:
            record["sourceIds"].append(source_id)
        record["entryCount"] += 1

    preset_counts: Counter[tuple[str, str]] = Counter(
        (clean(preset.get("classId")), clean(preset.get("specId")))
        for preset in sim_presets
    )
    preset_track_counts: Counter[tuple[str, str, str]] = Counter(
        (clean(preset.get("classId")), clean(preset.get("specId")), clean(preset.get("gearTrackId")))
        for preset in sim_presets
    )

    class_roles: dict[str, set[str]] = defaultdict(set)
    for catalog_spec in catalog_specs:
        class_id = clean(catalog_spec.get("classId"))
        role = clean(catalog_spec.get("role"))
        if class_id and role:
            class_roles[class_id].add(role)

    for catalog_class in catalog_classes:
        class_id = clean(catalog_class.get("id"))
        if not class_id:
            continue
        existing = classes.get(class_id, {})
        classes[class_id] = {
            **existing,
            "id": class_id,
            "name": existing.get("name") or clean(catalog_class.get("name")),
            "englishName": clean(catalog_class.get("englishName")) or existing.get("englishName") or clean(catalog_class.get("name")),
            "roles": sorted(class_roles.get(class_id, set())),
        }

    for catalog_spec in catalog_specs:
        spec_id = clean(catalog_spec.get("id"))
        class_id = clean(catalog_spec.get("classId"))
        if not spec_id or not class_id:
            continue

        simulator = dict(catalog_spec.get("simulator") or {})
        imported_preset_count = preset_counts.get((class_id, spec_id), 0)
        simulator["importedPresetCount"] = imported_preset_count
        simulator["presetImportStatus"] = "imported" if imported_preset_count else "not-yet-imported"
        simulator["upstreamCommit"] = class_spec_catalog.get("generatedFrom", {}).get("commit")

        role = clean(catalog_spec.get("role")) or "unknown"
        faction_restriction = clean(catalog_spec.get("factionRestriction")).lower()
        if faction_restriction not in {"", "horde", "alliance"}:
            raise ValueError(
                f"Spec {spec_id} has invalid factionRestriction {faction_restriction!r}; "
                "expected 'horde', 'alliance', or an omitted value"
            )
        gear_tracks = json.loads(json.dumps(catalog_spec.get("gearTracks", [])))
        gear_track_ids = [clean(track.get("id")) for track in gear_tracks]
        if role == "healer" and set(gear_track_ids) != {"healing", "damage"}:
            raise ValueError(f"Healer spec {spec_id} must define exactly healing and damage gear tracks")
        if len(gear_track_ids) != len(set(gear_track_ids)):
            raise ValueError(f"Spec {spec_id} has duplicate gear track ids")
        for track in gear_tracks:
            track_id = clean(track.get("id"))
            track["bisCoverage"] = {
                "status": "seed-data-present" if bis_track_usage.get((spec_id, track_id), 0) else "not-yet-imported",
                "entryCount": bis_track_usage.get((spec_id, track_id), 0),
            }
            track["importedPresetCount"] = preset_track_counts.get((class_id, spec_id, track_id), 0)

        coverage = bis_coverage.get(spec_id, {
            "status": "not-yet-imported",
            "factions": [],
            "sourceIds": [],
            "entryCount": 0,
        })
        existing = specs.get(spec_id, {})
        specs[spec_id] = {
            **existing,
            "id": spec_id,
            "name": clean(catalog_spec.get("name")) or existing.get("name") or spec_id,
            "classId": class_id,
            "role": clean(catalog_spec.get("role")) or existing.get("role") or "unknown",
            "specializationType": clean(catalog_spec.get("specializationType")) or "talent-tree",
            "parentSpecId": catalog_spec.get("parentSpecId"),
            # Only explicit guide restrictions are carried through. Missing faction
            # rows in imported data describe coverage, not faction exclusivity.
            "factionRestriction": faction_restriction or None,
            "simulator": simulator,
            "gearTracks": gear_tracks,
            "bisCoverage": {
                **coverage,
                "factions": sorted(coverage.get("factions", [])),
                "sourceIds": sorted(coverage.get("sourceIds", [])),
            },
        }

    # Preserve any source-discovered spec that is not yet in the curated catalog.
    for spec_id, record in specs.items():
        if not record.get("bisCoverage"):
            record["bisCoverage"] = bis_coverage.get(spec_id, {
                "status": "not-yet-imported",
                "factions": [],
                "sourceIds": [],
                "entryCount": 0,
            })

    ordered_slots = []
    for index, (slot_id, slot_name) in enumerate(slot_names.items()):
        ordered_slots.append({"id": slot_id, "name": slot_name, "order": index})

    source_registry = {
        source_id: dict(definition)
        for source_id, definition in SOURCE_DEFINITIONS.items()
    }
    source_registry[active_source_id]["name"] = data_source_name
    source_registry[active_source_id]["phase"] = phase
    source_registry[active_source_id]["updatedAt"] = clean(meta.get("updatedAt")) or None
    source_registry[active_source_id]["sourceUpdatedAt"] = data_source_updated
    source_registry[active_source_id]["importStatus"] = "imported" if active_source_id == "wow-forever-bis-list" else "legacy-cache"
    wowsims_source = wowsims_payload.get("source", {})
    source_registry["wowsims"].update({
        "license": wowsims_source.get("license", "MIT"),
        "attributionRequired": wowsims_source.get("attributionRequired", True),
        "attributionUrl": wowsims_source.get("url", SOURCE_DEFINITIONS["wowsims"]["url"]),
        "sourceRef": wowsims_source.get("sourceRef"),
        "importedAt": wowsims_payload.get("generatedAt"),
        "presetCount": len(sim_presets),
        "importStatus": "imported" if sim_presets else "registered-only",
    })
    for source_id, urls in source_urls.items():
        source_registry.setdefault(source_id, {"name": source_id, "kind": "unknown"})
        source_registry[source_id]["profileUrls"] = sorted(urls)

    # Fail the build rather than publish broken references between collections.
    item_ids = set(item_map)
    profile_ids = set(profiles)
    invalid_bis_refs = [entry["id"] for entry in entries if entry["itemId"] not in item_ids]
    invalid_sim_refs = [
        f"{preset.get('id')}:{gear.get('slotKey')}"
        for preset in sim_presets
        for gear in preset.get("gear", [])
        if gear.get("itemId") is not None and gear["itemId"] not in item_ids
    ]
    invalid_profile_refs = [
        f"{profile_id}:{preset_id}"
        for profile_id, profile in profiles.items()
        for preset_id in profile.get("simPresetIds", [])
        if preset_id not in {preset.get("id") for preset in sim_presets}
    ]
    if invalid_bis_refs or invalid_sim_refs or invalid_profile_refs:
        raise ValueError(
            "Normalized model contains broken references: "
            f"BiS={invalid_bis_refs[:5]}, SimGear={invalid_sim_refs[:5]}, "
            f"ProfilePresets={invalid_profile_refs[:5]}"
        )

    model = {
        "schemaVersion": "1.1.0",
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "localization": {
            "defaultLocale": "de-DE",
            "fallbackLocale": "de-DE",
            "enabledLocales": ["de-DE"],
            "plannedLocales": ["en-US"],
            "status": "foundation-defined-not-yet-enabled",
            "strategy": "locale-keyed-interface-and-curated-labels",
            "preserveCanonicalNames": ["item", "boss", "encounter", "source"],
            "note": "The language switcher is a frontend milestone. Translations must use locale dictionaries and fall back to German; canonical item and source names are not machine-translated."
        },
        "game": {"id": "wow-forever", "name": "WoW Forever"},
        "catalog": {
            "schemaVersion": class_spec_catalog.get("schemaVersion", "1.0.0"),
            "source": class_spec_catalog.get("generatedFrom", {}),
            "roleDefinitions": class_spec_catalog.get("roleDefinitions", []),
            "note": "The catalog lists all class/spec and source-listed build variants independently of BiS data coverage. Simulator modules can serve multiple talent-tree specializations.",
        },
        "coverage": {
            "phase": phase,
            "scope": clean(meta.get("scope")) or "Current BiS source coverage",
            "factions": sorted(factions),
            "classCount": len(classes),
            "specCount": len(specs),
            "profileCount": len(profiles),
            "slotCount": len(ordered_slots),
            "bisEntryCount": len(entries),
            "bisItemCount": len(item_usage),
            "simPresetCount": len(sim_presets),
            "itemTooltipCount": sum(1 for item in item_map.values() if item.get("tooltip")),
            "knowledgeBaseTooltipCount": sum(1 for item in item_map.values() if item.get("tooltip", {}).get("dataSource") == "wow-forever-kb"),
            "wowsimsTooltipCount": sum(1 for item in item_map.values() if item.get("tooltip", {}).get("dataSource") == "wowsims"),
            "itemTooltipSourceCount": sum(len(item.get("tooltip", {}).get("sources", [])) for item in item_map.values()),
            "itemCount": len(item_map),
        },
        "sources": source_registry,
        "factions": sorted(factions.values(), key=lambda value: value["name"]),
        "classes": sorted(classes.values(), key=lambda value: value["name"]),
        "specs": sorted(specs.values(), key=lambda value: (value["classId"], value["name"])),
        "slots": ordered_slots,
        "profiles": sorted(profiles.values(), key=lambda value: (value["className"], value["specName"], value["factionId"])),
        "items": sorted(item_map.values(), key=lambda value: value["name"].casefold()),
        "bisEntries": entries,
        "simPresets": sim_presets,
        "simulationResults": [],
        "simulationResultsSchema": {
            "status": "not-yet-populated",
            "supportedMetrics": ["dps", "healing-throughput", "tps"],
            "requiredContext": [
                "profileId", "specId", "gearTrackId", "performanceMetric", "gearItemIds",
                "talents", "rotation", "encounter", "buffs", "debuffs", "consumables",
                "professions", "simulatorVersion", "iterations", "metricMean",
                "metricSpread", "simulatedAt",
            ],
            "note": "Damage and healing results use separate gear tracks and metric types. Static gear presets are not measured simulation results."
        },
        "itemStatDisplayRules": item_stat_display_rules,
        "itemTooltipSchema": {
            "preferredSource": "wow-forever-kb",
            "fallbackSource": "wowsims",
            "source": "wow-forever-kb-with-wowsims-fallback",
            "sourceItemsUrl": "https://gblaku.github.io/wow-forever-kb/api/items.json",
            "sourceDetailsUrl": "https://gblaku.github.io/wow-forever-kb/api/item_sources.json",
            "coverage": "only canonical items in the shared BiS/WoWSims item pool",
            "fields": ["binding", "slot", "armor", "stats", "otherStats", "effects", "itemSet", "requiredLevel", "requiredReputation", "sellPriceCopper", "sources", "estimated"],
            "note": "Knowledge Base is preferred; WoWSims tooltip data fills gaps for newer or extended items. Ambiguous names are never guessed. Missing values are omitted rather than inferred."
        },
        "legacy": {
            "currentDataPath": "data/current.json",
            "note": "The legacy file remains available while the frontend migrates to this normalized model.",
        },
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(model, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    temporary_path.replace(output_path)

    print(
        f"Built {output_path}: {len(entries)} BiS entries, {len(item_map)} items, "
        f"{len(profiles)} profiles, {len(classes)} classes, {len(specs)} specs, "
        f"{len(factions)} factions"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
