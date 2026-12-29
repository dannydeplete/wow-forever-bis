"""Append-only correction history, isolated withdrawal preview and Pages receipt."""
import argparse
import copy
import hashlib
import json
import re
import tempfile
from pathlib import Path

if __package__:
    from .apply_item_corrections import ALLOWED, SLOTS, apply_registry, equal, identifier, nonempty, number, observed, prepare_release, read_json, require, review_metadata
    from .preview_item_release import build_model, compare_models
    from .item_correction_deployments import validate_archive
else:
    from apply_item_corrections import ALLOWED, SLOTS, apply_registry, equal, identifier, nonempty, number, observed, prepare_release, read_json, require, review_metadata
    from preview_item_release import build_model, compare_models
    from item_correction_deployments import validate_archive


def replay(history):
    """Reconstruct v2 registry from ordered events; retired IDs cannot be reused."""
    require(isinstance(history, dict) and set(history) == {"version", "events"} and type(history["version"]) is int and history["version"] == 1 and isinstance(history["events"], list), "Invalid correction history")
    registry = {"version": 2, "items": {}}
    known = {}
    for event in history["events"]:
        require(isinstance(event, dict), "Invalid history event")
        kind = event.get("action")
        pid = event.get("proposal_id")
        require(identifier(pid, 19), "Invalid history proposal ID")
        if kind == "add":
            require(set(event) == {"action", "proposal_id", "item_id", "item_name", "field", "value", "expected", "source", "reason"}, "Invalid addition event")
            key, name, field = event["item_id"], event["item_name"], event["field"]
            require(pid not in known and identifier(key) and nonempty(name, 200) and isinstance(field, str), f"Invalid or reused proposal: {pid}")
            review = {k: event[k] for k in ("proposal_id", "expected", "source", "reason")}
            review_metadata(review, pid)
            value = event["value"]
            require((field == "slot" and isinstance(value, str) and value in SLOTS) or ((field in ALLOWED or re.fullmatch(r"stats\.[A-Za-z][A-Za-z0-9_]{0,63}", field)) and number(value) and 0 <= value <= 1e9), f"Invalid history field/value: {pid}")
            require(not equal(event["expected"], value), f"Unchanged historical correction: {pid}")
            entry = registry["items"].setdefault(key, {"name": name, "fields": {}, "reviews": {}})
            require(entry["name"] == name and field not in entry["fields"], f"History field conflict: {key}/{field}")
            entry["fields"][field] = event["value"]
            entry["reviews"][field] = review
            known[pid] = {"event": event, "active": True}
        elif kind == "withdraw":
            require(set(event) in ({"action", "proposal_id", "reason"}, {"action", "proposal_id", "reason", "restored_value"}) and nonempty(event["reason"], 1000), "Invalid withdrawal event")
            record = known.get(pid)
            require(record is not None and record["active"], f"Unknown or inactive withdrawal: {pid}")
            original = record["event"]
            if "restored_value" in event:
                value = event["restored_value"]
                require(((original["field"] == "slot" and isinstance(value, str) and value in SLOTS) or (original["field"] != "slot" and number(value) and 0 <= value <= 1e9)) and not equal(value, original["expected"]), "Invalid confirmed recovery value")
            entry = registry["items"][original["item_id"]]
            del entry["fields"][original["field"]]
            del entry["reviews"][original["field"]]
            if not entry["fields"]:
                del registry["items"][original["item_id"]]
            record["active"] = False
        else:
            raise ValueError(f"Unknown history action: {kind}")
    return registry, known


def validate_history(registry, history, previous=None):
    reconstructed, known = replay(history)
    require(reconstructed == registry, "History does not match registry")
    if previous is not None:
        replay(previous)
        prefix = previous["events"]
        require(history["events"][:len(prefix)] == prefix, "Existing correction history is not append-only")
    return known


def change_from_event(event):
    return {"id": event["item_id"], "name": event["item_name"], "field": event["field"],
            "previous": event["expected"], "value": event["value"], "source": event["source"],
            "reason": event["reason"], "proposal_id": event["proposal_id"]}


def prepare_transition(raw, registry, history, manifest=None, withdraw=None, reason=None, recover_current=None):
    known = validate_history(registry, history)
    require((manifest is None) != (withdraw is None), "Select addition or withdrawal")
    next_history = copy.deepcopy(history)
    if manifest is not None:
        candidate, changes = prepare_release(raw, registry, manifest)
        for change in changes:
            next_history["events"].append({"action": "add", "proposal_id": change["proposal_id"],
                "item_id": change["id"], "item_name": change["name"], "field": change["field"],
                "value": change["value"], "expected": change["previous"], "source": change["source"], "reason": change["reason"]})
    else:
        require(identifier(withdraw, 19) and nonempty(reason, 1000), "Withdrawal needs exact proposal ID and reason")
        record = known.get(withdraw)
        require(record is not None and record["active"], "Proposal is not active")
        event = {"action": "withdraw", "proposal_id": withdraw, "reason": reason}
        if recover_current is not None:
            event["restored_value"] = recover_current
        next_history["events"].append(event)
        candidate, _ = replay(next_history)
        changes = [change_from_event(record["event"])]
    validate_history(candidate, next_history, history)
    return candidate, next_history, changes


def recovery_snapshot(raw, change, confirmed_current):
    """Build a hypothetical BEFORE snapshot; never rebase the active registry."""
    snapshot = copy.deepcopy(raw)
    matches = [item for item in snapshot["items"] if str(item.get("id") or "") == change["id"]]
    require(len(matches) == 1 and matches[0]["name"] == change["name"], "Recovery item identity missing or ambiguous")
    item = matches[0]
    field = change["field"]
    current = observed(item, field)
    require((field == "slot" and isinstance(current, str) and current in SLOTS) or (field != "slot" and number(current) and 0 <= current <= 1e9), "Recovery source value missing or invalid")
    require(equal(current, confirmed_current), "Recovery source value differs from explicit confirmation")
    require(not equal(current, change["previous"]), "Source has not drifted; use ordinary withdrawal")
    tooltip = item.get("tooltip") or {}
    item["tooltip"] = tooltip
    if field == "slot":
        item["slot"] = tooltip["slot"] = change["previous"]
    elif field.startswith("stats."):
        tooltip["stats"][field[6:]] = change["previous"]
    else:
        tooltip[field] = change["previous"]
        if field == "itemLevel":
            item["item_level"] = change["previous"]
    return snapshot, current


def preview_transition(inputs, manifest=None, withdraw=None, reason=None, recover_current=None):
    # Both builds use the identical, private snapshot, including the optional
    # simulator file's absence. Only explicit recovery may replace the target
    # baseline in a hypothetical before-build; the candidate uses untouched raw data.
    snapshots = {name: (None if name == "presets" and not path.exists() else path.read_bytes()) for name, path in inputs.items()}
    with tempfile.TemporaryDirectory(prefix="item-history-") as tmp:
        root = Path(tmp)
        local = {}
        for name, content in snapshots.items():
            local[name] = root / (name + ".json")
            if content is not None:
                local[name].write_bytes(content)
        raw, registry, history = [read_json(local[k]) for k in ("items", "registry", "history")]
        candidate, next_history, changes = prepare_transition(raw, registry, history, manifest, withdraw, reason, recover_current)
        require(recover_current is None or withdraw is not None, "Recovery is withdrawal-only")
        before_raw = raw
        restored = None
        if recover_current is not None:
            before_raw, restored = recovery_snapshot(raw, changes[0], recover_current)
        before_items, _ = apply_registry(before_raw, registry)
        after_items, _ = apply_registry(raw, candidate)
        before = build_model(root / "before", before_items, local)
        after = build_model(root / "after", after_items, local)
        # Reconstruct the old normalized item from the restored source values
        # and the removed correction. Compare in reverse for withdrawal.
        changed = compare_models(after, before, changes) if withdraw is not None else compare_models(before, after, changes)
        return {"version": 1, "mode": "recovery-withdrawal" if recover_current is not None else "withdrawal" if withdraw is not None else "addition",
                "restoredSourceValue": restored,
                "inputSha256": {name: hashlib.sha256(content).hexdigest() if content is not None else None for name, content in snapshots.items()},
                "changedModelItems": changed, "changes": changes, "candidate": candidate, "history": next_history}


def check_pending_recoveries(raw, registry, history, archive):
    """Revalidate explicit restoration values until a successful deployment is recorded."""
    known = validate_history(registry, history)
    validate_archive(archive)
    verified_count = max((row["event_count"] for row in archive["deployments"]), default=0)
    require(verified_count <= len(history["events"]), "Deployment archive exceeds current history")
    checked = 0
    for event in history["events"][verified_count:]:
        if event["action"] == "withdraw" and "restored_value" in event:
            recovery_snapshot(raw, change_from_event(known[event["proposal_id"]]["event"]), event["restored_value"])
            checked += 1
    return checked


def make_publication(registry, history, items, model, commit, run_id, attempt):
    known = validate_history(registry, history)
    require(re.fullmatch(r"[a-f0-9]{40}", commit) is not None and identifier(run_id, 19) and identifier(attempt, 10), "Invalid deployment identity")
    expected = [change_from_event(record["event"]) for record in known.values() if record["active"]]
    expected.sort(key=lambda row: row["proposal_id"])
    item_report = sorted(items.get("reviewedCorrections", []), key=lambda row: row["proposal_id"])
    model_report = sorted([row for item in model["items"] for row in item.get("reviewedCorrections", [])], key=lambda row: row["proposal_id"])
    require(item_report == expected and model_report == expected, "Packaged item/model reports disagree with active history")
    # Only current deployed state is verified by reading this artifact from the
    # live site. Older ledger events could have been committed but never deployed.
    return {"version": 1, "commit": commit, "run_id": run_id, "run_attempt": attempt,
            "events": [{k: v for k, v in event.items() if k not in {"source", "reason", "restored_value"}} for event in history["events"]]}


def exclusive_json(path, value):
    body = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)
    with path.open("x", encoding="utf-8") as handle:
        handle.write(body + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path("data/item-corrections.json"))
    parser.add_argument("--history", type=Path, default=Path("data/item-correction-history.json"))
    parser.add_argument("--items", type=Path, default=Path("data/bis-items.json"))
    parser.add_argument("--bis", type=Path, default=Path("data/current.json"))
    parser.add_argument("--catalog", type=Path, default=Path("data/class-spec-catalog.json"))
    parser.add_argument("--presets", type=Path, default=Path("data/wowsims-presets.json"))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--check-recoveries", action="store_true")
    parser.add_argument("--archive", type=Path, default=Path("data/item-correction-deployments.json"))
    mode.add_argument("--manifest", type=Path)
    mode.add_argument("--withdraw")
    mode.add_argument("--emit", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--reason")
    parser.add_argument("--recover-current", help="Explicit JSON value from current raw source, withdrawal only")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--model", type=Path, default=Path("data/model.json"))
    parser.add_argument("--commit")
    parser.add_argument("--run-id")
    parser.add_argument("--attempt")
    args = parser.parse_args()
    require(not args.previous or args.check, "--previous requires --check")
    require(not args.reason or args.withdraw, "--reason requires --withdraw")
    require(args.recover_current is None or args.withdraw, "--recover-current requires --withdraw")
    confirmed_current = json.loads(args.recover_current) if args.recover_current is not None else None
    require(args.recover_current is None or confirmed_current is not None, "Recovery requires a non-null current source value")
    require(not args.report or (args.manifest or args.withdraw), "--report requires preview")
    if args.check:
        known = validate_history(read_json(args.registry), read_json(args.history), read_json(args.previous) if args.previous else None)
        print(f"Correction history valid: {len(known)} proposals")
    elif args.check_recoveries:
        count = check_pending_recoveries(read_json(args.items), read_json(args.registry), read_json(args.history), read_json(args.archive))
        print(f"Confirmed {count} pending recovery source values")
    elif args.emit:
        require(args.commit and args.run_id and args.attempt, "Deployment identity required")
        receipt = make_publication(read_json(args.registry), read_json(args.history), read_json(args.items), read_json(args.model),
                                   args.commit, args.run_id, args.attempt)
        exclusive_json(args.emit, receipt)
    else:
        inputs = {k: getattr(args, k) for k in ("items", "registry", "history", "bis", "catalog", "presets")}
        report = preview_transition(inputs, read_json(args.manifest) if args.manifest else None, args.withdraw, args.reason, confirmed_current)
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        if args.report:
            exclusive_json(args.report, report)


if __name__ == "__main__":
    main()
