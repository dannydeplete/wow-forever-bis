"""Persist verified item icons and report unresolved metadata without guessing."""
import json
import re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests

ROOT = Path("data")
registry_path = ROOT / "item-icons.json"
metadata_path = ROOT / "bis-items.json"
registry = json.loads(registry_path.read_text(encoding="utf-8"))
payload = json.loads(metadata_path.read_text(encoding="utf-8"))
items = payload["items"]

def icon_name(value):
    match = re.fullmatch(r"(?:https://wow\.zamimg\.com/images/wow/icons/(?:large|medium|small)/)?([a-zA-Z0-9_]+)(?:\.jpg)?", str(value or ""))
    return match.group(1).lower() if match else ""

def item_id(item):
    value = str(item.get("id") or (item.get("tooltip") or {}).get("itemId") or "")
    return value if value.isdigit() else ""

def url(icon):
    return f"https://wow.zamimg.com/images/wow/icons/large/{icon}.jpg"

def verify(icon):
    try:
        with requests.get(url(icon), timeout=(4, 8), stream=True) as response:
            if response.status_code == 200 and response.headers.get("Content-Type", "").startswith("image/"):
                return True
            if response.status_code in (404, 410):
                return False
    except requests.RequestException:
        pass
    return None

candidates = {}
for item in items:
    key = item_id(item)
    if not key:
        continue
    entry = registry.get(key, {})
    if entry and entry.get("name", "").casefold() == item["name"].casefold():
        icon = icon_name(entry.get("icon"))
    else:
        icon = icon_name(item.get("icon"))
    if icon:
        candidates.setdefault(key, set()).add(icon)

icons = sorted({icon for values in candidates.values() for icon in values})
with ThreadPoolExecutor(max_workers=8) as executor:
    checks = dict(zip(icons, executor.map(verify, icons)))

# Query the documented Forever tooltip API only for unresolved items.
# A name match is mandatory; do not import tooltip HTML or other fields.
import time
api_sources = {}
attempted = set()
for item in items:
    key = item_id(item)
    values = candidates.get(key, set())
    if not key or key in attempted or len(values) > 1:
        continue
    if len(values) == 1 and checks.get(next(iter(values))) is True:
        continue
    attempted.add(key)
    try:
        response = requests.get(
            f"https://forever.warcraftdb.com/api/v1/tooltip/item/{key}",
            timeout=(4, 8),
            headers={"Accept": "application/json", "User-Agent": "WoW-Forever-BiS-Icon-Resolver/1.0"},
        )
        if response.status_code == 429:
            print("Warcraft DB rate limit reached; remaining items deferred.")
            break
        if response.status_code != 200:
            continue
        data = response.json()
        if not isinstance(data, dict) or str(data.get("name", "")).strip().casefold() != item["name"].strip().casefold():
            continue
        raw = str(data.get("icon") or "")
        icon = icon_name(raw) or icon_name(raw.rsplit("/", 1)[-1])
        if not icon:
            continue
        if icon not in checks:
            checks[icon] = verify(icon)
        if checks[icon] is True:
            candidates[key] = {icon}
            api_sources[key] = "warcraftdb-forever"
    except (requests.RequestException, ValueError):
        pass
    finally:
        time.sleep(0.5)
print(f"Warcraft DB: {len(api_sources)} recovered icons from {len(attempted)} attempted IDs")

report = []
for item in items:
    key = item_id(item)
    values = candidates.get(key, set())
    icon = next(iter(values)) if len(values) == 1 else ""
    existing = registry.get(key, {})
    if icon and checks.get(icon) is True and (not existing or existing.get("name", "").casefold() == item["name"].casefold()):
        registry[key] = {"name": item["name"], "icon": icon, "source": api_sources.get(key) or existing.get("source") or (item.get("fieldSources") or {}).get("icon") or "shared-metadata"}
        item["icon"] = url(icon)
        item.setdefault("fieldSources", {})["icon"] = registry[key]["source"]
        status = "verified"
    elif not key:
        status = "missing-id"
    elif len(values) > 1:
        status = "conflicting-icons"
    elif not icon:
        status = "missing-icon"
    else:
        status = "unverified"
    report.append({"id": key, "name": item["name"], "status": status})
registry_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2, sort_keys=True)+"\n", encoding="utf-8")
metadata_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
verified = sum(x["status"] == "verified" for x in report)
(ROOT / "icon-coverage.json").write_text(json.dumps({"total": len(report), "verified": verified, "items": report}, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
print(f"Verified icon coverage: {verified}/{len(report)}")
