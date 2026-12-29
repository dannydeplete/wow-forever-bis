import copy
import json
import unittest

from scripts.item_correction_deployments import record_deployment, validate_archive


class DeploymentArchiveTests(unittest.TestCase):
    def setUp(self):
        self.empty = {"version": 1, "deployments": []}
        self.add = {"action": "add", "proposal_id": "1", "item_id": "42", "item_name": "Fixture", "field": "armor", "expected": 12, "value": 14}
        self.receipt = {"version": 1, "commit": "a"*40, "run_id": "100", "run_attempt": "1", "events": [self.add]}
        self.ts = "2026-12-29T12:00:00+00:00"

    def record(self, archive, receipt, run_id=None, attempt=None):
        return record_deployment(archive, receipt, json.dumps(receipt).encode(), "b"*40, run_id or receipt["run_id"], attempt or receipt["run_attempt"], self.ts)

    def test_records_only_active_proposals_per_individual_run(self):
        first = self.record(self.empty, self.receipt)
        second = self.record(first, dict(self.receipt, run_id="101", events=[self.add, {"action": "withdraw", "proposal_id": "1"}]))
        self.assertEqual(first["deployments"][0]["active_proposal_ids"], ["1"])
        self.assertEqual(second["deployments"][1]["active_proposal_ids"], [])
        self.assertEqual(second["deployments"][:1], first["deployments"])
        self.assertEqual(self.empty["deployments"], [])

    def test_skipped_add_then_withdraw_is_not_claimed_active(self):
        receipt = dict(self.receipt, events=[self.add, {"action": "withdraw", "proposal_id": "1"}])
        record = self.record(self.empty, receipt)["deployments"][0]
        self.assertEqual(record["event_count"], 2)
        self.assertEqual(record["active_proposal_ids"], [])

    def test_idempotence_and_conflicting_replay(self):
        first = self.record(self.empty, self.receipt)
        self.assertEqual(self.record(first, self.receipt), first)
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            self.record(first, dict(self.receipt, commit="c"*40))
        retry = self.record(first, dict(self.receipt, run_attempt="2"))
        self.assertEqual(len(retry["deployments"]), 2)

    def test_mismatch_and_history_rewrite_blocked(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.record(self.empty, self.receipt, run_id="101")
        first = self.record(self.empty, self.receipt)
        rewritten = copy.deepcopy(first)
        rewritten["deployments"][0]["active_proposal_ids"] = []
        with self.assertRaisesRegex(ValueError, "append-only"):
            validate_archive(rewritten, first)
        with self.assertRaises(ValueError):
            self.record(self.empty, dict(self.receipt, events=[{"action": "withdraw", "proposal_id": "1"}]))


if __name__ == "__main__":
    unittest.main()
