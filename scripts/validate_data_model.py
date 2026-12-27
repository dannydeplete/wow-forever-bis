#!/usr/bin/env python3
"""Validate cross-references and role-specific gear tracks in the normalized model."""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


def unique_index(records: list[dict[str, Any]], label: str) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for record in records:
        identifier = str(record.get("id") or "")
        if not identifier:
            raise ValueError(f"{label} record is missing an id")
        if identifier in result:
            raise ValueError(f"Duplicate {label} id: {identifier}")
        result[identifier] = record
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="data/model.json")
    args = parser.parse_args()
    model = json.loads(Path(args.model).read_text(encoding="utf-8"))

    stat_rules = model.get("itemStatDisplayRules", {})
    rating_rules = stat_rules.get("ratingPerPercent", {}) if isinstance(stat_rules, dict) else {}
    expected_rating_keys = {"hit", "crit", "haste", "expertise", "dodge", "parry", "block"}
    if set(rating_rules) != expected_rating_keys:
        raise ValueError(f"Item stat display rules must define exactly {sorted(expected_rating_keys)}")
    if any(float(value) <= 0 for value in rating_rules.values()):
        raise ValueError("Item stat rating conversions must all be positive")
    if stat_rules.get("source") != "wowsims-forever" or not stat_rules.get("sourcePath"):
        raise ValueError("Item stat display rules must retain their WoWSims source provenance")
    if stat_rules.get("sourceRef") and not re.fullmatch(r"[a-f0-9]{40}", str(stat_rules["sourceRef"])):
        raise ValueError("Item stat display rules have an invalid WoWSims source ref")

    classes = unique_index(model.get("classes", []), "class")
    specs = unique_index(model.get("specs", []), "spec")
    profiles = unique_index(model.get("profiles", []), "profile")
    items = unique_index(model.get("items", []), "item")
    unique_index(model.get("bisEntries", []), "BiS entry")
    presets = unique_index(model.get("simPresets", []), "sim preset")

    tooltip_count = 0
    tooltip_source_count = 0
    for item in items.values():
        tooltip = item.get("tooltip")
        if tooltip is None:
            continue
        if not isinstance(tooltip, dict):
            raise ValueError(f"Item {item['id']} tooltip must be an object")
        if not isinstance(tooltip.get("stats", {}), dict):
            raise ValueError(f"Item {item['id']} tooltip stats must be an object")
        if not isinstance(tooltip.get("effects", []), list):
            raise ValueError(f"Item {item['id']} tooltip effects must be an array")
        if not isinstance(tooltip.get("sources", []), list):
            raise ValueError(f"Item {item['id']} tooltip sources must be an array")
        source_name = tooltip.get("dataSource")
        if source_name not in {"wow-forever-kb", "wowsims"}:
            raise ValueError(f"Item {item['id']} tooltip has unknown dataSource {source_name!r}")
        tooltip_item_id = tooltip.get("itemId")
        if tooltip_item_id is not None and int(tooltip_item_id) <= 0:
            raise ValueError(f"Item {item['id']} has invalid tooltip itemId {tooltip_item_id!r}")
        for effect in tooltip.get("effects", []):
            if not isinstance(effect, str) or not effect.strip():
                raise ValueError(f"Item {item['id']} has an empty or malformed tooltip effect")
        quality = tooltip.get("quality")
        if quality is not None and not 0 <= int(quality) <= 7:
            raise ValueError(f"Item {item['id']} has invalid tooltip quality {quality!r}")
        for source in tooltip.get("sources", []):
            if not isinstance(source, dict) or not source.get("kind"):
                raise ValueError(f"Item {item['id']} has a malformed loot source")
            chance = source.get("chance")
            if chance is not None and not 0 <= float(chance) <= 100:
                raise ValueError(f"Item {item['id']} has invalid drop chance {chance!r}")
            link = source.get("wowhead")
            if link and not str(link).startswith(("https://", "http://")):
                raise ValueError(f"Item {item['id']} has an invalid source link")
            tooltip_source_count += 1
        tooltip_count += 1

    for spec in specs.values():
        if spec.get("classId") not in classes:
            raise ValueError(f"Spec {spec['id']} references unknown class {spec.get('classId')!r}")
        if spec.get("role") == "healer":
            tracks = spec.get("gearTracks", [])
            track_ids = [track.get("id") for track in tracks]
            if set(track_ids) != {"healing", "damage"} or len(track_ids) != 2:
                raise ValueError(f"Healer {spec['id']} must have exactly the healing and damage tracks")
            track_by_id = {track["id"]: track for track in tracks}
            healing, damage = track_by_id["healing"], track_by_id["damage"]
            if healing.get("performanceMetric") != "healing-throughput" or healing.get("rankingType") != "curated-bis":
                raise ValueError(f"Healer {spec['id']} has invalid healing track semantics")
            if damage.get("performanceMetric") != "dps" or damage.get("rankingType") != "measured-simulation":
                raise ValueError(f"Healer {spec['id']} has invalid damage track semantics")
            for track in tracks:
                if not isinstance(track.get("label"), dict) or not track["label"].get("de-DE") or not track["label"].get("en-US"):
                    raise ValueError(f"Healer {spec['id']} gear track {track.get('id')} is missing locale labels")

    bis_counts: Counter[tuple[str, str]] = Counter()
    for entry in model.get("bisEntries", []):
        if entry.get("itemId") not in items:
            raise ValueError(f"BiS entry {entry.get('id')} references missing item {entry.get('itemId')!r}")
        if entry.get("profileId") not in profiles:
            raise ValueError(f"BiS entry {entry.get('id')} references missing profile {entry.get('profileId')!r}")
        spec = specs.get(entry.get("specId"))
        if not spec:
            raise ValueError(f"BiS entry {entry.get('id')} references missing spec")
        role = spec.get("role")
        expected_track = {"healer": "healing", "dps": "damage", "tank": "tank"}.get(role)
        track_id = entry.get("gearTrackId")
        if track_id != expected_track and not (role == "healer" and track_id == "damage"):
            raise ValueError(f"BiS entry {entry.get('id')} track {track_id!r} does not match role {role!r}")
        bis_counts[(entry["specId"], track_id)] += 1

    preset_counts: Counter[tuple[str, str]] = Counter()
    for preset in presets.values():
        spec = specs.get(preset.get("specId"))
        if not spec or spec.get("classId") != preset.get("classId"):
            raise ValueError(f"Preset {preset['id']} references an unknown or mismatched spec")
        role = spec.get("role")
        track_id = preset.get("gearTrackId")
        allowed = {track.get("id") for track in spec.get("gearTracks", [])}
        if role == "healer":
            if track_id not in allowed:
                raise ValueError(f"Healer preset {preset['id']} is missing an explicit valid gearTrackId")
        elif track_id != {"dps": "damage", "tank": "tank"}.get(role):
            raise ValueError(f"Preset {preset['id']} has track {track_id!r} incompatible with role {role!r}")
        expected_metric = {"healing": "healing-throughput", "damage": "dps", "tank": "tps"}.get(track_id)
        if expected_metric and preset.get("performanceMetric") != expected_metric:
            raise ValueError(f"Preset {preset['id']} metric does not match its gear track")
        gear = preset.get("gear", [])
        slot_keys = [piece.get("slotKey") for piece in gear if piece.get("slotKey")]
        if len(slot_keys) != len(set(slot_keys)):
            raise ValueError(f"Preset {preset['id']} contains duplicate equipment slots")
        resolved = 0
        for piece in gear:
            item_id = piece.get("itemId")
            if item_id is not None:
                if item_id not in items:
                    raise ValueError(f"Preset {preset['id']} references missing item {item_id!r}")
                resolved += 1
        resolution = preset.get("resolution", {})
        if resolution.get("slotCount") != len(gear):
            raise ValueError(f"Preset {preset['id']} has inconsistent slotCount")
        if resolution.get("resolvedItemCount") != resolved:
            raise ValueError(f"Preset {preset['id']} has inconsistent resolvedItemCount")
        if resolution.get("unresolvedItemCount") != len(gear) - resolved:
            raise ValueError(f"Preset {preset['id']} has inconsistent unresolvedItemCount")
        preset_counts[(preset["specId"], track_id)] += 1

    for spec in specs.values():
        for track in spec.get("gearTracks", []):
            key = (spec["id"], track["id"])
            if track.get("bisCoverage", {}).get("entryCount") != bis_counts[key]:
                raise ValueError(f"{spec['id']} / {track['id']} BiS entry count is inconsistent")
            if track.get("importedPresetCount") != preset_counts[key]:
                raise ValueError(f"{spec['id']} / {track['id']} preset count is inconsistent")

    source_counts = Counter(
        item.get("tooltip", {}).get("dataSource")
        for item in items.values() if item.get("tooltip")
    )
    rating_label = ", ".join(f"{key}={value}" for key, value in sorted(rating_rules.items()))
    print(
        f"Item rating conversions (%): {rating_label} "
        f"[{stat_rules.get('sourceMode', 'unknown')} @ {stat_rules.get('sourceRef', 'unversioned')}]"
    )
    print(
        f"Validated model: {len(classes)} classes, {len(specs)} specs, "
        f"{len(items)} items, {len(model.get('bisEntries', []))} BiS entries, "
        f"{len(presets)} gear presets, {tooltip_count} item tooltips "
        f"({source_counts['wow-forever-kb']} KB + {source_counts['wowsims']} WoWSims) and "
        f"{tooltip_source_count} loot sources; healer tracks and cross-references are consistent."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
