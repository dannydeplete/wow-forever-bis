"""Validate and apply reviewed corrections; preview merges without publishing."""
import argparse
import copy
import json
import math
import os
import re
import tempfile
from pathlib import Path

ALLOWED = {"itemLevel", "requiredLevel", "armor", "speed", "minDamage", "maxDamage"}
SLOTS = {"Head", "Neck", "Shoulder", "Back", "Chest", "Wrist", "Hands", "Waist", "Legs", "Feet", "Finger", "Trinket", "Shirt", "Tabard", "Main Hand", "One-Hand", "Off-Hand", "Two-Hand", "Ranged", "Relic", "Held In Off-hand", "Weapon"}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identifier(value, digits=10):
    return isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0," + str(digits-1) + r"}", value) is not None


def nonempty(value, limit):
    return isinstance(value, str) and 0 < len(value.strip()) <= limit


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def equal(a, b):
    return (number(a) and number(b) and a == b) or (type(a) is type(b) and a == b)


def review_metadata(review, key):
    require(isinstance(review, dict) and set(review) == {"proposal_id", "expected", "source", "reason"}, f"Invalid review: {key}")
    require(identifier(review["proposal_id"], 19), f"Invalid proposal ID: {key}")
    require(nonempty(review["source"], 500) and nonempty(review["reason"], 1000), f"Missing source/reason: {key}")
    expected = review["expected"]
    require(expected is None or number(expected) or isinstance(expected, str), f"Invalid expected value: {key}")


def observed(item, field):
    tooltip = item.get("tooltip") or {}
    if field == "slot":
        return item.get("slot") if item.get("slot") is not None else tooltip.get("slot")
    if field.startswith("stats."):
        stat = field[6:]
        require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", stat) is not None and stat not in {"__proto__", "constructor", "prototype"} and stat in (tooltip.get("stats") or {}), f"Unknown stat: {field}")
        return tooltip["stats"][stat]
    require(field in ALLOWED, f"Unsupported correction: {field}")
    return tooltip.get(field)


def apply_registry(payload, registry):
    """Return a new payload and report, or fail without mutating either input."""
    require(isinstance(registry, dict) and set(registry) == {"version", "items"} and type(registry["version"]) is int and registry["version"] in (1, 2) and isinstance(registry["items"], dict), "Invalid correction registry")
    version = registry["version"]
    require(version == 2 or not registry["items"], "Nonempty legacy registry requires explicit migration")
    result = copy.deepcopy(payload)
    lookup = {}
    for item in result["items"]:
        lookup.setdefault(str(item.get("id") or ""), []).append(item)
    report = []
    proposals = set()
    for key, entry in registry["items"].items():
        require(identifier(key) and len(lookup.get(key, [])) == 1, f"Missing or ambiguous item ID: {key}")
        item = lookup[key][0]
        require(isinstance(entry, dict) and nonempty(entry.get("name"), 200) and item["name"] == entry["name"], f"Correction identity mismatch: {key}")
        fields = entry.get("fields")
        require(isinstance(fields, dict) and fields, f"Missing correction fields: {key}")
        require(set(entry) == {"name", "fields", "reviews"} and isinstance(entry["reviews"], dict) and set(entry["reviews"]) == set(fields), f"Missing or unexpected field reviews: {key}")
        tooltip = item.get("tooltip") or {}
        item["tooltip"] = tooltip
        for field, value in fields.items():
            label = f"{key}/{field}"
            old = observed(item, field)
            if field == "slot":
                require(isinstance(value, str) and value in SLOTS, f"Invalid slot: {label}")
            else:
                require(number(value) and 0 <= value <= 1e9, f"Invalid numeric correction: {label}")
            review = entry["reviews"][field]
            review_metadata(review, label)
            require(review["proposal_id"] not in proposals, f"Duplicate proposal ID: {review['proposal_id']}")
            proposals.add(review["proposal_id"])
            require(equal(old, review["expected"]), f"Stale baseline: {label} (expected {review['expected']!r}, found {old!r})")
            require(not equal(old, value), f"Unchanged correction: {label}")
            if field == "slot":
                item["slot"] = tooltip["slot"] = value
            elif field.startswith("stats."):
                tooltip["stats"][field[6:]] = value
            else:
                tooltip[field] = value
                if field == "itemLevel":
                    item["item_level"] = value
            change = {"id": key, "name": item["name"], "field": field, "previous": old, "value": value, "source": review["source"], "reason": review["reason"]}
            change["proposal_id"] = review["proposal_id"]
            report.append(change)
            item.setdefault("fieldSources", {})[field] = "reviewed-correction"
        item["reviewedCorrections"] = [x for x in report if x["id"] == key]
    result["reviewedCorrections"] = report
    return result, report


def prepare_release(payload, registry, manifest):
    """Merge owner-exported proposals into a candidate; no files or database writes."""
    apply_registry(payload, registry)
    candidate = copy.deepcopy(registry)
    candidate["version"] = 2
    require(isinstance(manifest, dict) and set(manifest) == {"version", "proposals"} and type(manifest["version"]) is int and manifest["version"] == 1 and isinstance(manifest["proposals"], list) and manifest["proposals"], "Invalid release manifest")
    added = set()
    for row in manifest["proposals"]:
        require(isinstance(row, dict) and set(row) == {"proposal_id", "item_id", "item_name", "field", "observed_value", "proposed_value", "source", "reason", "status"} and row["status"] == "approved", "Only approved proposal export rows are accepted")
        key, field = row["item_id"], row["field"]
        require(identifier(key) and isinstance(field, str) and nonempty(row["item_name"], 200), "Invalid proposal identity")
        entry = candidate["items"].setdefault(key, {"name": row["item_name"], "fields": {}, "reviews": {}})
        require(entry["name"] == row["item_name"], f"Conflicting item name: {key}")
        require(field not in entry["fields"], f"Registry conflict: {key}/{field}")
        entry["fields"][field] = row["proposed_value"]
        entry["reviews"][field] = {"proposal_id": row["proposal_id"], "expected": row["observed_value"], "source": row["source"], "reason": row["reason"]}
        added.add((key, field))
    _, report = apply_registry(payload, candidate)
    return candidate, [r for r in report if (r["id"], r["field"]) in added]


def atomic_write(path, payload):
    path = Path(path)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temp = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--items", type=Path, default=Path("data/bis-items.json"), help="Fresh, uncorrected enriched item catalog")
    parser.add_argument("--registry", type=Path, default=Path("data/item-corrections.json"))
    parser.add_argument("--preview", type=Path, help="Owner-exported release manifest; do not modify input files")
    parser.add_argument("--candidate", type=Path, help="Optional NEW registry file; only with --preview")
    args = parser.parse_args()
    require(not args.candidate or args.preview, "--candidate requires --preview")
    payload, registry = read_json(args.items), read_json(args.registry)
    if args.preview:
        candidate, report = prepare_release(payload, registry, read_json(args.preview))
        print(json.dumps({"changes": report, "candidate": candidate}, ensure_ascii=False, indent=2, allow_nan=False))
        if args.candidate:
            with args.candidate.open("x", encoding="utf-8") as handle:
                json.dump(candidate, handle, ensure_ascii=False, indent=2, allow_nan=False)
                handle.write("\n")
    else:
        result, report = apply_registry(payload, registry)
        atomic_write(args.items, result)
        print(f"Applied {len(report)} reviewed item corrections")


if __name__ == "__main__":
    main()
