import sys
import json
import importlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from source_diagnostics import source_snapshot, list_count, dictionary_count, icon_evidence, make_report
from build_item_icons import resolve, lookup


class SourceDiagnosticsTests(unittest.TestCase):
    def test_actual_fallback_endpoint_and_failed_attempts(self):
        value, report = source_snapshot(lambda url: {"first": {}, "second": [{"id": 42}]}[url],
                                        ["first", "second"], list_count)
        self.assertEqual(value, [{"id": 42}])
        self.assertEqual(report, {"status": "fallback", "url": "second", "records": 1,
                                 "attempts": [{"url":"first","status":"invalid"},{"url":"second","status":"available"}]})
        value, report = source_snapshot(lambda url: None, ["same", "same"], list_count)
        self.assertIsNone(value)
        self.assertEqual(report["url"], None)
        self.assertEqual(len(report["attempts"]), 1)
        self.assertEqual(report["status"], "unavailable")
        self.assertEqual(dictionary_count({"items":[1]}, "items"), 0)

    def test_exact_identity_icon_evidence_and_conflicting_sources(self):
        args = (42, {"id":42,"icon":"kb_icon"}, {"id":42,"icon":"sim_icon"},
                {"itemId":"42","icon":"bis_icon"}, {"42"}, {"42"}, "wow-forever-bis-list")
        icon, evidence = icon_evidence(*args)
        self.assertEqual((icon, evidence["source"], evidence["conflict"]), ("sim_icon", "wowsims", False))
        changed = list(args)
        changed[2] = {"id":99,"icon":"wrong"}
        icon, evidence = icon_evidence(*changed)
        self.assertEqual(icon, "")
        self.assertTrue(evidence["conflict"])
        self.assertEqual(evidence["wowSims"], ["99"])
        changed = list(args)
        changed[4] = {"42","43"}
        self.assertTrue(icon_evidence(*changed)[1]["conflict"])

    def test_conflict_blocks_new_mapping_without_erasing_registry(self):
        item = {"id":"42","name":"Fixture","icon":"","tooltip":{"itemId":42},
                "iconEvidence":{"conflict":True}}
        for baseline in ({}, {"42":{"name":"Fixture","icon":"known","source":"reviewed"}}):
            payload, registry, report = resolve({"items":[item]}, baseline, {"version":1,"items":{}},
                check=lambda _: self.fail("blocked icon should not be checked"),
                fetch=lambda *_: self.fail("blocked identity should not query API"))
            self.assertEqual(registry, baseline)
            self.assertEqual(report["counts"], {"identity-conflict":1})
            self.assertEqual(bool(payload["items"][0]["icon"]), bool(baseline))

    def test_lookup_reasons_and_rate_limit_deferrals(self):
        items = [{"id":str(i),"name":f"Item {i}","icon":""} for i in range(1,4)]
        _, _, report = resolve({"items":items}, {}, {"version":1,"items":{}},
                               check=lambda _:True, fetch=lambda key,name: ("", key=="2", "rate-limited" if key=="2" else "not-found"))
        self.assertEqual([row["lookup"] for row in report["items"]], ["not-found","rate-limited","deferred-rate-limit"])

    def test_api_exact_name_id_and_failure_distinctions(self):
        class RequestException(Exception):
            pass
        for status, response, expected in [
            (404, {}, "not-found"), (429, {}, "rate-limited"), (503, {}, "api-unavailable"),
            (200, [], "invalid-response"), (200, {"name":"Other"}, "name-mismatch"),
            (200, {"name":"Fixture","id":43}, "id-mismatch"),
            (200, {"name":"Fixture","id":42}, "no-icon"),
            (200, {"name":"Fixture","icon":"https://unknown.example/x"}, "unsupported-icon"),
            (200, {"name":"Fixture","id":42,"icon":"valid_icon"}, "candidate"),
        ]:
            fake = SimpleNamespace(RequestException=RequestException,
                get=lambda *a, **k: SimpleNamespace(status_code=status, json=lambda: response))
            with patch.dict(sys.modules, {"requests":fake}), patch("build_item_icons.time.sleep"):
                self.assertEqual(lookup("42","Fixture")[2], expected)

    def test_metadata_builder_records_real_fallback_url_and_source_conflict(self):
        with patch.dict(sys.modules, {"requests":SimpleNamespace()}):
            builder = importlib.import_module("build_bis_item_metadata")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bis, presets, out = (root / f for f in ("bis.json", "presets.json", "items.json"))
            ref = "a"*40
            bis.write_text(json.dumps({"meta":{"sourceId":"wow-forever-bis-list"},
                "data":[{"item":"Fixture","itemId":"42","icon":"source_icon"}]}))
            presets.write_text(json.dumps({"source":{"sourceRef":ref},"items":[]}))
            def fetch(url):
                if url == builder.KB_ITEMS_URL:
                    return [{"id":43,"name":"Fixture","icon":"wrong"}]
                if url == builder.KB_SOURCES_URL:
                    return []
                if url == builder.SIMS_URL:
                    return {"items":[{"id":42,"name":"Fixture","icon":"sim_icon"}]}
                if url == builder.LAST_VERIFIED_SIM_TOOLTIPS_URL:
                    return {"items":{"42":{}}}
                return None
            rules = {"sourceMode":"verified-fallback","ratingPerPercent":{"hit":10}}
            with patch.object(builder,"fetch_json",fetch), patch.object(builder,"load_stat_display_rules",return_value=rules), \
                 patch.object(builder,"tooltip_record",return_value={"itemId":43,"dataSource":"wow-forever-kb","sources":[]}), \
                 patch.object(builder,"wowsims_tooltip_record",return_value={"itemId":42,"dataSource":"wowsims","sources":[]}), \
                 patch.object(sys,"argv",["builder","--bis",str(bis),"--wowsims-presets",str(presets),"--output",str(out)]):
                self.assertEqual(builder.main(), 0)
            payload = json.loads(out.read_text())
            self.assertEqual(payload["sources"]["icons"], builder.SIMS_URL)
            self.assertEqual(payload["sourceHealth"]["wowSimsTooltips"]["status"],"fallback")
            self.assertTrue(payload["items"][0]["iconEvidence"]["conflict"])
            self.assertEqual(payload["items"][0]["icon"],"")

    def test_report_distinguishes_retained_snapshots_from_refresh(self):
        metadata = {"generatedAt":"2026-12-30T12:00:00Z", "sourceHealth":{},
                    "items":[{"name":"Test","iconEvidence":{"conflict":True}}]}
        icons = {"items":[{"name":"Test","lookup":"api-unavailable"}],"counts":{"missing-icon":1}}
        report = make_report(metadata, icons, {"data":[{}]}, {"items":[{}]}, "skipped","failure")
        self.assertEqual(report["snapshots"]["bis"]["status"], "retained")
        self.assertEqual(report["snapshots"]["presets"]["status"], "retained")
        self.assertEqual(report["coverage"]["identityConflicts"], 1)
        self.assertEqual(report["coverage"]["iconLookups"], {"api-unavailable":1})
        with self.assertRaises(ValueError):
            make_report(metadata, {**icons,"items":[{"name":"Different"}]}, {}, {}, "skipped","failure")


if __name__ == "__main__":
    unittest.main()
