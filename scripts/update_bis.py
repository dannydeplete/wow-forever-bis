#!/usr/bin/env python3
"""Refresh all WoW Forever Raid P1 BiS lists from WoW Forever BiS List.

The source publishes 35 build pages. Each page contains the Alliance list and,
where it differs, a Horde override. If no Horde override is published, the
Alliance choices are shared. The output is replaced atomically only after all
35 pages have been fetched and validated.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup, Tag

BASE_URL = "https://wowforeverbislist.com/raidp1/"
SOURCE_ID = "wow-forever-bis-list"
USER_AGENT = "WoWForeverBiSWebsite/3.0 (+https://github.com/dannydeplete/wow-forever-bis; source attribution: wowforeverbislist.com)"
FACTIONS = ("Alliance", "Horde")

SLOT_LABELS = {
    "head": "Kopf",
    "neck": "Hals",
    "shoulder": "Schulter",
    "shoulders": "Schulter",
    "back": "Rücken",
    "chest": "Brust",
    "wrist": "Handgelenke",
    "wrists": "Handgelenke",
    "hands": "Hände",
    "waist": "Taille",
    "legs": "Beine",
    "feet": "Füße",
    "ring": "Finger",
    "rings": "Finger",
    "finger": "Finger",
    "trinket": "Schmuckstück",
    "trinkets": "Schmuckstück",
    "weapon": "Waffenhand",
    "main hand": "Waffenhand",
    "main-hand": "Waffenhand",
    "off hand": "Nebenhand",
    "off-hand": "Nebenhand",
    "shield": "Nebenhand",
    "ranged": "Distanz",
    "relic": "Distanz",
    "idol": "Distanz",
    "libram": "Distanz",
    "totem": "Distanz",
    "wand": "Distanz",
    "ammo": "Munition",
    "ammunition": "Munition",
    "quiver": "Köcher",
}
SOURCE_MARKERS = (
    "drop", "quest", "vendor", "crafted", "world drop", "pvp",
    "reputation", "raid", "dungeon", "profession", "reward",
)


def clean(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "").replace("\xa0", " ")).strip()


def key(value: object) -> str:
    return clean(value).casefold().replace("’", "'")


def source_url(source_path: str) -> str:
    return urljoin(BASE_URL, source_path.strip("/") + "/")


def load_specs(catalog_path: Path) -> list[dict]:
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    classes = {
        clean(record.get("id")): record
        for record in catalog.get("classes", [])
        if clean(record.get("id"))
    }
    output: list[dict] = []
    seen_ids: set[str] = set()
    seen_paths: set[str] = set()

    for spec in catalog.get("specs", []):
        source = spec.get("bisSource") or {}
        if source.get("provider") != SOURCE_ID:
            continue

        spec_id = clean(spec.get("id"))
        spec_name = clean(spec.get("name"))
        class_id = clean(spec.get("classId"))
        role = clean(spec.get("role"))
        class_record = classes.get(class_id)
        source_path = clean(source.get("sourcePath")).strip("/")
        heading = clean(source.get("heading"))

        if not spec_id or not spec_name or not class_record or not source_path or not heading:
            raise ValueError(f"Incomplete {SOURCE_ID} source mapping for {spec_name!r}")
        if role not in {"dps", "tank", "healer"}:
            raise ValueError(f"Unknown role {role!r} for BiS build {spec_name!r}")
        if spec_id in seen_ids:
            raise ValueError(f"Duplicate BiS spec id in catalog: {spec_id}")
        if source_path in seen_paths:
            raise ValueError(f"Duplicate source path: {source_path}")
        if not source_path.startswith(class_id + "/") or ".." in source_path.split("/"):
            raise ValueError(f"Invalid source path for {spec_name!r}: {source_path!r}")

        seen_ids.add(spec_id)
        seen_paths.add(source_path)
        output.append({
            "class_id": class_id,
            "class_slug": class_id,
            "class": clean(class_record.get("name")),
            "spec_id": spec_id,
            "spec": spec_name,
            "role": role,
            "source_path": source_path,
            "heading": heading,
        })

    if len(classes) != 9:
        raise ValueError(f"Expected 9 WoW Forever classes in the catalog, found {len(classes)}")
    if len(output) != 35:
        raise ValueError(f"Expected 35 curated {SOURCE_ID} builds, found {len(output)}")
    missing_classes = sorted(
        class_id for class_id in classes
        if not any(record["class_id"] == class_id for record in output)
    )
    if missing_classes:
        raise ValueError(f"Classes missing BiS source mappings: {', '.join(missing_classes)}")
    return output


def item_id_from_url(value: str) -> str:
    value = clean(value)
    match = re.search(r"(?:item[=/:-]|item-id[=:])([0-9]{2,})", value, re.I)
    return match.group(1) if match else ""


def get_image_url(img: Tag) -> str:
    value = img.get("src") or img.get("data-src") or img.get("data-lazy-src") or ""
    if not value and img.get("srcset"):
        value = clean(str(img.get("srcset")).split(",")[0].split(" ")[0])
    value = clean(value)
    if value.startswith("//"):
        return "https:" + value
    return urljoin(BASE_URL, value) if value else ""


def is_source_description(value: str) -> bool:
    folded = key(value)
    return any(folded.startswith(marker) for marker in SOURCE_MARKERS)


def top_level_parenthetical_groups(value: str) -> list[tuple[int, int, str]]:
    """Return balanced top-level parenthetical groups, including nested parentheses."""
    groups: list[tuple[int, int, str]] = []
    depth = 0
    start = -1
    for index, character in enumerate(value):
        if character == "(":
            if depth == 0:
                start = index
            depth += 1
        elif character == ")" and depth:
            depth -= 1
            if depth == 0 and start >= 0:
                groups.append((start, index + 1, value[start + 1:index].strip()))
                start = -1
    return groups


def extract_alternative_names(value: str) -> list[tuple[str, str]]:
    """Parse comma-separated alternatives while preserving commas inside item names."""
    groups = top_level_parenthetical_groups(value)
    if not groups:
        return [(clean(value).strip(" ,"), "")] if clean(value) else []

    output: list[tuple[str, str]] = []
    cursor = 0
    for start, end, details in groups:
        name = clean(value[cursor:start]).strip(" ,")
        if name:
            output.append((name, details))
        cursor = end
    tail = clean(value[cursor:]).strip(" ,")
    if tail:
        output.append((tail, ""))
    return output


def slot_for_line(text: str) -> tuple[str, str] | None:
    match = re.match(r"^\s*([^:]{2,24})\s*:\s*(.+)$", text)
    if not match:
        return None
    raw_slot = key(match.group(1)).strip()
    if raw_slot not in SLOT_LABELS:
        return None
    return raw_slot, SLOT_LABELS[raw_slot]


def parse_item_line(node: Tag) -> dict | None:
    text = clean(node.get_text(" ", strip=True))
    slot_match = slot_for_line(text)
    if not slot_match:
        return None
    raw_slot, slot_label = slot_match
    rest = text.split(":", 1)[1].strip()
    folded_rest = rest.casefold()

    alt_position = folded_rest.find("alternatives:")
    main_segment = rest[:alt_position].strip() if alt_position >= 0 else rest
    enchant = ""
    enchant_match = re.search(r",\s*enchant:\s*(.+?)(?=,\s*alternatives:|$)", main_segment, re.I)
    if enchant_match:
        enchant = clean(enchant_match.group(1)).rstrip(" ,")
        main_segment = main_segment[:enchant_match.start()].strip()

    item_links = [
        anchor for anchor in node.find_all("a", href=True)
        if "wowhead.com" in urlparse(str(anchor.get("href"))).netloc.casefold()
    ]
    primary_link = item_links[0] if item_links else None
    primary_name = clean(primary_link.get_text(" ", strip=True)) if primary_link else ""
    if not primary_name:
        groups = [group for group in top_level_parenthetical_groups(main_segment)
                  if is_source_description(group[2])]
        if groups:
            main_segment = main_segment[:groups[0][0]]
        primary_name = clean(main_segment).strip(" ,")
    if not primary_name:
        raise ValueError(f"Could not identify the recommended item in gear row: {text[:180]!r}")

    primary_href = ""
    primary_id = ""
    if primary_link:
        primary_href = urljoin(BASE_URL, str(primary_link.get("href")))
        primary_id = item_id_from_url(primary_href)
    if not primary_id:
        for element in [node, primary_link] if primary_link else [node]:
            if isinstance(element, Tag):
                values = " ".join(str(value) for value in element.attrs.values())
                primary_id = item_id_from_url(values)
                if primary_id:
                    break

    primary_source = ""
    for _, _, details in top_level_parenthetical_groups(main_segment):
        if is_source_description(details):
            primary_source = clean(details)
            break

    alternatives: list[tuple[str, str]] = []
    if alt_position >= 0:
        alternatives_text = rest[alt_position + len("alternatives:"):].strip()
        alternatives = extract_alternative_names(alternatives_text)

    icon = ""
    images = node.find_all("img")
    if images:
        icon = get_image_url(images[0])

    return {
        "rawSlot": raw_slot,
        "slot": slot_label,
        "item": primary_name,
        "itemId": primary_id,
        "itemUrl": primary_href,
        "icon": icon,
        "dropSource": primary_source,
        "enchant": enchant,
        "alternatives": alternatives,
        "rawText": text,
    }


def parse_gear_sections(soup: BeautifulSoup, expected_heading: str) -> dict[str, dict[str, list[dict]]]:
    h1 = soup.find("h1")
    if h1 is None:
        raise ValueError("Page title <h1> was not found")
    title = clean(h1.get_text(" ", strip=True))
    if key(expected_heading) not in key(title) or "phase 1 bis list" not in key(title):
        raise ValueError(
            f"Unexpected page heading: expected {expected_heading!r}, received {title!r}"
        )

    sections: dict[str, dict[str, list[dict]]] = {
        "Alliance": defaultdict(list),
        "Horde": defaultdict(list),
    }
    active_faction = "Alliance"

    for node in soup.descendants:
        if not isinstance(node, Tag):
            continue
        if node.name in {"h2", "h3", "h4"}:
            heading = key(node.get_text(" ", strip=True))
            if "talent build" in heading or "talent tree" in heading:
                break
            if "horde" in heading and ("difference" in heading or heading.startswith("horde")):
                active_faction = "Horde"
            elif "alliance" in heading and ("difference" in heading or heading.startswith("alliance")):
                active_faction = "Alliance"
            continue

        if node.name != "li" or node.find_parent("li") is not None:
            continue
        parsed = parse_item_line(node)
        if parsed:
            sections[active_faction][parsed["slot"]].append(parsed)

    if not sections["Alliance"]:
        raise ValueError(f"No Alliance gear rows found for {expected_heading}")
    return sections


def split_item_metadata(value: str) -> tuple[str, str]:
    """Strip explicit source/EP suffixes, never arbitrary commas in item names."""
    name = clean(value)
    match = re.search(r",\s*(?:drop|quest|vendor|crafted|world drop|pvp|reputation|raid|dungeon|profession|reward)\s*:", name, re.I)
    details = ""
    if match:
        details = name[match.start()+1:].strip()
        name = name[:match.start()].strip()
    name = re.sub(r",\s*\d+(?:\.\d+)?\s*EP\s*$", "", name, flags=re.I).strip()
    details = re.sub(r",\s*\d+(?:\.\d+)?\s*EP\s*$", "", details, flags=re.I).strip()
    if not details and re.search(r",\s*world drop$", name, re.I):
        name = name[:name.rfind(",")].strip()
        details = "World Drop"
    return name, details


def rows_for_faction(
    spec_def: dict,
    faction: str,
    grouped_slots: dict[str, list[dict]],
    source_page: str,
) -> tuple[list[dict], list[str]]:
    output: list[dict] = []
    slot_order = list(grouped_slots.keys())

    for slot, line_groups in grouped_slots.items():
        # Ring and trinket pages list two equipped positions separately. Preserve
        # the two first-choice items as the recommended pair, followed by runner-ups.
        if slot in {"Finger", "Schmuckstück"} and len(line_groups) >= 2:
            candidates: list[tuple[dict, int]] = []
            for position, line in enumerate(line_groups, start=1):
                candidates.append((line, position))
            max_alternatives = max((len(line["alternatives"]) for line in line_groups), default=0)
            for alternative_index in range(max_alternatives):
                for position, line in enumerate(line_groups, start=1):
                    alternatives = line["alternatives"]
                    if alternative_index < len(alternatives):
                        name, details = alternatives[alternative_index]
                        candidates.append(({
                            "item": name,
                            "itemId": "",
                            "itemUrl": "",
                            "icon": "",
                            "dropSource": details,
                            "enchant": "",
                            "alternatives": [],
                        }, position))
            normalised = candidates
        else:
            expanded: list[tuple[dict, int]] = []
            for position, line in enumerate(line_groups, start=1):
                expanded.append((line, position))
                for name, details in line["alternatives"]:
                    expanded.append(({
                        "item": name,
                        "itemId": "",
                        "itemUrl": "",
                        "icon": "",
                        "dropSource": details,
                        "enchant": "",
                        "alternatives": [],
                    }, position))
            normalised = expanded

        seen_names: set[str] = set()
        rank = 0
        for item, position in normalised:
            name, embedded_source = split_item_metadata(item.get("item"))
            if not name or key(name) in seen_names:
                continue
            seen_names.add(key(name))
            rank += 1
            if slot in {"Finger", "Schmuckstück"} and rank <= 2:
                note = "Empfohlenes Paar: Position 1+2"
            elif slot in {"Finger", "Schmuckstück"} and rank == 3:
                note = "Nächste Alternative nach dem empfohlenen Paar"
            else:
                note = ""
            item_id = clean(item.get("itemId"))
            item_url = clean(item.get("itemUrl"))
            if item_id and not item_url:
                item_url = f"https://www.wowhead.com/forever/item={item_id}"
            output.append({
                "faction": faction,
                "class": spec_def["class"],
                "classSlug": spec_def["class_slug"],
                "spec": spec_def["spec"],
                "specId": spec_def["spec_id"],
                "role": spec_def["role"],
                "slot": slot,
                "slotPosition": position,
                "rank": rank,
                "item": name,
                "note": note,
                "source": source_page,
                "dropSource": embedded_source or clean(item.get("dropSource")),
                "dropDetails": "",
                "enchant": clean(item.get("enchant")),
                "icon": clean(item.get("icon")),
                "itemId": item_id,
                "itemUrl": item_url,
            })

    unique_items = len({row["item"] for row in output})
    if len(output) < 20 or unique_items < 15 or len(slot_order) < 10:
        raise ValueError(
            f"Implausibly small BiS data for {faction} {spec_def['spec']}: "
            f"{len(output)} rows / {unique_items} items / {len(slot_order)} slots"
        )
    return output, slot_order


def parse_page(html: str, spec_def: dict) -> tuple[list[dict], dict[str, list[str]], str, str]:
    soup = BeautifulSoup(html, "html.parser")
    sections = parse_gear_sections(soup, spec_def["heading"])
    source_page = source_url(spec_def["source_path"])
    alliance = sections["Alliance"]
    horde = sections["Horde"]

    output: list[dict] = []
    slot_order_by_faction: dict[str, list[str]] = {}

    for faction in FACTIONS:
        grouped = alliance
        if faction == "Horde" and horde:
            # The source provides only changed Horde slots below the Alliance list.
            # Unchanged slots remain identical; a Horde row replaces its whole slot.
            grouped = {slot: list(lines) for slot, lines in alliance.items()}
            for slot, lines in horde.items():
                if slot in {"Finger", "Schmuckstück"} and len(lines) == 1 and len(grouped.get(slot, [])) >= 2:
                    # The source lists only the faction-specific replacement for one
                    # of the paired positions; retain the other Alliance first choice.
                    grouped[slot] = [list(lines)[0], grouped[slot][1]]
                else:
                    grouped[slot] = list(lines)
        rows, slot_order = rows_for_faction(spec_def, faction, grouped, source_page)
        output.extend(rows)
        slot_order_by_faction[f"{faction}|{spec_def['spec']}"] = slot_order

    text = soup.get_text(" ", strip=True)
    date_match = re.search(
        r"(?:updated(?:\s+on)?)\s+(\d{4}-\d{2}-\d{2})",
        text,
        re.I,
    )
    if not date_match:
        date_match = re.search(
            r"(?:updated(?:\s+on)?)\s+([A-Z][a-z]+\s+\d{1,2},\s+\d{4})",
            text,
            re.I,
        )
    source_updated = date_match.group(1) if date_match else "not exposed by source page"
    return output, slot_order_by_faction, source_page, source_updated


def fetch_page(session: requests.Session, url: str) -> str:
    last_error = None
    for attempt in range(3):
        try:
            response = session.get(url, timeout=(6, 20))
            if response.status_code in {403, 404, 410}:
                raise RuntimeError(f"HTTP {response.status_code} from source page: {url}")
            response.raise_for_status()
            if "text/html" not in response.headers.get("Content-Type", "text/html"):
                raise ValueError(f"Unexpected content type at {url}")
            if len(response.text) < 5_000:
                raise ValueError(f"Source page response is unexpectedly small ({len(response.text)} chars): {url}")
            return response.text
        except RuntimeError:
            raise
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_error}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/current.json")
    parser.add_argument("--catalog", default="data/class-spec-catalog.json")
    parser.add_argument("--delay", type=float, default=0.5)
    parser.add_argument("--validate-catalog-only", action="store_true")
    parser.add_argument("--check-source-access", action="store_true",
                        help="Fetch and parse representative DPS, healer and tank pages without changing the output")
    parser.add_argument("--dry-run", action="store_true",
                        help="Fetch and validate every catalog page but do not replace the output file")
    args = parser.parse_args()
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    spec_definitions = load_specs(Path(args.catalog))

    if args.validate_catalog_only:
        print(
            f"Validated {len(spec_definitions)} {SOURCE_ID} builds across "
            f"{len({item['class_id'] for item in spec_definitions})} classes."
        )
        return 0

    session = requests.Session()
    session.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
    })

    if args.check_source_access:
        representatives = [
            next(item for item in spec_definitions if item["spec_id"] == spec_id)
            for spec_id in ("balance-druid", "restoration-druid", "protection-warrior")
        ]
        for spec_def in representatives:
            url = source_url(spec_def["source_path"])
            html = fetch_page(session, url)
            rows, _, _, source_updated = parse_page(html, spec_def)
            print(
                f"OK {spec_def['spec']}: {len(rows)} faction rows, "
                f"source updated {source_updated}, URL {url}"
            )
        return 0

    all_rows: list[dict] = []
    slot_order: dict[str, list[str]] = {}
    source_pages: list[dict] = []
    update_dates: list[str] = []
    failures: list[str] = []

    for index, spec_def in enumerate(spec_definitions, start=1):
        url = source_url(spec_def["source_path"])
        print(f"[{index}/{len(spec_definitions)}] {spec_def['spec']}", flush=True)
        try:
            html = fetch_page(session, url)
            rows, order, canonical_url, source_updated = parse_page(html, spec_def)
            all_rows.extend(rows)
            slot_order.update(order)
            source_pages.append({
                "class": spec_def["class"],
                "spec": spec_def["spec"],
                "specId": spec_def["spec_id"],
                "url": canonical_url,
                "sourceUpdatedAt": source_updated,
                "factions": list(FACTIONS),
            })
            if source_updated != "not exposed by source page":
                update_dates.append(source_updated)
        except Exception as exc:
            failures.append(f"{spec_def['spec']}: {exc}")
            print(f"  ERROR: {exc}", file=sys.stderr, flush=True)
        if index < len(spec_definitions):
            time.sleep(max(0.0, args.delay))

    if failures:
        print(
            f"Refresh aborted; {len(failures)} of {len(spec_definitions)} source pages failed. "
            "Existing data file was not changed:",
            file=sys.stderr,
        )
        for failure in failures:
            print(" - " + failure, file=sys.stderr)
        return 2
    if len(source_pages) != len(spec_definitions):
        print(
            f"Refresh aborted: expected {len(spec_definitions)} validated pages, "
            f"got {len(source_pages)}.",
            file=sys.stderr,
        )
        return 3

    profile_count = len({(row["faction"], row["specId"]) for row in all_rows})
    expected_profiles = len(spec_definitions) * len(FACTIONS)
    if profile_count != expected_profiles:
        print(
            f"Refresh aborted: expected {expected_profiles} faction/spec profiles, got {profile_count}.",
            file=sys.stderr,
        )
        return 4
    if len(all_rows) < expected_profiles * 20:
        print(f"Refresh aborted: only {len(all_rows)} rows were parsed.", file=sys.stderr)
        return 5

    parsed_dates = []
    for value in update_dates:
        try:
            parsed_dates.append(datetime.strptime(value, "%Y-%m-%d").date())
        except ValueError:
            try:
                parsed_dates.append(datetime.strptime(value, "%B %d, %Y").date())
            except ValueError:
                pass
    source_updated = max(parsed_dates).isoformat() if parsed_dates else "not exposed by source pages"

    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    spec_names = [spec["spec"] for spec in spec_definitions]
    items = sorted({row["item"] for row in all_rows}, key=str.casefold)
    classes = sorted({spec["class"] for spec in spec_definitions}, key=str.casefold)
    payload = {
        "data": all_rows,
        "specs": spec_names,
        "items": items,
        "slotOrder": slot_order,
        "generated": datetime.now().astimezone().strftime("%d.%m.%Y"),
        "meta": {
            "provider": "WoW Forever BiS List",
            "sourceId": SOURCE_ID,
            "rankingType": "estimated-stat-weights",
            "phase": "Raid Phase 1",
            "scope": "All class/spec Raid BiS builds",
            "updatedAt": now,
            "sourceUpdatedAt": source_updated,
            "factionsAvailable": list(FACTIONS),
            "classCount": len(classes),
            "classNames": classes,
            "specCount": len(spec_names),
            "rowCount": len(all_rows),
            "itemCount": len(items),
            "sourcePages": source_pages,
            "notes": (
                "Top three source choices per slot for all 35 class/build pages and both factions. "
                "The source uses estimated stat weights and estimated effect values; these are not "
                "fully validated in-game results. The source lists only items currently discovered "
                "in WoW Forever and updates its lists daily. Ring and trinket first choices form the "
                "recommended pair."
            ),
        },
    }

    if args.dry_run:
        print(
            f"Dry run validated {len(source_pages)} source pages, {profile_count} faction/spec profiles, "
            f"{len(all_rows)} rows and {len(items)} distinct items. No output file was changed."
        )
        return 0

    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary_path.replace(output_path)
    print(
        f"Updated {output_path}: {len(all_rows)} rows, {len(items)} items, "
        f"{len(spec_names)} BiS builds, {len(classes)} classes, {len(FACTIONS)} factions"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
