"""Preserve registered item icons; allow explicit, identity-checked Git overrides."""
import argparse
import json
import re
import time
from collections import Counter
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

if __package__:
    from .icon_file_ids import FileIds, VERSION
else:
    from icon_file_ids import FileIds, VERSION

ROOT = Path("data")


def icon_name(value):
    match = re.fullmatch(r"(?:https://wow\.zamimg\.com/images/wow/icons/(?:large|medium|small)/)?([a-zA-Z0-9_][a-zA-Z0-9_-]{0,127})(?:\.jpg)?", str(value or ""))
    return match.group(1).lower() if match else ""


def item_id(value):
    value = str(value or "")
    return value if re.fullmatch(r"[1-9][0-9]{0,18}", value) else ""


def name_key(value):
    return str(value or "").strip().casefold()


def model_name_key(value):
    return re.sub(r"\s+", " ", str(value or "").strip()).casefold().replace("’", "'")


def url(icon):
    return f"https://wow.zamimg.com/images/wow/icons/large/{icon}.jpg"


def verify(icon):
    import requests
    try:
        with requests.get(url(icon), timeout=(4, 8), stream=True, allow_redirects=False) as response:
            if response.status_code == 200 and response.headers.get("Content-Type", "").startswith("image/"):
                return True
            if response.status_code in (404, 410):
                return False
    except requests.RequestException:
        pass
    return None


def lookup(key, name):
    import requests
    try:
        response = requests.get(
            f"https://forever.warcraftdb.com/api/v1/tooltip/item/{key}",
            timeout=(4, 8), allow_redirects=False,
            headers={"Accept": "application/json", "User-Agent": "WoW-Forever-BiS-Icon-Resolver/1.0"},
        )
        if response.status_code == 429:
            return "", True, "rate-limited"
        if response.status_code in (404, 410):
            return "", False, "not-found"
        if response.status_code != 200:
            return "", False, "api-unavailable"
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("name"), str):
            return "", False, "invalid-response"
        if name_key(data["name"]) != name_key(name):
            return "", False, "name-mismatch"
        # If the API supplies an explicit item ID it must agree with the request.
        returned_id = data.get("itemId", data.get("id"))
        if returned_id is not None and item_id(returned_id) != key:
            return "", False, "id-mismatch"
        raw = data.get("icon")
        if not raw:
            return "", False, "no-icon"
        icon = icon_name(raw)
        return icon, False, "candidate" if icon else "unsupported-icon"
    except requests.RequestException:
        return "", False, "api-unavailable"
    except ValueError:
        return "", False, "invalid-response"
    finally:
        time.sleep(0.5)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def shared_artwork(row, registry, fetch, file_ids, limited):
    """Prove only the image across variants. Never infer a canonical ID."""
    evidence = row["evidence"]
    variants = evidence.get("variants", [])
    if not variants:
        return "", limited, "insufficient"
    ids = {v["id"] for v in variants}
    if any(value and value not in ids for value in (row["topId"], row["tooltipId"])):
        return "", limited, "insufficient"
    ids.update(value for field in ("knowledgeBase", "wowSims", "biS", "presets")
               for value in evidence.get(field, []))
    if row["id"]:
        ids.add(row["id"])
    if not 2 <= len(ids) <= 12 or not all(item_id(value) for value in ids):
        return "", limited, "insufficient"
    icons = set()
    for key in sorted(ids):
        entry = registry.get(key)
        if entry and model_name_key(entry.get("name")) != model_name_key(row["name"]):
            return "", limited, "name-conflict"
        values = {icon_name(v["icon"]) for v in variants if v["id"] == key and v["icon"]}
        if "" in values:
            return "", limited, "unsupported"
        if not values:
            if limited:
                return "", limited, "rate-limited"
            candidate, limited, result = fetch(key, row["name"])
            if not candidate:
                return "", limited, result
            values.add(candidate)
        for value in values:
            if value.isdigit():
                value, result = file_ids.resolve(value)
                limited = limited or file_ids.limited
                if not value:
                    return "", limited, result
            if not icon_name(value) or value in ("temp", "inv_misc_questionmark"):
                return "", limited, "unsupported"
            icons.add(value)
        if entry:
            icons.add(icon_name(entry.get("icon")))
        if len(icons) != 1:
            return "", limited, "different-icons"
    return icons.pop(), limited, "agreed"


def resolve(payload, registry, overrides, check=verify, fetch=lookup, file_ids=None):
    import copy
    payload, registry = copy.deepcopy(payload), copy.deepcopy(registry)
    require(isinstance(registry, dict), "Invalid registry")
    require(isinstance(overrides, dict) and set(overrides) == {"version", "items"}
            and overrides["version"] == 1 and isinstance(overrides["items"], dict), "Invalid override manifest")
    overrides = overrides["items"]
    groups, rows, blocked = {}, [], set()
    name_counts = Counter(model_name_key(item["name"]) for item in payload["items"])
    for item in payload["items"]:
        top = item.get("id")
        tip = (item.get("tooltip") or {}).get("itemId")
        a, b = item_id(top), item_id(tip)
        key = a or b
        bad = (bool(top) and not a) or (bool(tip) and not b) or (a and b and a != b)
        evidence = item.get("iconEvidence") or {}
        row = {"id": key, "name": item["name"], "status": "missing-id",
               "lookup": "not-attempted", "topId": a, "tooltipId": b, "evidence": evidence,
               "reviewable": False, "apiCandidate": ""}
        rows.append(row)
        if bad or evidence.get("conflict") is True:
            blocked.update(k for k in (a, b) if k)
            row["status"] = "identity-conflict"
        if key:
            groups.setdefault(key, []).append((item, row))
    for key, group in groups.items():
        names = {name_key(item["name"]) for item, _ in group}
        entry = registry.get(key)
        if len(names) != 1 or not next(iter(names)) or (entry is not None and
                (not isinstance(entry, dict) or name_key(entry.get("name")) not in names
                 or not icon_name(entry.get("icon")))):
            blocked.add(key)
    # Validate all overrides before network requests or any file writes.
    for key, record in overrides.items():
        require(item_id(key) == key and key in groups and key not in blocked and len(groups[key]) == 1,
                f"Override {key}: missing or ambiguous item identity")
        require(isinstance(record, dict) and set(record) == {"name", "expected", "icon", "source", "reason"},
                f"Override {key}: invalid record")
        require(record["name"] == groups[key][0][0]["name"], f"Override {key}: name changed")
        require(name_counts[model_name_key(record["name"])] == 1, f"Override {key}: ambiguous normalized name")
        require(item_id(groups[key][0][0].get("id")) == key, f"Override {key}: top-level ID required")
        expected = icon_name(registry[key]["icon"]) if key in registry else None
        require(record["expected"] == expected, f"Override {key}: registry baseline changed")
        require(bool(icon_name(record["icon"])) and record["icon"] == icon_name(record["icon"]) and
                record["icon"] != expected, f"Override {key}: invalid or unchanged icon")
        for field in ("source", "reason"):
            require(isinstance(record[field], str) and 1 <= len(record[field].strip()) <= 500,
                    f"Override {key}: missing or oversized {field}")
    candidates = {}
    for key, group in groups.items():
        if key in blocked:
            continue
        if key in overrides:
            values = {overrides[key]["icon"]}
        elif key in registry:
            values = {icon_name(registry[key]["icon"])}
        else:
            values = {icon_name(item.get("icon")) for item, _ in group} - {""}
        candidates[key] = values
    icons = sorted({icon for values in candidates.values() for icon in values})
    with ThreadPoolExecutor(max_workers=8) as executor:
        checks = dict(zip(icons, executor.map(check, icons)))
    for key, record in overrides.items():
        require(checks.get(record["icon"]) is True, f"Override {key}: CDN verification failed or unavailable")
    limited = False
    if file_ids is None:
        file_ids = FileIds(registry, fetch)
    for key, group in groups.items():
        entry = registry.get(key)
        values = candidates.get(key, set())
        icon = next(iter(values)) if len(values) == 1 else ""
        source = ""
        status = "identity-conflict"
        override = overrides.get(key)
        lookup_status = "not-attempted"
        api_candidate = ""
        if key not in blocked:
            if override:
                source = "reviewed-icon-override"
            elif entry:
                source = str(entry.get("source") or "registry")
            elif len(values) <= 1:
                if icon and checks.get(icon) is True:
                    source = str((group[0][0].get("fieldSources") or {}).get("icon") or "shared-metadata")
                elif not limited and (not icon or checks.get(icon) is False):
                    result = fetch(key, group[0][0]["name"])
                    found, limited = result[:2]
                    lookup_status = result[2] if len(result) > 2 else ("candidate" if found else "rate-limited" if limited else "no-icon")
                    if found:
                        api_candidate = icon_name(found)
                        if api_candidate.isdigit():
                            found, lookup_status = file_ids.resolve(api_candidate)
                            limited = limited or file_ids.limited
                    if found:
                        if found not in checks:
                            checks[found] = check(found)
                        if checks[found] is True:
                            icon, source = found, "warcraftdb-forever"
                            lookup_status = "recovered"
                            if api_candidate.isdigit():
                                source = "warcraftdb-forever+wowdev-" + VERSION
                                lookup_status = "file-id-recovered"
                        else:
                            lookup_status = "candidate-broken" if checks[found] is False else "candidate-unavailable"
                elif limited and (not icon or checks.get(icon) is False):
                    lookup_status = "deferred-rate-limit"
            if icon and checks.get(icon) is True:
                status = "verified"
                if not entry and not override:
                    registry[key] = {"name": group[0][0]["name"], "icon": icon, "source": source}
                    if lookup_status == "file-id-recovered":
                        registry[key].update(fileDataId=api_candidate, listfileVersion=VERSION)
            elif len(values) > 1:
                status = "conflicting-icons"
            elif not icon:
                status = "missing-icon"
            else:
                status = "broken-icon" if checks.get(icon) is False else "check-unavailable"
        for item, row in group:
            registered = registry.get(key)
            row.update(status=status, lookup=lookup_status, apiCandidate=api_candidate,
                       reviewable=(key not in blocked and len(group) == 1 and row["topId"] == key
                                   and name_counts[model_name_key(item["name"])] == 1 and not override), registryIcon=icon_name(registered.get("icon")) if isinstance(registered, dict) else "",
                       registeredName=registered.get("name") if isinstance(registered, dict) else None,
                       icon=icon if key not in blocked else "", source=source,
                       candidates=sorted(values), override=bool(override))
            if isinstance(registered, dict) and registered.get("fileDataId"):
                row["fileDataId"] = registered["fileDataId"]
            if override:
                row.update(overrideSource=override["source"], overrideReason=override["reason"])
            # Retain the last-known mapping during an outage, never replace it automatically.
            if key not in blocked and (status == "verified" or entry):
                item["icon"] = url(icon)
                item.setdefault("fieldSources", {})["icon"] = source
            elif (status == "identity-conflict" and row["evidence"].get("conflict") is True and
                  isinstance(entry, dict) and row["topId"] == key and row["tooltipId"] in ("", key) and
                  name_key(entry.get("name")) == name_key(item["name"]) and icon_name(entry.get("icon"))):
                # Preserve known artwork; do not mark it newly verified or change the registry.
                item["icon"] = url(icon_name(entry["icon"]))
                item.setdefault("fieldSources", {})["icon"] = str(entry.get("source") or "registry")
    for item, row in zip(payload["items"], rows):
        if row["status"] not in ("missing-id", "identity-conflict"):
            continue
        if row["id"] and (len(groups.get(row["id"], [])) != 1 or not row["evidence"].get("conflict")):
            continue
        if name_counts[model_name_key(row["name"])] != 1:
            continue
        shared, limited, outcome = shared_artwork(row, registry, fetch, file_ids, limited)
        row["variantCheck"] = outcome
        if shared:
            if shared not in checks:
                checks[shared] = check(shared)
            if checks[shared] is True:
                row.update(sharedIcon=shared, source="variant-consensus", icon=shared)
                item["icon"] = url(shared)
                item.setdefault("fieldSources", {})["icon"] = "variant-consensus"
            else:
                row["variantCheck"] = "cdn-failed"
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return payload, registry, {"version": 2, "total": len(rows), "verified": counts.get("verified", 0),
                               "shared": sum(bool(row.get("sharedIcon")) for row in rows),
                               "counts": counts, "items": rows, "fileIds": {"version": VERSION, "status": file_ids.status, "matches": file_ids.matches}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overrides", type=Path, default=ROOT / "item-icon-overrides.json")
    parser.add_argument("--preview", action="store_true", help="Validate and report without modifying any files")
    args = parser.parse_args()
    def read(path):
        return json.loads(path.read_text(encoding="utf-8"))
    registry_path, metadata_path = ROOT / "item-icons.json", ROOT / "bis-items.json"
    registry = read(registry_path)
    file_ids = FileIds(registry, lookup)
    payload, registry, report = resolve(read(metadata_path), registry, read(args.overrides), file_ids=file_ids)
    variants = []
    for item in payload["items"]:
        for key, variant in item.get("alternateItems", {}).items():
            require(item_id(variant["id"]) == key and key != item_id(item["id"]), "Invalid alternate identity")
            variants.append((item, key, variant))
    if variants:
        # Keep alternate verification outside primary coverage, sharing the listfile and controls.
        alternate, _, diagnostic = resolve({"items": [v for _, _, v in variants]}, registry,
                                            {"version":1,"items":{}}, file_ids=file_ids)
        for (item, key, _), variant in zip(variants, alternate["items"], strict=True):
            item["alternateItems"][key] = variant
        print("Alternate icons:", diagnostic["counts"])
    if not args.preview:
        registry_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2, sort_keys=True)+"\n", encoding="utf-8")
        metadata_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (ROOT / "icon-coverage.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(f"Verified icon coverage: {report['verified']}/{report['total']}; {report['counts']}")
    print("Variant artwork:", report["shared"], dict(Counter(r["variantCheck"] for r in report["items"] if "variantCheck" in r)))
    print("FileDataID controls:", report["fileIds"])
    failed = [row["apiCandidate"] for row in report["items"] if row["lookup"] == "candidate-broken" and row["apiCandidate"]]
    print("Broken API candidate formats:", dict(Counter("numeric" if icon.isdigit() else "basename" for icon in failed)))


if __name__ == "__main__":
    main()
