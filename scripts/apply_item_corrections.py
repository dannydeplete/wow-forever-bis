"""Apply reviewed, ID-bound corrections before normalized model generation."""
import json
import math
from pathlib import Path

root = Path("data")
registry = json.loads((root / "item-corrections.json").read_text(encoding="utf-8"))
path = root / "bis-items.json"
payload = json.loads(path.read_text(encoding="utf-8"))
if registry.get("version") != 1 or not isinstance(registry.get("items"), dict):
    raise ValueError("Invalid correction registry")
allowed = {"itemLevel", "requiredLevel", "armor", "speed", "minDamage", "maxDamage"}
slots = {"Head", "Neck", "Shoulder", "Back", "Chest", "Wrist", "Hands", "Waist", "Legs", "Feet", "Finger", "Trinket", "Shirt", "Tabard", "Main Hand", "One-Hand", "Off-Hand", "Two-Hand", "Ranged", "Relic", "Held In Off-hand", "Weapon"}
report = []
for item in payload["items"]:
    key = str(item.get("id") or "")
    entry = registry["items"].get(key)
    if entry is None:
        continue
    if not key.isdigit() or entry.get("name", "").casefold() != item["name"].casefold():
        raise ValueError(f"Correction identity mismatch: {key}")
    if not entry.get("source") or not entry.get("reason"):
        raise ValueError(f"Correction needs source and reason: {key}")
    changes = entry.get("fields", {})
    if not isinstance(changes, dict) or not changes:
        raise ValueError(f"Missing correction fields: {key}")
    tooltip = item.get("tooltip") or {}
    item["tooltip"] = tooltip
    for field, value in changes.items():
        if field == "slot":
            if value not in slots:
                raise ValueError(f"Invalid slot: {key}")
            old = item.get("slot")
            item["slot"] = value
            tooltip["slot"] = value
        elif field in allowed or (field.startswith("stats.") and field[6:] in (tooltip.get("stats") or {})):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError(f"Invalid numeric correction: {key}/{field}")
            if field.startswith("stats."):
                stat = field[6:]
                old = tooltip["stats"].get(stat)
                tooltip["stats"][stat] = value
            else:
                old = tooltip.get(field)
                tooltip[field] = value
                if field == "itemLevel":
                    item["item_level"] = value
        else:
            raise ValueError(f"Unsupported correction: {key}/{field}")
        report.append({"id": key, "name": item["name"], "field": field, "previous": old, "value": value, "source": entry["source"], "reason": entry["reason"]})
        item.setdefault("fieldSources", {})[field] = "reviewed-correction"
    item["reviewedCorrections"] = [x for x in report if x["id"] == key]
payload["reviewedCorrections"] = report
path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(f"Applied {len(report)} reviewed item corrections")
