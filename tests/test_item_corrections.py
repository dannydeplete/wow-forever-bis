import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.apply_item_corrections import apply_registry, prepare_release, read_json


class Corrections(unittest.TestCase):
    def setUp(self):
        self.items = {"items": [{"id": 42, "name": "Fixture", "slot": "Head", "tooltip": {"armor": 12, "itemLevel": 10, "stats": {"STRENGTH": 2}}}]}
        self.registry = {"version": 2, "items": {}}
        self.row = {"proposal_id": "1", "item_id": "42", "item_name": "Fixture", "field": "armor", "observed_value": 12, "proposed_value": 14, "source": "Source A", "reason": "Reason A", "status": "approved"}

    def prepare(self, *rows, registry=None):
        return prepare_release(self.items, self.registry if registry is None else registry, {"version": 1, "proposals": list(rows)})

    def test_preview_and_apply_do_not_mutate_input(self):
        originals = copy.deepcopy((self.items, self.registry, self.row))
        candidate, report = self.prepare(self.row)
        self.assertEqual(report[0]["previous"], 12)
        self.assertEqual(report[0]["proposal_id"], "1")
        result, applied = apply_registry(self.items, candidate)
        self.assertEqual(result["items"][0]["tooltip"]["armor"], 14)
        self.assertEqual(applied, report)
        self.assertEqual((self.items, self.registry, self.row), originals)

    def test_two_fields_separate_sources_and_preserve_existing(self):
        candidate, _ = self.prepare(self.row)
        row2 = dict(self.row, proposal_id="2", field="stats.STRENGTH", observed_value=2, proposed_value=3, source="Source B")
        result, report = self.prepare(row2, registry=candidate)
        self.assertEqual(len(report), 1)
        self.assertEqual(result["items"]["42"]["reviews"]["armor"]["source"], "Source A")
        self.assertEqual(result["items"]["42"]["reviews"]["stats.STRENGTH"]["source"], "Source B")
        self.assertEqual(len(apply_registry(self.items, result)[1]), 2)

    def test_reject_duplicate_and_existing_fields(self):
        candidate, _ = self.prepare(self.row)
        for rows, base in [((self.row, self.row), self.registry), ((self.row,), candidate)]:
            with self.assertRaisesRegex(ValueError, "Registry conflict"):
                self.prepare(*rows, registry=base)
        with self.assertRaisesRegex(ValueError, "Duplicate proposal ID"):
            self.prepare(self.row, dict(self.row, field="itemLevel", observed_value=10, proposed_value=11))

    def test_reject_wrong_identity_and_stale_observation(self):
        for row in [dict(self.row, item_id="43"), dict(self.row, item_name="Other"), dict(self.row, observed_value=13), dict(self.row, observed_value=True), dict(self.row, field="stats.MISSING"), dict(self.row, status="pending"), dict(self.row, proposed_value=12), dict(self.row, proposed_value=True), dict(self.row, proposed_value=-1), dict(self.row, proposed_value=1e10)]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.prepare(row)

    def test_duplicate_catalog_id_fails(self):
        self.items["items"].append(copy.deepcopy(self.items["items"][0]))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.prepare(self.row)

    def test_ci_detects_drift_and_missing_review(self):
        candidate, _ = self.prepare(self.row)
        self.items["items"][0]["tooltip"]["armor"] = 13
        with self.assertRaisesRegex(ValueError, "Stale baseline"):
            apply_registry(self.items, candidate)
        self.items["items"][0]["tooltip"]["armor"] = 12
        del candidate["items"]["42"]["reviews"]["armor"]
        with self.assertRaisesRegex(ValueError, "field reviews"):
            apply_registry(self.items, candidate)

    def test_slot_fallback_and_item_level_mirrored(self):
        self.items["items"][0]["slot"] = None
        self.items["items"][0]["tooltip"]["slot"] = "Head"
        candidate, _ = self.prepare(dict(self.row, field="slot", observed_value="Head", proposed_value="Chest"), dict(self.row, proposal_id="2", field="itemLevel", observed_value=10, proposed_value=11))
        item = apply_registry(self.items, candidate)[0]["items"][0]
        self.assertEqual(item["slot"], "Chest")
        self.assertEqual(item["tooltip"]["slot"], "Chest")
        self.assertEqual(item["item_level"], 11)

    def test_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "duplicate.json"
            path.write_text('{"items": {}, "items": {}}')
            with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
                read_json(path)

    def test_cli_preview_no_overwrites_and_failed_build_preserves_input(self):
        with tempfile.TemporaryDirectory() as d:
            paths = [Path(d) / name for name in ("items.json", "registry.json", "manifest.json", "candidate.json")]
            for path, obj in zip(paths, (self.items, self.registry, {"version": 1, "proposals": [self.row]})):
                path.write_text(json.dumps(obj))
            before = [p.read_bytes() for p in paths[:3]]
            cmd = [sys.executable, "scripts/apply_item_corrections.py", "--items", str(paths[0]), "--registry", str(paths[1])]
            preview = cmd + ["--preview", str(paths[2]), "--candidate", str(paths[3])]
            self.assertEqual(subprocess.run(preview, capture_output=True).returncode, 0)
            self.assertNotEqual(subprocess.run(preview, capture_output=True).returncode, 0)
            self.assertEqual([p.read_bytes() for p in paths[:3]], before)
            broken = json.loads(paths[3].read_text())
            broken["items"]["42"]["reviews"]["armor"]["expected"] = 99
            paths[1].write_text(json.dumps(broken))
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(paths[0].read_bytes(), before[0])

    def test_empty_legacy_migration_and_nonempty_legacy_rejected(self):
        candidate, _ = self.prepare(self.row, registry={"version": 1, "items": {}})
        self.assertEqual(candidate["version"], 2)
        with self.assertRaisesRegex(ValueError, "legacy"):
            apply_registry(self.items, {"version": 1, "items": {"42": {"name": "Fixture", "fields": {"armor": 14}, "source": "A", "reason": "B"}}})


if __name__ == "__main__":
    unittest.main()
