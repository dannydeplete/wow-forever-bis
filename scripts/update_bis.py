#!/usr/bin/env python3
"""Refresh all WoW Forever Phase 1 class/spec Raid BiS lists from Zockify.

The script is fail-closed: it replaces data/current.json only after all 62
(faction x build) pages in the curated source catalog have been fetched and validated.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup, NavigableString, Tag

BASE_URL = "https://www.zockify.com/forever/bis/"
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

class SourceAccessDeniedError(RuntimeError):
    """Raised when the source explicitly denies automated access."""



def load_specs(catalog_path: Path) -> list[dict]:
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    classes = {
        clean(record.get("id")): record
        for record in catalog.get("classes", [])
        if clean(record.get("id"))
    }
    output: list[dict] = []
    seen_ids: set[str] = set()
    seen_sources: set[tuple[str, str]] = set()
    for spec in catalog.get("specs", []):
        source = spec.get("bisSource") or {}
        if source.get("provider") != "zockify":
            continue
        spec_id = clean(spec.get("id"))
        class_id = clean(spec.get("classId"))
        class_record = classes.get(class_id)
        class_slug = clean(source.get("classSlug"))
        spec_slug = clean(source.get("specSlug"))
        heading = clean(source.get("heading"))
        spec_name = clean(spec.get("name"))
        role = clean(spec.get("role"))
        if not spec_id or not spec_name or not class_record or not class_slug or not spec_slug or not heading:
            raise ValueError(f"Incomplete Zockify BiS source mapping for {spec.get('name')!r}")
        if role not in {"dps", "tank", "healer"}:
            raise ValueError(f"Unknown role {role!r} for BiS build {spec_name!r}")
        if spec_id in seen_ids:
            raise ValueError(f"Duplicate BiS spec id in catalog: {spec_id}")
        source_key = (class_slug, spec_slug)
        if source_key in seen_sources:
            raise ValueError(f"Duplicate Zockify BiS URL mapping: {class_slug}/{spec_slug}")
        if class_slug != class_id:
            raise ValueError(f"Class slug {class_slug!r} must match catalog class id {class_id!r}")
        seen_ids.add(spec_id)
        seen_sources.add(source_key)
        output.append({
            "class_id": class_id,
            "class_slug": class_slug,
            "class": clean(class_record.get("name")),
            "spec_id": spec_id,
            "spec_slug": spec_slug,
            "spec": spec_name,
            "heading": heading,
            "role": role,
        })
    if len(classes) != 9:
        raise ValueError(f"Expected 9 WoW Forever classes in the catalog, found {len(classes)}")
    if len(output) != 31:
        raise ValueError(f"Expected 31 curated Zockify BiS builds, found {len(output)}")
    if len({record["class_id"] for record in output}) != len(classes):
        raise ValueError("The Zockify BiS catalog does not cover every class")
    counts_by_class = {class_id: sum(item["class_id"] == class_id for item in output) for class_id in classes}
    if any(count == 0 for count in counts_by_class.values()):
        missing = [class_id for class_id, count in counts_by_class.items() if count == 0]
        raise ValueError(f"Classes missing BiS source mappings: {', '.join(sorted(missing))}")
    return output


FACTIONS = {"Horde": "horde", "Alliance": "alliance"}
SLOT_LABELS = {
    "head": "Kopf", "neck": "Hals", "shoulder": "Schulter", "shoulders": "Schulter",
    "back": "Rücken", "chest": "Brust", "wrist": "Handgelenke", "wrists": "Handgelenke",
    "hands": "Hände", "waist": "Taille", "legs": "Beine", "feet": "Füße",
    "finger": "Finger", "trinket": "Schmuckstück", "main hand": "Waffenhand",
    "main-hand": "Waffenhand", "off hand": "Nebenhand", "off-hand": "Nebenhand",
    "ranged": "Distanz", "ranged slot": "Distanz",
}
GENERIC_IMAGE_ALTS = {"image", "icon", "item", "equipment"}


def clean(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").replace("\xa0", " ")).strip()


def key(value: str) -> str:
    return clean(value).casefold().replace("’", "'")


def full_asset_url(value: str | None) -> str:
    value = clean(value or "")
    if not value:
        return ""
    if value.startswith("//"):
        return "https:" + value
    return urljoin("https://www.zockify.com", value)


def item_id_from_elements(elements: list[Tag | None]) -> str:
    attrs = []
    for element in elements:
        if element is not None:
            attrs.extend(str(value) for value in element.attrs.values())
    match = re.search(r"(?:item[=/:-]|item-id[=:])([0-9]{2,})", " ".join(attrs), re.I)
    return match.group(1) if match else ""


def get_image_url(img: Tag) -> str:
    src = img.get("src") or img.get("data-src") or img.get("data-lazy-src") or ""
    if not src and img.get("srcset"):
        src = clean(img.get("srcset").split(",")[0].split(" ")[0])
    return full_asset_url(src)


def parse_source_table(soup: BeautifulSoup) -> dict[str, dict[str, str]]:
    heading = next(
        (tag for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "strong", "b"])
         if "where to get this gear" in key(tag.get_text(" ", strip=True))),
        None,
    )
    if heading is None:
        raise ValueError("'Where to Get This Gear' section not found")
    table = heading.find_next("table")
    if table is None:
        raise ValueError("Loot source table not found after 'Where to Get This Gear'")

    sources: dict[str, dict[str, str]] = {}
    for tr in table.find_all("tr"):
        cells = tr.find_all(["td", "th"], recursive=False)
        if len(cells) < 2:
            continue

        images = cells[0].find_all("img")
        image_alt = clean(images[0].get("alt", "")) if images else ""
        cell_text = clean(cells[0].get_text(" ", strip=True))
        if cell_text.casefold().startswith(("image ", "icon ")):
            cell_text = clean(cell_text.split(" ", 1)[1])
        item = image_alt if image_alt and key(image_alt) not in GENERIC_IMAGE_ALTS else cell_text
        if not item or key(item) in {"item", "items"}:
            continue

        source = clean(cells[1].get_text(" ", strip=True))
        details = clean(cells[2].get_text(" ", strip=True)) if len(cells) > 2 else ""
        icon = get_image_url(images[0]) if images else ""
        item_id = item_id_from_elements([images[0] if images else None,
                                         images[0].find_parent("a") if images else None])
        sources[key(item)] = {
            "item": item, "dropSource": source, "dropDetails": details,
            "icon": icon, "itemId": item_id,
        }

    if len(sources) < 20:
        raise ValueError(f"Loot source table yielded only {len(sources)} items")
    return sources


def find_section_headings(soup: BeautifulSoup, source_heading: str):
    title = None
    target = key(source_heading + " Raid BiS")
    for tag in soup.find_all(["h1", "h2", "h3", "h4"]):
        text = key(tag.get_text(" ", strip=True))
        if target in text or (key(source_heading) in text and "raid bis" in text):
            title = tag
            break
    if title is None:
        raise ValueError(f"Spec heading not found: {source_heading} Raid BiS")

    where = next(
        (tag for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "strong", "b"])
         if "where to get this gear" in key(tag.get_text(" ", strip=True))),
        None,
    )
    if where is None:
        raise ValueError("Gear source section heading missing")
    return title, where


def slot_for_text(text: str) -> str | None:
    normalized = key(text).rstrip(" :(")
    for candidate, label in SLOT_LABELS.items():
        if normalized == candidate:
            return label
    # Slot headings can contain an enchant description in parentheses.
    for candidate, label in SLOT_LABELS.items():
        if normalized.startswith(candidate + " "):
            return label
    return None


def parse_ranked_items(
    soup: BeautifulSoup, spec_name: str, source_map: dict[str, dict[str, str]]
) -> dict[str, list[str]]:
    title, where = find_section_headings(soup, spec_name)
    nodes = list(soup.descendants)
    start, end = nodes.index(title), nodes.index(where)
    current_slot: str | None = None
    ranked: dict[str, list[str]] = {}
    item_keys = set(source_map)

    def add_item(name: str) -> None:
        if current_slot is None:
            return
        item_key = key(name)
        if item_key not in item_keys:
            return
        values = ranked.setdefault(current_slot, [])
        canonical = source_map[item_key]["item"]
        if canonical not in values:
            values.append(canonical)

    for node in nodes[start + 1:end]:
        if isinstance(node, NavigableString):
            value = clean(str(node))
            # Prefer exact item-name matches before checking for slot headings.
            if key(value) in item_keys:
                add_item(value)
                continue
            possible_slot = slot_for_text(value)
            if possible_slot:
                current_slot = possible_slot
                ranked.setdefault(current_slot, [])
        elif isinstance(node, Tag) and node.name == "img":
            alt = clean(node.get("alt", ""))
            if alt and key(alt) in item_keys:
                add_item(alt)

    if len(ranked) < 10:
        raise ValueError(f"Only {len(ranked)} gear slots parsed for {spec_name}")
    if any(not names for names in ranked.values()):
        empty = [slot for slot, names in ranked.items() if not names]
        raise ValueError(f"Empty gear slots parsed for {spec_name}: {', '.join(empty)}")
    return ranked


def fetch_page(session: requests.Session, url: str) -> str:
    last_error = None
    for attempt in range(3):
        try:
            response = session.get(url, timeout=(4, 8))
            if response.status_code == 403:
                raise SourceAccessDeniedError(
                    f"Source denies automated requests with HTTP 403 at {url}. "
                    "No partial BiS refresh will be published."
                )
            response.raise_for_status()
            if "text/html" not in response.headers.get("Content-Type", "text/html"):
                raise ValueError(f"Unexpected content type at {url}")
            return response.text
        except SourceAccessDeniedError:
            raise
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_error}")


def parse_page(html: str, faction: str, spec_def: dict) -> tuple[list[dict], list[str], str]:
    soup = BeautifulSoup(html, "html.parser")
    source_map = parse_source_table(soup)
    ranked = parse_ranked_items(soup, spec_def["heading"], source_map)
    source_url = (
        f"{BASE_URL}?class={spec_def['class_slug']}&faction={FACTIONS[faction]}"
        f"&phase=raid&spec={spec_def['spec_slug']}"
    )
    output: list[dict] = []
    for slot, names in ranked.items():
        for rank, item in enumerate(names[:3], start=1):
            meta = source_map.get(key(item), {})
            if slot in {"Finger", "Schmuckstück"} and rank <= 2:
                note = "Empfohlenes Paar: Position 1+2"
            elif slot in {"Finger", "Schmuckstück"} and rank == 3:
                note = "Nächste Alternative nach dem empfohlenen Paar"
            else:
                note = ""
            item_id = meta.get("itemId", "")
            item_url = f"https://www.wowhead.com/forever/item={item_id}" if item_id else ""
            output.append({
                "faction": faction,
                "class": spec_def["class"],
                "classSlug": spec_def["class_slug"],
                "spec": spec_def["spec"],
                "specId": spec_def["spec_id"],
                "role": spec_def["role"],
                "slot": slot,
                "rank": rank,
                "item": item,
                "note": note,
                "source": source_url,
                "dropSource": meta.get("dropSource", ""),
                "dropDetails": meta.get("dropDetails", ""),
                "icon": meta.get("icon", ""),
                "itemId": item_id,
                "itemUrl": item_url,
            })

    unique_items = len({row["item"] for row in output})
    if len(output) < 25 or unique_items < 20:
        raise ValueError(
            f"Implausibly small BiS data for {faction} {spec_def['spec']}: "
            f"{len(output)} rows / {unique_items} items"
        )
    return output, list(ranked), source_url


def extract_source_update_date(html: str) -> str:
    text = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
    match = re.search(r"Updated on\s+([A-Z][a-z]+\s+\d{1,2},\s+\d{4})", text)
    return match.group(1) if match else "not exposed by source page"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/current.json")
    parser.add_argument("--catalog", default="data/class-spec-catalog.json")
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--validate-catalog-only", action="store_true", help="Validate the 31-build source manifest without making HTTP requests")
    parser.add_argument("--probe-live", action="store_true", help="Probe one Horde and one Alliance BiS page without writing the data file")
    args = parser.parse_args()
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    spec_definitions = load_specs(Path(args.catalog))
    if args.validate_catalog_only:
        class_count = len({item["class_id"] for item in spec_definitions})
        print(f"Validated {len(spec_definitions)} Zockify BiS builds across {class_count} classes.")
        return 0

    session = requests.Session()
    session.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
    })

    if args.probe_live:
        probe_spec = next((item for item in spec_definitions if item["spec_id"] == "balance-druid"), spec_definitions[0])
        for faction in FACTIONS:
            url = (
                f"{BASE_URL}?class={probe_spec['class_slug']}&faction={FACTIONS[faction]}"
                f"&phase=raid&spec={probe_spec['spec_slug']}"
            )
            html = fetch_page(session, url)
            rows, _, _ = parse_page(html, faction, probe_spec)
            print(f"Probe passed: {faction} {probe_spec['spec']} · {len(rows)} BiS rows · {len(html)} HTML characters.")
        return 0

    all_rows: list[dict] = []
    session.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
    })

    all_rows: list[dict] = []
    slot_order: dict[str, list[str]] = {}
    source_pages: list[dict] = []
    update_dates: list[str] = []
    failures: list[str] = []

    jobs = [(faction, spec) for faction in FACTIONS for spec in spec_definitions]
    for index, (faction, spec_def) in enumerate(jobs, start=1):
        url = (
            f"{BASE_URL}?class={spec_def['class_slug']}&faction={FACTIONS[faction]}"
            f"&phase=raid&spec={spec_def['spec_slug']}"
        )
        print(f"[{index}/{len(jobs)}] {faction}: {spec_def['spec']}", flush=True)
        try:
            html = fetch_page(session, url)
            rows, order, canonical_url = parse_page(html, faction, spec_def)
            all_rows.extend(rows)
            slot_order[f"{faction}|{spec_def['spec']}"] = order
            source_pages.append({
                "faction": faction,
                "class": spec_def["class"],
                "spec": spec_def["spec"],
                "specId": spec_def["spec_id"],
                "url": canonical_url,
            })
            update_dates.append(extract_source_update_date(html))
        except SourceAccessDeniedError as exc:
            failures.append(f"{faction} / {spec_def['spec']}: {exc}")
            print(f"  FATAL: {exc}", file=sys.stderr, flush=True)
            break
        except Exception as exc:
            failures.append(f"{faction} / {spec_def['spec']}: {exc}")
            print(f"  ERROR: {exc}", file=sys.stderr, flush=True)
        if index < len(jobs):
            time.sleep(max(0.0, args.delay))

    expected_pages = len(jobs)
    if failures:
        print(
            f"Refresh aborted; {len(failures)} of {expected_pages} source pages failed. "
            "Existing data file was not changed:",
            file=sys.stderr,
        )
        for failure in failures:
            print(" - " + failure, file=sys.stderr)
        return 2
    if len(source_pages) != expected_pages:
        print(
            f"Refresh aborted: expected {expected_pages} validated pages, got {len(source_pages)}.",
            file=sys.stderr,
        )
        return 3
    if len(all_rows) < expected_pages * 25:
        print(
            f"Refresh aborted: only {len(all_rows)} rows were parsed from {expected_pages} pages.",
            file=sys.stderr,
        )
        return 4

    parsed_dates = []
    for value in update_dates:
        try:
            parsed_dates.append(datetime.strptime(value, "%B %d, %Y").date())
        except ValueError:
            pass
    source_updated = max(parsed_dates).strftime("%B %d, %Y") if parsed_dates else "not exposed by source pages"

    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    specs = [spec["spec"] for spec in spec_definitions]
    items = sorted({row["item"] for row in all_rows}, key=str.casefold)
    classes = sorted({spec["class"] for spec in spec_definitions}, key=str.casefold)
    payload = {
        "data": all_rows,
        "specs": specs,
        "items": items,
        "slotOrder": slot_order,
        "generated": datetime.now().astimezone().strftime("%d.%m.%Y"),
        "meta": {
            "provider": "Zockify WoW Forever BiS lists",
            "phase": "Raid Phase 1",
            "scope": "All class/spec Raid BiS builds",
            "updatedAt": now,
            "sourceUpdatedAt": source_updated,
            "factionsAvailable": list(FACTIONS),
            "classCount": len(classes),
            "classNames": classes,
            "specCount": len(specs),
            "rowCount": len(all_rows),
            "itemCount": len(items),
            "sourcePages": source_pages,
            "notes": (
                "Top three listed choices per slot for all class/spec builds and both factions. "
                "For rings and trinkets the first two entries form the recommended pair. "
                "Healer and tank lists preserve their source-specific roles."
            ),
        },
    }

    # Atomic replacement: a failed run can never leave a partially written JSON file.
    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary_path.replace(output_path)
    print(
        f"Updated {output_path}: {len(all_rows)} rows, {len(items)} items, "
        f"{len(specs)} BiS builds, {len(classes)} classes, {len(FACTIONS)} factions"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
