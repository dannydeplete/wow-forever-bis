#!/usr/bin/env python3
"""Build a compact, enriched tooltip dataset for every item in the shared gear pool.

The dataset is scoped to the current BiS rows and imported WoWSims items. Full item
records and source/drop details are taken from the WoW Forever Knowledge Base API.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

KB_ITEMS_URL = "https://gblaku.github.io/wow-forever-kb/api/items.json"
KB_SOURCES_URL = "https://gblaku.github.io/wow-forever-kb/api/item_sources.json"
SIMS_URL = "https://raw.githubusercontent.com/wowsims/forever/master/assets/database/db.json"
HEADERS = {"User-Agent": "WoWForeverBiS/1.0 (build-time item tooltip metadata)"}

STAT_FIELDS = (
    "agility", "strength", "stamina", "intellect", "spirit",
    "attack_power", "ranged_attack_power", "hit", "crit", "haste",
    "spell_power", "healing", "spell_damage", "mp5", "defense",
    "dodge", "parry", "block", "block_value", "bonus_armor",
    "fire_res", "frost_res", "nature_res", "shadow_res", "arcane_res", "expertise",
)


def normalize(value: Any) -> str:
    return re.sub(r"\\s+", " ", str(value or "").strip()).casefold().replace("’", "'")


def fetch_json(url: str):
    try:
        response = requests.get(url, headers=HEADERS, timeout=(10, 90))
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        print(f"Warning: could not fetch {url}: {exc}")
        return None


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
    for row in rows:
        name = str(row.get("item") or "").strip()
        if name:
            record = wanted.setdefault(normalize(name), {"name": name, "fallback": {}, "sim": {}})
            record["fallback"] = row
    for item in wowsims_payload.get("items", []):
        name = str(item.get("name") or "").strip()
        if name:
            record = wanted.setdefault(normalize(name), {"name": name, "fallback": {}, "sim": {}})
            record["sim"] = item

    kb_data = fetch_json(KB_ITEMS_URL)
    kb_by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if isinstance(kb_data, list):
        for item in kb_data:
            name = str(item.get("name") or "").strip()
            if name:
                kb_by_name[normalize(name)].append(item)

    kb_sources = fetch_json(KB_SOURCES_URL)
    sources_by_item: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if isinstance(kb_sources, list):
        for source in kb_sources:
            item_id = as_int(source.get("item_id"))
            if item_id is not None:
                sources_by_item[str(item_id)].append(source)

    sims_data = fetch_json(SIMS_URL)
    sims_by_name: dict[str, dict[str, Any]] = {}
    if isinstance(sims_data, dict):
        for item in sims_data.get("items", []):
            name = str(item.get("name") or "").strip()
            if name:
                sims_by_name.setdefault(normalize(name), item)
    # Pinned WoWSims records take precedence over the live icon lookup.
    for record in wanted.values():
        sim = record.get("sim") or {}
        name = record["name"]
        if sim:
            sims_by_name[normalize(name)] = sim

    output = []
    tooltip_count = 0
    source_count = 0
    ambiguous_count = 0
    for key, wanted_record in sorted(wanted.items(), key=lambda pair: pair[1]["name"].casefold()):
        name = wanted_record["name"]
        fallback = wanted_record.get("fallback") or {}
        sims = sims_by_name.get(key, {})
        candidates = kb_by_name.get(key, [])

        preferred_ids = {
            str(value)
            for value in (
                as_int(fallback.get("itemId")),
                as_int(wanted_record.get("sim", {}).get("id")),
            )
            if value is not None
        }
        kb = next((candidate for candidate in candidates if str(candidate.get("id")) in preferred_ids), None)
        if kb is None and len(candidates) == 1:
            kb = candidates[0]
        elif kb is None and len(candidates) > 1:
            ambiguous_count += 1

        scaling = sims.get("scalingOptions", {})
        default_scale = scaling.get("0", {}) if isinstance(scaling, dict) else {}
        quality = (kb or {}).get("quality", sims.get("quality", fallback.get("quality", 2)))
        level = (kb or {}).get("item_level", default_scale.get("ilvl", fallback.get("item_level", 0)))
        classes = class_list((kb or {}).get("classes")) or class_list(fallback.get("classes"))
        source_summary = fallback.get("dropSource") or (kb or {}).get("source_summary", "")
        raw_icon = sims.get("icon") or fallback.get("icon") or ""
        kb_item_id = as_int((kb or {}).get("id"))
        source_rows = sources_by_item.get(str(kb_item_id), []) if kb_item_id is not None else []
        tooltip = tooltip_record(kb, source_rows) if kb else None
        if tooltip:
            tooltip_count += 1
            source_count += len(tooltip.get("sources", []))

        field_sources = {
            "id": "wow-forever-kb" if kb_item_id is not None else ("zockify" if fallback.get("itemId") else "wowsims" if sims.get("id") else None),
            "quality": "wow-forever-kb" if (kb or {}).get("quality") is not None else ("wowsims" if sims.get("quality") is not None else None),
            "item_level": "wow-forever-kb" if (kb or {}).get("item_level") is not None else ("wowsims" if default_scale.get("ilvl") is not None else None),
            "item_class": "wow-forever-kb" if (kb or {}).get("item_class") else None,
            "subclass": "wow-forever-kb" if (kb or {}).get("subclass") else None,
            "slot": "wow-forever-kb" if (kb or {}).get("slot") else None,
            "classes": "wow-forever-kb" if (kb or {}).get("classes") else None,
            "icon": "wowsims" if sims.get("icon") else ("zockify" if fallback.get("icon") else None),
            "wowhead": "wow-forever-kb" if (kb or {}).get("wowhead") else ("zockify" if fallback.get("itemUrl") else None),
            "tooltip": "wow-forever-kb" if tooltip else None,
        }
        output.append({
            "name": name,
            "id": kb_item_id or as_int(fallback.get("itemId")) or as_int(sims.get("id")) or "",
            "quality": quality,
            "quality_name": (kb or {}).get("quality_name", ""),
            "item_level": level,
            "item_class": (kb or {}).get("item_class", ""),
            "subclass": (kb or {}).get("subclass", ""),
            "slot": (kb or {}).get("slot", ""),
            "classes": classes,
            "icon": icon_url(raw_icon),
            "wowhead": (kb or {}).get("wowhead") or fallback.get("itemUrl") or "",
            "source_summary": source_summary,
            "estimated": (kb or {}).get("estimated", 0),
            "tooltip": tooltip,
            "fieldSources": {key: value for key, value in field_sources.items() if value},
        })

    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "itemCount": len(output),
        "tooltipItemCount": tooltip_count,
        "sourceRowCount": source_count,
        "ambiguousItemNames": ambiguous_count,
        "sources": {
            "items": KB_ITEMS_URL,
            "itemSources": KB_SOURCES_URL,
            "icons": SIMS_URL,
            "wowsimsPresetCommit": wowsims_payload.get("source", {}).get("sourceRef"),
        },
        "items": output,
    }
    output_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with_icons = sum(bool(item["icon"]) for item in output)
    print(
        f"Built {output_path}: {len(output)} shared items, {with_icons} with icons, "
        f"{tooltip_count} with Knowledge Base tooltips, {source_count} source rows, "
        f"{ambiguous_count} ambiguous KB names left unmatched"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
