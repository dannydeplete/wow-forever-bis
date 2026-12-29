"""Build two isolated normalized models from identical inputs, without publication."""
import argparse
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

if __package__:
    from .apply_item_corrections import apply_registry, identifier, number, prepare_release, read_json, require
    from .build_data_model import normalize
else:
    from apply_item_corrections import apply_registry, identifier, number, prepare_release, read_json, require
    from build_data_model import normalize

SCRIPTS = Path(__file__).resolve().parent


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False), encoding="utf-8")


def build_model(directory, items, inputs):
    directory.mkdir()
    items_path = directory / "items.json"
    model_path = directory / "model.json"
    write_json(items_path, items)
    subprocess.run([sys.executable, str(SCRIPTS / "build_data_model.py"),
                    "--items", str(items_path), "--bis", str(inputs["bis"]),
                    "--catalog", str(inputs["catalog"]), "--wowsims-presets", str(inputs["presets"]),
                    "--output", str(model_path)], check=True)
    subprocess.run([sys.executable, str(SCRIPTS / "validate_data_model.py"), "--model", str(model_path)], check=True)
    return read_json(model_path)


def compare_models(before, after, changes):
    """Reject any difference outside the declared target items and build timestamp."""
    def index(model):
        items = {item["id"]: item for item in model["items"]}
        require(len(items) == len(model["items"]), "Duplicate model identity")
        return items
    old, new = index(before), index(after)
    require(set(old) == set(new), "Normalized item identities changed")
    require({k: v for k, v in before.items() if k not in {"items", "generatedAt"}} ==
            {k: v for k, v in after.items() if k not in {"items", "generatedAt"}},
            "Unexpected change outside normalized items")
    by_numeric_id = {}
    for key, item in new.items():
        by_numeric_id.setdefault(str(item.get("itemId")), []).append(key)
    expected = {}
    for change in changes:
        targets = by_numeric_id.get(change["id"], [])
        require(len(targets) == 1, f"Missing or ambiguous normalized item: {change['id']}")
        expected.setdefault(targets[0], []).append(change)
    actual_changed = {key for key in old if old[key] != new[key]}
    require(actual_changed == set(expected), "Unexpected or missing normalized item changes")
    for key, rows in expected.items():
        # Reconstruct the complete permitted delta so unexpected fields on the
        # corrected item itself cannot slip through.
        permitted = copy.deepcopy(old[key])
        target = copy.deepcopy(new[key])
        for row in rows:
            field, value = row["field"], row["value"]
            require(normalize(target["name"]) == normalize(row["name"]), f"Normalized name mismatch: {key}")
            tooltip = permitted.setdefault("tooltip", {})
            if field.startswith("stats."):
                tooltip.setdefault("stats", {})[field[6:]] = value
            else:
                tooltip[field] = value
            model_field = {"itemLevel": "itemLevel", "slot": "catalogSlot"}.get(field)
            if model_field:
                permitted[model_field] = value
            permitted.setdefault("fieldSources", {})[model_field or field] = "reviewed-correction"
            permitted.setdefault("reviewedCorrections", []).append(row)
        # Registry insertion order may differ when a new field is added to an
        # earlier item; per-item existing review order is retained.
        for record in (permitted, target):
            if "reviewedCorrections" in record:
                record["reviewedCorrections"].sort(key=lambda row: row.get("proposal_id", ""))
        require(permitted == target, f"Unexpected or missing field delta: {key}")
    return sorted(actual_changed)


def smoke_manifest(raw, registry, baseline):
    """Create one synthetic correction from the real catalog, in memory only."""
    indexed = {str(item.get("itemId")): item for item in baseline["items"]}
    occupied = {review["proposal_id"] for entry in registry["items"].values() for review in entry.get("reviews", {}).values()}
    proposal_id = next(str(i) for i in range(1, len(occupied) + 2) if str(i) not in occupied)
    counts = {}
    for item in raw["items"]:
        key = str(item.get("id") or "")
        counts[key] = counts.get(key, 0) + 1
    for item in raw["items"]:
        key = str(item.get("id") or "")
        target = indexed.get(key)
        tooltip = item.get("tooltip") or {}
        level = tooltip.get("itemLevel")
        if (identifier(key) and counts[key] == 1 and key not in registry["items"]
                and target and normalize(target["name"]) == normalize(item["name"])
                and target.get("tooltip") == tooltip and number(level) and 0 <= level < 1e9):
            return {"version": 1, "proposals": [{"proposal_id": proposal_id, "item_id": key,
                "item_name": item["name"], "field": "itemLevel", "observed_value": level,
                "proposed_value": level + 1, "source": "CI synthetic fixture (never publish)",
                "reason": "Isolated normalized model smoke test", "status": "approved"}]}
    raise ValueError("No suitable uncorrected real-catalog item for isolated smoke test")


def preview(inputs, manifest=None, smoke=False):
    require((manifest is None) == smoke, "Select a real export or synthetic smoke test")
    # Snapshot all source inputs so both builds use precisely the same bytes.
    snapshots = {name: (None if name == "presets" and not path.exists() else path.read_bytes()) for name, path in inputs.items()}
    with tempfile.TemporaryDirectory(prefix="item-release-") as tmp:
        root = Path(tmp)
        local = {}
        for name, content in snapshots.items():
            local[name] = root / (name + ".json")
            if content is not None:
                local[name].write_bytes(content)
        raw, registry = read_json(local["items"]), read_json(local["registry"])
        before_items, _ = apply_registry(raw, registry)
        before = build_model(root / "before", before_items, local)
        if smoke:
            manifest = smoke_manifest(raw, registry, before)
        candidate, changes = prepare_release(raw, registry, manifest)
        after_items, _ = apply_registry(raw, candidate)
        after = build_model(root / "after", after_items, local)
        changed = compare_models(before, after, changes)
        report = {"version": 1, "mode": "synthetic-smoke" if smoke else "operator-preview",
                  "inputSha256": {name: hashlib.sha256(content).hexdigest() if content is not None else None for name, content in snapshots.items()},
                  "changedModelItems": changed, "changes": changes, "candidate": candidate}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--items", type=Path, default=Path("data/bis-items.json"))
    parser.add_argument("--registry", type=Path, default=Path("data/item-corrections.json"))
    parser.add_argument("--bis", type=Path, default=Path("data/current.json"))
    parser.add_argument("--catalog", type=Path, default=Path("data/class-spec-catalog.json"))
    parser.add_argument("--presets", type=Path, default=Path("data/wowsims-presets.json"))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--manifest", type=Path)
    mode.add_argument("--smoke", action="store_true")
    parser.add_argument("--report", type=Path, help="Optional NEW operator report; disallowed in synthetic mode")
    args = parser.parse_args()
    require(not (args.smoke and args.report), "Synthetic results cannot be exported")
    if args.report:
        require(not args.report.exists(), "Report path already exists")
    inputs = {k: getattr(args, k) for k in ("items", "registry", "bis", "catalog", "presets")}
    report = preview(inputs, read_json(args.manifest) if args.manifest else None, args.smoke)
    if args.smoke:
        print(f"Isolated synthetic correction passed: {len(report['changedModelItems'])} item, no unrelated model changes; nothing published.")
    else:
        body = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
        print(body)
        if args.report:
            with args.report.open("x", encoding="utf-8") as handle:
                handle.write(body + "\n")


if __name__ == "__main__":
    main()
