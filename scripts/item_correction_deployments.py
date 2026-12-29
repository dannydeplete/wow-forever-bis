"""Append individual successful Pages deployments; no inferred historical releases."""
import argparse
import copy
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from .apply_item_corrections import atomic_write, identifier, read_json, require
else:
    from apply_item_corrections import atomic_write, identifier, read_json, require


def sha(value, digits):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{" + str(digits) + r"}", value) is not None


def active_proposals(receipt):
    require(isinstance(receipt, dict) and set(receipt) == {"version", "commit", "run_id", "run_attempt", "events"} and type(receipt["version"]) is int and receipt["version"] == 1 and sha(receipt["commit"], 40) and identifier(receipt["run_id"], 19) and identifier(receipt["run_attempt"], 10) and isinstance(receipt["events"], list), "Invalid public deployment receipt")
    seen, active, fields = set(), {}, set()
    for event in receipt["events"]:
        require(isinstance(event, dict) and identifier(event.get("proposal_id"), 19), "Invalid receipt event")
        pid = event["proposal_id"]
        if event.get("action") == "add":
            require(set(event) == {"action", "proposal_id", "item_id", "item_name", "field", "expected", "value"} and identifier(event["item_id"]) and isinstance(event["field"], str) and isinstance(event["item_name"], str), "Invalid receipt addition")
            field = (event["item_id"], event["field"])
            require(pid not in seen and field not in fields, "Duplicate receipt proposal or field")
            seen.add(pid)
            fields.add(field)
            active[pid] = field
        elif event.get("action") == "withdraw":
            require(set(event) == {"action", "proposal_id"} and pid in active, "Invalid receipt withdrawal")
            fields.remove(active.pop(pid))
        else:
            raise ValueError("Invalid receipt action")
    return sorted(active, key=int)


def validate_archive(archive, previous=None):
    require(isinstance(archive, dict) and set(archive) == {"version", "deployments"} and type(archive["version"]) is int and archive["version"] == 1 and isinstance(archive["deployments"], list), "Invalid deployment archive")
    keys = set()
    for row in archive["deployments"]:
        require(isinstance(row, dict) and set(row) == {"run_id", "run_attempt", "commit", "workflow_head_sha", "recorded_at", "receipt_sha256", "event_count", "active_proposal_ids"}, "Invalid deployment record")
        require(identifier(row["run_id"], 19) and identifier(row["run_attempt"], 10) and sha(row["commit"], 40) and sha(row["workflow_head_sha"], 40) and sha(row["receipt_sha256"], 64), "Invalid deployment identity")
        key = (row["run_id"], row["run_attempt"])
        require(key not in keys, "Duplicate deployment run/attempt")
        keys.add(key)
        require(isinstance(row["recorded_at"], str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00", row["recorded_at"]), "Invalid deployment timestamp")
        datetime.fromisoformat(row["recorded_at"])
        ids = row["active_proposal_ids"]
        require(type(row["event_count"]) is int and isinstance(ids, list) and all(identifier(pid, 19) for pid in ids) and ids == sorted(set(ids), key=int) and row["event_count"] >= len(ids), "Invalid active proposal set")
    if previous is not None:
        validate_archive(previous)
        prior = previous["deployments"]
        require(archive["deployments"][:len(prior)] == prior, "Deployment archive is not append-only")


def record_deployment(archive, receipt, raw_receipt, head_sha, run_id, attempt, timestamp):
    validate_archive(archive)
    active = active_proposals(receipt)
    require(receipt["run_id"] == run_id and receipt["run_attempt"] == attempt, "Receipt does not match successful run/attempt")
    new = {"run_id": run_id, "run_attempt": attempt, "commit": receipt["commit"], "workflow_head_sha": head_sha,
           "recorded_at": timestamp, "receipt_sha256": hashlib.sha256(raw_receipt).hexdigest(),
           "event_count": len(receipt["events"]), "active_proposal_ids": active}
    for existing in archive["deployments"]:
        if (existing["run_id"], existing["run_attempt"]) == (run_id, attempt):
            require(all(existing[k] == v for k, v in new.items() if k != "recorded_at"), "Conflicting already-recorded deployment")
            return archive
    candidate = copy.deepcopy(archive)
    candidate["deployments"].append(new)
    validate_archive(candidate, archive)
    return candidate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path("data/item-correction-deployments.json"))
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--receipt", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--head-sha")
    parser.add_argument("--run-id")
    parser.add_argument("--attempt")
    args = parser.parse_args()
    archive = read_json(args.archive)
    if args.check:
        validate_archive(archive, read_json(args.previous) if args.previous else None)
        print(f"Deployment archive valid: {len(archive['deployments'])} recorded successful deployments")
    else:
        require(not args.previous and args.head_sha and args.run_id and args.attempt, "Recording needs run identity")
        raw = args.receipt.read_bytes()
        candidate = record_deployment(archive, json.loads(raw), raw, args.head_sha, args.run_id, args.attempt, datetime.now(timezone.utc).isoformat(timespec="seconds"))
        if candidate != archive:
            atomic_write(args.archive, candidate)
            print("Recorded successful Pages deployment")
        else:
            print("Deployment already recorded")


if __name__ == "__main__":
    main()
