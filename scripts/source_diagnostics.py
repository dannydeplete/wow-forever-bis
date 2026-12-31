"""Build-scoped public source provenance and icon-identity evidence."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path


def source_snapshot(fetch, candidates, count):
    """Select the first structurally usable snapshot and report actual endpoint.

    count returns a positive record count, or zero for an unusable payload.
    An unavailable endpoint is not evidence that an item does not exist.
    """
    attempts = []
    for address in dict.fromkeys(candidates):
        payload = fetch(address)
        amount = count(payload) if payload is not None else 0
        attempts.append({"url": address, "status": "available" if amount else
                         "unavailable" if payload is None else "invalid"})
        if amount:
            return payload, {"status": "available" if len(attempts) == 1 else "fallback",
                             "url": address, "records": amount, "attempts": attempts}
    return None, {"status": "unavailable", "url": None, "records": 0, "attempts": attempts}


def list_count(value):
    return len(value) if isinstance(value, list) and all(isinstance(row, dict) for row in value) else 0


def dictionary_count(value, key):
    return list_count(value.get(key)) if isinstance(value, dict) else 0


def tooltip_count(value):
    if not isinstance(value, dict) or not isinstance(value.get("items"), dict):
        return 0
    return len(value["items"])


def numeric_id(value):
    value = str(value or "")
    return value if re.fullmatch(r"[1-9][0-9]{0,18}", value) else ""


def icon_evidence(canonical, kb, sim, fallback, bis_ids, preset_ids, bis_source):
    """Record the selected identities, not merely a name-based match.

    Distinct numeric identities block automatic discovery; explicit identity
    reconciliation is a separate task. No icon artwork is inferred by name.
    """
    canonical = numeric_id(canonical)
    evidence = {
        "canonical": canonical,
        "knowledgeBase": [numeric_id(kb.get("id"))] if numeric_id(kb.get("id")) else [],
        "wowSims": [numeric_id(sim.get("id"))] if numeric_id(sim.get("id")) else [],
        "biS": sorted({numeric_id(v) for v in bis_ids} - {""}),
        "presets": sorted({numeric_id(v) for v in preset_ids} - {""}),
    }
    distinct = {v for key, values in evidence.items() if key != "canonical" for v in values}
    evidence["conflict"] = len(distinct | ({canonical} if canonical else set())) > 1
    evidence["source"] = None
    if not evidence["conflict"] and canonical:
        for record, field, source in ((sim, "id", "wowsims"), (kb, "id", "wow-forever-kb"),
                                       (fallback, "itemId", bis_source)):
            if numeric_id(record.get(field)) == canonical and record.get("icon"):
                evidence["source"] = source
                return record["icon"], evidence
    return "", evidence


def pipeline_state(outcome, present):
    if outcome == "success":
        return "refreshed" if present else "unavailable"
    if outcome == "failure":
        return "retained" if present else "unavailable"
    if outcome == "skipped":
        return "retained" if present else "unavailable"
    return "unknown" if present else "unavailable"


def make_report(metadata, icons, bis, presets, refresh, preset_refresh):
    rows = metadata["items"]
    sources = metadata["sourceHealth"]
    icon_rows = icons["items"]
    if len(rows) != len(icon_rows) or any(row["name"] != icon["name"] for row, icon in zip(rows, icon_rows)):
        raise ValueError("Icon and metadata reports are from different builds")
    meta = bis.get("meta") or {}
    preset_source = presets.get("source") or {}
    return {
        "version": 1,
        "generatedAt": metadata["generatedAt"],
        "sourcePolicy": metadata.get("sourcePolicy"),
        "setMatches": sum(row.get("identityResolution", {}).get("rule") == "equipment-set" for row in rows),
        "raidMatches": sum(row.get("identityResolution", {}).get("rule") == "raid-drop-vs-craft" for row in rows),
        "sources": sources,
        "snapshots": {
            "bis": {"status": pipeline_state(refresh, bool(bis.get("data"))), "outcome": refresh,
                    "records": len(bis.get("data", [])), "updatedAt": meta.get("updatedAt"),
                    "sourceUpdatedAt": meta.get("sourceUpdatedAt"), "sourceId": meta.get("sourceId")},
            "presets": {"status": pipeline_state(preset_refresh, bool(presets.get("items"))),
                        "outcome": preset_refresh, "records": len(presets.get("items", [])),
                        "sourceRef": preset_source.get("sourceRef")},
        },
        "coverage": {
            "items": len(rows),
            "tooltips": dict(Counter((row.get("tooltip") or {}).get("dataSource") or "missing" for row in rows)),
            "identityConflicts": sum((row.get("iconEvidence") or {}).get("conflict") is True for row in rows),
            "icons": icons["counts"],
            "iconLookups": dict(Counter(row.get("lookup", "not-attempted") for row in icon_rows)),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", default="unknown")
    parser.add_argument("--presets", default="unknown")
    parser.add_argument("--root", type=Path, default=Path("data"))
    args = parser.parse_args()
    def read(name, optional=False):
        path = args.root / name
        return {} if optional and not path.exists() else json.loads(path.read_text(encoding="utf-8"))
    report = make_report(read("bis-items.json"), read("icon-coverage.json"), read("current.json"),
                         read("wowsims-presets.json", True), args.refresh, args.presets)
    (args.root / "source-health.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("Source evidence:", json.dumps(report["coverage"], ensure_ascii=False))
    print("Source snapshots:", {k: v["status"] for k, v in report["sources"].items()})


if __name__ == "__main__":
    main()
