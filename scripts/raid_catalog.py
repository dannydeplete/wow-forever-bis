"""Prepare a reviewed, additive raid catalog migration. Never contacts a database."""
import argparse
import json
from pathlib import Path

ZONES = {"Hyjal Summit": "hyjal-summit", "Barrow Deeps": "barrow-deeps",
         "The Barrow Deeps": "barrow-deeps", "Onyxia's Lair": "onyxias-lair",
         "Onyxia's Lair (raid)": "onyxias-lair"}


def catalog(items):
    ids = set()
    zones = {key: set() for key in ZONES.values()}
    for item in items:
        raw = str(item.get("itemId"))
        tip = item.get("tooltip") or {}
        if not (raw.isascii() and raw.isdecimal() and not raw.startswith("0")
                and raw == str(tip.get("itemId")) and item.get("name")):
            continue
        n = int(raw)
        if n in ids or n > 2147483647:
            raise ValueError("duplicate or invalid item")
        ids.add(n)
        for source in tip.get("sources") or []:
            key = ZONES.get(source.get("zone"))
            if key and source.get("kind") == "drop":
                zones[key].add(n)
    return {"all": sorted(ids), "zones": {k: sorted(v) for k, v in zones.items()}}


def prepare(before, after):
    """Conservative updates only. Compare the complete expected version under a lock."""
    if set(before) != {"all", "zones"} or set(before["zones"]) != set(ZONES.values()):
        raise ValueError("unexpected snapshot shape")
    statements = []
    for key in ["all", *sorted(set(ZONES.values()))]:
        a, b = [v["all"] if key == "all" else v["zones"][key] for v in (before, after)]
        for values in (a, b):
            if (not isinstance(values, list) or not values or
                    any(type(i) is not int or not 0 < i <= 2147483647 for i in values)
                    or values != sorted(set(values))):
                raise ValueError("expected sorted positive IDs")
        if not set(a) <= set(b):
            raise ValueError("removal requires separate review: " + key)
        added = sorted(set(b) - set(a))
        if not added:
            continue
        if key == "all":
            statements.append(f"insert into public.raid_loot_ids select unnest(array{added});")
        else:
            statements.append(f"insert into public.raid_loot_zones select '{key}',unnest(array{added});")
    if not statements:
        return ""
    expected = json.dumps(before, sort_keys=True, separators=(",", ":"))
    return f"""-- Run in a transaction as migration owner. Review matching frontend IDs first.
lock table public.raid_loot_ids, public.raid_loot_zones in share row exclusive mode;
do $guard$
declare actual jsonb;
begin
 select jsonb_build_object(
   'all',(select jsonb_agg(item_id order by item_id) from public.raid_loot_ids),
   'zones',(select jsonb_object_agg(zone,ids) from
    (select zone,jsonb_agg(item_id order by item_id) ids from public.raid_loot_zones group by zone) z)
 ) into actual;
 if actual is distinct from '{expected}'::jsonb then raise exception 'stale catalog'; end if;
end $guard$;
""" + "\n".join(statements) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    current = json.loads(args.snapshot.read_text(encoding="utf-8"))
    candidate = catalog(json.loads(args.model.read_text(encoding="utf-8"))["items"])
    sql = prepare(current, candidate)
    if sql:
        args.output.mkdir()
        (args.output / "review.sql").write_text(sql, encoding="utf-8")
        (args.output / "allowed.json").write_text(json.dumps(candidate["all"]), encoding="utf-8")
    else:
        print("Catalog matches. No changes written.")
