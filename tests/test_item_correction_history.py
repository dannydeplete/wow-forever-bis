import copy
import json
import unittest

from scripts.apply_item_corrections import apply_registry
from scripts.item_correction_history import check_pending_recoveries, make_publication, prepare_transition, preview_transition, validate_history
import test_item_release_preview as fixtures


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.ReleasePreviewTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.paths = dict(self.fixture.paths)
        self.paths["history"] = self.paths["items"].parent / "history.json"
        self.paths["history"].write_text('{"version":1,"events":[]}')
        self.raw = json.loads(self.paths["items"].read_text())
        self.empty = {"version": 2, "items": {}}
        self.history = {"version": 1, "events": []}
        self.row = self.fixture.row

    def add(self, *rows):
        return prepare_transition(self.raw, self.empty, self.history, self.fixture.manifest(*rows))

    def test_append_and_withdraw_one_field_preserves_another(self):
        row2 = dict(self.row, proposal_id="2", field="armor", observed_value=12, proposed_value=14)
        registry, history, _ = self.add(self.row, row2)
        candidate, ledger, _ = prepare_transition(self.raw, registry, history, withdraw="1", reason="Restore source")
        self.assertEqual(candidate["items"]["42"]["fields"], {"armor": 14})
        self.assertEqual(ledger["events"][:2], history["events"])
        self.assertFalse(validate_history(candidate, ledger, history)["1"]["active"])
        with self.assertRaises(ValueError):
            prepare_transition(self.raw, candidate, ledger, self.fixture.manifest(self.row))
        with self.assertRaises(ValueError):
            prepare_transition(self.raw, candidate, ledger, withdraw="1", reason="Again")

    def test_history_drift_and_tampering(self):
        registry, history, _ = self.add(self.row)
        with self.assertRaisesRegex(ValueError, "does not match"):
            validate_history(self.empty, history)
        new = copy.deepcopy(history)
        new["events"][0]["reason"] = "Changed"
        changed_registry = copy.deepcopy(registry)
        changed_registry["items"]["42"]["reviews"]["itemLevel"]["reason"] = "Changed"
        with self.assertRaisesRegex(ValueError, "append-only"):
            validate_history(changed_registry, new, history)

    def test_isolated_rollback_preserves_other_review_and_input_files(self):
        row2 = dict(self.row, proposal_id="2", field="armor", observed_value=12, proposed_value=14)
        report = preview_transition(self.paths, self.fixture.manifest(self.row, row2))
        self.paths["registry"].write_text(json.dumps(report["candidate"]))
        self.paths["history"].write_text(json.dumps(report["history"]))
        originals = {k: v.read_bytes() for k, v in self.paths.items()}
        rollback = preview_transition(self.paths, withdraw="1", reason="Restore source")
        self.assertEqual(rollback["changedModelItems"], ["item:42"])
        self.assertEqual(rollback["candidate"]["items"]["42"]["fields"], {"armor": 14})
        self.assertEqual({k: v.read_bytes() for k, v in self.paths.items()}, originals)

    def test_receipt_requires_both_reports_and_metadata(self):
        registry, history, changes = self.add(self.row)
        items, _ = apply_registry(self.raw, registry)
        model = {"items": [{"reviewedCorrections": changes}]}
        receipt = make_publication(registry, history, items, model, "a"*40, "123", "1")
        self.assertEqual(receipt["events"][0]["proposal_id"], "1")
        self.assertNotIn("source", receipt["events"][0])
        with self.assertRaisesRegex(ValueError, "disagree"):
            make_publication(registry, history, items, {"items": []}, "a"*40, "123", "1")

    def test_stale_baseline_blocks_preview(self):
        registry, history, _ = self.add(self.row)
        self.paths["registry"].write_text(json.dumps(registry))
        self.paths["history"].write_text(json.dumps(history))
        self.raw["items"][0]["tooltip"]["itemLevel"] = 20
        self.paths["items"].write_text(json.dumps(self.raw))
        with self.assertRaisesRegex(ValueError, "Stale baseline"):
            preview_transition(self.paths, withdraw="1", reason="Restore source")

    def test_explicit_recovery_restores_current_source_preserves_other_field(self):
        row2 = dict(self.row, proposal_id="2", field="armor", observed_value=12, proposed_value=14)
        registry, history, _ = self.add(self.row, row2)
        self.paths["registry"].write_text(json.dumps(registry))
        self.paths["history"].write_text(json.dumps(history))
        # Upstream now already equals the reviewed value. Recovery drops only
        # provenance and restores WoWSims' original top-level value if relevant.
        self.raw["items"][0]["tooltip"]["itemLevel"] = 11
        self.raw["items"][0]["item_level"] = 11
        self.paths["items"].write_text(json.dumps(self.raw))
        originals = {k: v.read_bytes() for k, v in self.paths.items()}
        rollback = preview_transition(self.paths, withdraw="1", reason="Source drift", recover_current=11)
        self.assertEqual(rollback["mode"], "recovery-withdrawal")
        self.assertEqual(rollback["restoredSourceValue"], 11)
        self.assertEqual(rollback["candidate"]["items"]["42"]["fields"], {"armor": 14})
        self.assertEqual({k: v.read_bytes() for k, v in self.paths.items()}, originals)
        with self.assertRaisesRegex(ValueError, "explicit confirmation"):
            preview_transition(self.paths, withdraw="1", reason="Source drift", recover_current=12)
        # Another stale correction must still fail closed.
        self.raw["items"][0]["tooltip"]["armor"] = 13
        self.paths["items"].write_text(json.dumps(self.raw))
        with self.assertRaisesRegex(ValueError, "Stale baseline"):
            preview_transition(self.paths, withdraw="1", reason="Source drift", recover_current=11)

    def test_recovery_rejects_missing_identity_and_no_drift(self):
        registry, history, _ = self.add(self.row)
        self.paths["registry"].write_text(json.dumps(registry))
        self.paths["history"].write_text(json.dumps(history))
        with self.assertRaisesRegex(ValueError, "Invalid confirmed recovery value"):
            preview_transition(self.paths, withdraw="1", reason="No drift", recover_current=10)
        self.raw["items"][0]["name"] = "Changed name"
        self.paths["items"].write_text(json.dumps(self.raw))
        with self.assertRaisesRegex(ValueError, "identity"):
            preview_transition(self.paths, withdraw="1", reason="Mismatch", recover_current=11)

    def test_recovery_confirmation_rechecked_until_recorded_deployment(self):
        registry, history, _ = self.add(self.row)
        self.raw["items"][0]["tooltip"]["itemLevel"] = 20
        next_registry, next_history, _ = prepare_transition(self.raw, registry, history, withdraw="1", reason="Source drift", recover_current=20)
        archive = {"version":1,"deployments":[]}
        self.assertEqual(check_pending_recoveries(self.raw,next_registry,next_history,archive),1)
        self.raw["items"][0]["tooltip"]["itemLevel"] = 21
        with self.assertRaisesRegex(ValueError, "explicit confirmation"):
            check_pending_recoveries(self.raw,next_registry,next_history,archive)
        from scripts.item_correction_deployments import record_deployment
        receipt = {"version":1,"commit":"a"*40,"run_id":"1","run_attempt":"1","events":[
            {"action":"add","proposal_id":"1","item_id":"42","item_name":"Fixture","field":"itemLevel","expected":10,"value":11},
            {"action":"withdraw","proposal_id":"1"}]}
        archive = record_deployment(archive,receipt,json.dumps(receipt).encode(),"b"*40,"1","1","2026-12-29T12:00:00+00:00")
        self.assertEqual(check_pending_recoveries(self.raw,next_registry,next_history,archive),0)


if __name__ == "__main__":
    unittest.main()
