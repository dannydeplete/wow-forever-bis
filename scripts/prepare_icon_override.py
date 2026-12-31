"""Merge one reviewed browser icon draft into a NEW candidate manifest."""
import argparse
import copy
import json
from pathlib import Path
from build_item_icons import resolve, require


def read(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "Duplicate JSON key")
            result[key] = value
        return result
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def merge(base, draft, metadata, registry, resolver=resolve):
    for value in (base, draft):
        require(isinstance(value, dict) and set(value) == {"version", "items"}
                and type(value["version"]) is int and value["version"] == 1
                and isinstance(value["items"], dict), "Invalid manifest")
    require(len(draft["items"]) == 1, "Exactly one draft required")
    key = next(iter(draft["items"]))
    require(key not in base["items"], "Existing override: explicit withdrawal/review required")
    candidate = copy.deepcopy(base)
    candidate["items"].update(copy.deepcopy(draft["items"]))
    # The same validator as publishing: exact ID, name, baseline and CDN proof.
    # resolve copies its inputs; no production files are written.
    resolver(metadata, registry, candidate)
    return candidate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path("data"))
    args = parser.parse_args()
    base = args.root / "item-icon-overrides.json"
    require(args.output.resolve() not in {base.resolve(), args.draft.resolve(),
            (args.root / "item-icons.json").resolve(), (args.root / "bis-items.json").resolve(),
            (args.root / "icon-coverage.json").resolve()}, "Output must be an independent new file")
    require(not args.output.exists(), "Output already exists")
    candidate = merge(read(base), read(args.draft), read(args.root / "bis-items.json"),
                      read(args.root / "item-icons.json"))
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(candidate, file, ensure_ascii=False, indent=2, sort_keys=True)
        file.write("\n")
    print("Candidate created; review diff and normalized model before publishing. No production files modified.")


if __name__ == "__main__":
    main()
