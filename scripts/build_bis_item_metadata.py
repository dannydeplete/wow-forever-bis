#!/usr/bin/env python3
"""Build a compact item metadata file for items already present in the BiS lists.

The large KB and WoWSims datasets are queried during the deployment build, not
downloaded by visitors just to open the item picker.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import requests

KB_URL = "https://gblaku.github.io/wow-forever-kb/api/items.json"
SIMS_URL = "https://raw.githubusercontent.com/wowsims/forever/master/assets/database/db.json"
HEADERS = {"User-Agent": "WoWForeverBiS/1.0 (build-time item metadata)"}


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).casefold().replace("’", "'")


def fetch_json(url: str):
    try:
        response = requests.get(url, headers=HEADERS, timeout=(10, 60))
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        print(f"Warning: could not fetch {url}: {exc}")
        return None


def icon_url(value: str | None) -> str:
    value = str(value or "").strip()
    if not value:
        return ""
    if value.startswith(("https://", "http://")):
        return value
    return "https://wow.zamimg.com/images/wow/icons/large/" + value + ".jpg"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bis", default="data/current.json")
    parser.add_argument("--output", default="data/bis-items.json")
    args = parser.parse_args()

    bis_path = Path(args.bis)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bis = json.loads(bis_path.read_text(encoding="utf-8"))
    rows = bis.get("data", [])
    fallback_by_name = {}
    for row in rows:
        name = str(row.get("item") or "").strip()
        if name:
            fallback_by_name.setdefault(normalize(name), row)

    kb_data = fetch_json(KB_URL)
    kb_by_name = {}
    if isinstance(kb_data, list):
        for item in kb_data:
            name = str(item.get("name") or "").strip()
            if name:
                kb_by_name.setdefault(normalize(name), item)

    sims_data = fetch_json(SIMS_URL)
    sims_by_name = {}
    if isinstance(sims_data, dict):
        for item in sims_data.get("items", []):
            name = str(item.get("name") or "").strip()
            if name:
                sims_by_name.setdefault(normalize(name), item)

    output = []
    for key, fallback in sorted(fallback_by_name.items(), key=lambda pair: pair[1].get("item", "").casefold()):
        name = fallback["item"]
        kb = kb_by_name.get(key, {})
        sims = sims_by_name.get(key, {})
        scaling = sims.get("scalingOptions", {})
        default_scale = scaling.get("0", {}) if isinstance(scaling, dict) else {}
        quality = kb.get("quality", sims.get("quality", fallback.get("quality", 2)))
        level = kb.get("item_level", default_scale.get("ilvl", fallback.get("item_level", 0)))
        classes = kb.get("classes", fallback.get("classes", []))
        source = fallback.get("dropSource") or kb.get("source_summary", "")
        raw_icon = sims.get("icon") or kb.get("icon") or ""
        field_sources = {
            "id": "wow-forever-kb" if kb.get("id") else ("zockify" if fallback.get("itemId") else None),
            "quality": "wow-forever-kb" if kb.get("quality") is not None else ("wowsims" if sims.get("quality") is not None else None),
            "item_level": "wow-forever-kb" if kb.get("item_level") is not None else ("wowsims" if default_scale.get("ilvl") is not None else None),
            "item_class": "wow-forever-kb" if kb.get("item_class") else None,
            "subclass": "wow-forever-kb" if kb.get("subclass") else None,
            "slot": "wow-forever-kb" if kb.get("slot") else None,
            "classes": "wow-forever-kb" if kb.get("classes") else None,
            "icon": ("wowsims" if sims.get("icon") else
                     "wow-forever-kb" if kb.get("icon") else
                     "zockify" if fallback.get("icon") else None),
            "wowhead": "wow-forever-kb" if kb.get("wowhead") else ("zockify" if fallback.get("itemUrl") else None),
            "source_summary": "zockify" if fallback.get("dropSource") else ("wow-forever-kb" if kb.get("source_summary") else None),
        }
        output.append({
            "name": name,
            "id": kb.get("id") or fallback.get("itemId") or "",
            "quality": quality,
            "quality_name": kb.get("quality_name", ""),
            "item_level": level,
            "item_class": kb.get("item_class", ""),
            "subclass": kb.get("subclass", ""),
            "slot": kb.get("slot", ""),
            "classes": classes,
            "icon": icon_url(raw_icon) or fallback.get("icon", ""),
            "wowhead": kb.get("wowhead") or fallback.get("itemUrl") or "",
            "source_summary": source,
            "estimated": kb.get("estimated", 0),
            "fieldSources": field_sources,
        })

    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "itemCount": len(output),
        "sources": {"items": KB_URL, "icons": SIMS_URL},
        "items": output,
    }
    output_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with_icons = sum(bool(item["icon"]) for item in output)
    print(f"Built {output_path}: {len(output)} BiS items, {with_icons} with item icons")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
