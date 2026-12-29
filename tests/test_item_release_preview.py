import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.build_data_model import propagate_reviewed_corrections
from scripts.preview_item_release import compare_models, preview


class ReleasePreviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.paths = {name: root / (name + ".json") for name in ("items", "registry", "bis", "catalog", "presets")}
        tooltip = {"itemId": 42, "dataSource": "wow-forever-kb", "slot": "Head", "itemLevel": 10, "armor": 12, "stats": {"STRENGTH": 2}}
        items = {"items": [{"id": 42, "name": "Fixture", "slot": "Head", "item_level": 10, "tooltip": tooltip}],
                 "statDisplayRules": {"source": "wowsims-forever", "sourcePath": "fixture",
                    "ratingPerPercent": dict.fromkeys(("hit", "crit", "haste", "expertise", "dodge", "parry", "block"), 1)}}
        cls = {"id": "mage", "name": "Magier", "englishName": "Mage"}
        spec = {"id": "fire-mage", "classId": "mage", "name": "Fire Mage", "role": "dps"}
        bis = {"data": [{"item": "Other Fixture", "class": "Magier", "spec": "Fire Mage", "specId": "fire-mage", "slot": "Kopf", "faction": "Alliance", "rank": 1, "itemId": 43}]}
        presets = {"items": [{"id": 42, "name": "Fixture", "itemLevel": 99}]}
        payloads = {"items": items, "registry": {"version": 2, "items": {}}, "bis": bis,
                    "catalog": {"classes": [cls], "specs": [spec]}, "presets": presets}
        for key, payload in payloads.items():
            self.paths[key].write_text(json.dumps(payload))
        self.row = {"proposal_id": "1", "item_id": "42", "item_name": "Fixture", "field": "itemLevel", "observed_value": 10, "proposed_value": 11, "source": "Fixture source", "reason": "Fixture reason", "status": "approved"}

    def manifest(self, *rows):
        return {"version": 1, "proposals": list(rows)}

    def test_complete_real_builder_and_validator_two_isolated_runs(self):
        before = {k: p.read_bytes() for k, p in self.paths.items()}
        slot = dict(self.row, proposal_id="2", field="slot", observed_value="Head", proposed_value="Chest")
        stat = dict(self.row, proposal_id="3", field="stats.STRENGTH", observed_value=2, proposed_value=3)
        report = preview(self.paths, self.manifest(self.row, slot, stat))
        self.assertEqual(report["changedModelItems"], ["item:42"])
        self.assertEqual(len(report["changes"]), 3)
        self.assertEqual(report["candidate"]["items"]["42"]["fields"]["itemLevel"], 11)
        self.assertEqual({k: p.read_bytes() for k, p in self.paths.items()}, before)
        self.assertEqual(len(report["inputSha256"]["items"]), 64)

    def test_synthetic_smoke_and_no_report_export(self):
        report = preview(self.paths, smoke=True)
        self.assertEqual(report["mode"], "synthetic-smoke")
        cmd = [sys.executable, "scripts/preview_item_release.py", "--smoke", "--report", str(self.paths["items"].parent / "forbidden.json")]
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertFalse((self.paths["items"].parent / "forbidden.json").exists())

    def test_unrelated_or_unexpected_delta_fails(self):
        before = {"items": [{"id": "item:42", "itemId": "42", "name": "Fixture", "tooltip": {"itemLevel": 10}, "itemLevel": 99}], "bisEntries": []}
        after = copy.deepcopy(before)
        change = {"id": "42", "name": "Fixture", "field": "itemLevel", "previous": 10, "value": 11}
        propagate_reviewed_corrections({"item:42": dict(after["items"][0], tooltip={"itemLevel": 11})}, [change])
        after["items"][0]["tooltip"]["itemLevel"] = 11
        propagate_reviewed_corrections({"item:42": after["items"][0]}, [change])
        self.assertEqual(compare_models(before, after, [change]), ["item:42"])
        after["items"][0]["quality"] = 7
        with self.assertRaisesRegex(ValueError, "field delta"):
            compare_models(before, after, [change])
        after["bisEntries"].append({"id": "unexpected"})
        with self.assertRaisesRegex(ValueError, "outside"):
            compare_models(before, after, [change])

    def test_wrong_identity_or_lost_value_fails(self):
        change = {"id": "42", "name": "Fixture", "field": "itemLevel", "value": 11}
        for item in [{"itemId": "43", "name": "Fixture", "tooltip": {"itemLevel": 11}},
                     {"itemId": "42", "name": "Other", "tooltip": {"itemLevel": 11}},
                     {"itemId": "42", "name": "Fixture", "tooltip": {"itemLevel": 10}},
                     {"itemId": "42", "name": "Fixture", "tooltip": {"itemLevel": 11, "itemId": 43}}]:
            with self.subTest(item=item), self.assertRaises(ValueError):
                propagate_reviewed_corrections({"item": item}, [change])

    def test_missing_presets_preserves_existing_fallback(self):
        # BiS item is the target instead, so no simulator file is needed.
        self.paths["presets"].unlink()
        bis = json.loads(self.paths["bis"].read_text())
        bis["data"][0].update(item="Fixture", itemId=42)
        self.paths["bis"].write_text(json.dumps(bis))
        report = preview(self.paths, self.manifest(self.row))
        self.assertIsNone(report["inputSha256"]["presets"])


if __name__ == "__main__":
    unittest.main()
