import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_item_icons import resolve, icon_name, url
from build_data_model import propagate_reviewed_icons


class IconTests(unittest.TestCase):
    def item(self, id="42", name="Test", icon="incoming", **kw):
        return {"id": id, "name": name, "icon": icon, **kw}

    def run_build(self, items, registry=None, overrides=None, check=lambda _: True, fetch=None):
        def unexpected(*args):
            self.fail(f"Unexpected fallback: {args}")
        return resolve({"items": items}, registry or {}, {"version":1,"items":overrides or {}}, check, fetch or unexpected)

    def test_existing_mapping_never_replaced_on_outage_or_404(self):
        for result, status in [(None, "check-unavailable"), (False, "broken-icon"), (True,"verified")]:
            reg = {"42":{"name":"Test","icon":"known","source":"verified-source"}}
            payload, new, report = self.run_build([self.item()], reg, check=lambda _: result)
            self.assertEqual(new, reg)
            self.assertEqual(payload["items"][0]["icon"], url("known"))
            self.assertEqual(report["items"][0]["status"], status)

    def test_identity_conflicts_do_not_mutate_registry(self):
        reg = {"42":{"name":"Other","icon":"known","source":"source"}}
        cases = [([self.item()], reg), ([self.item(), self.item(name="Different")], {}),
                 ([self.item(tooltip={"itemId":99}), self.item(id="99")], {})]
        for items, registry in cases:
            _, new, report = self.run_build(items, registry)
            self.assertEqual(new, registry)
            self.assertEqual(report["counts"], {"identity-conflict":len(items)})

    def test_conflicting_unregistered_candidates_block_fallback(self):
        _, reg, report = self.run_build([self.item(), self.item(icon="alternative")])
        self.assertEqual(reg, {})
        self.assertEqual(report["counts"], {"conflicting-icons":2})

    def test_new_mapping_and_report_baseline(self):
        _, reg, report = self.run_build([self.item()])
        self.assertEqual(reg["42"]["icon"], "incoming")
        self.assertEqual(report["items"][0]["registryIcon"], "incoming")
        self.assertEqual(report["verified"], 1)

    def test_missing_and_broken_candidate_fallback(self):
        for initial in ("", "incoming"):
            payload, reg, report = self.run_build([self.item(icon=initial)], check=lambda icon: icon=="recovered",
                                                 fetch=lambda key,name: ("recovered",False))
            self.assertEqual(reg["42"]["source"], "warcraftdb-forever")
            self.assertEqual(payload["items"][0]["icon"], url("recovered"))
            self.assertEqual(report["verified"], 1)

    def test_override_preserves_base_and_applies_on_repeated_builds(self):
        reg = {"42":{"name":"Test","icon":"known","source":"original"}}
        record = {"name":"Test","expected":"known","icon":"better","source":"reviewed evidence","reason":"corrected"}
        for _ in range(2):
            payload, reg, report = self.run_build([self.item()], reg, {"42":record})
            self.assertEqual(reg["42"]["icon"], "known")
            self.assertEqual(payload["items"][0]["icon"], url("better"))
            self.assertTrue(report["items"][0]["override"])
        payload, _, _ = self.run_build([self.item()], reg)
        self.assertEqual(payload["items"][0]["icon"], url("known"))

    def test_override_fail_closed(self):
        reg = {"42":{"name":"Test","icon":"known","source":"original"}}
        record = {"name":"Test","expected":"known","icon":"better","source":"evidence","reason":"corrected"}
        for change in ({"expected":"stale"},{"name":"wrong"},{"icon":"https://evil.example/evil.jpg"},{"reason":""}):
            with self.assertRaises(ValueError):
                self.run_build([self.item()], reg, {"42":{**record, **change}})
        with self.assertRaises(ValueError):
            self.run_build([self.item(), self.item()], reg, {"42":record})
        with self.assertRaises(ValueError):
            self.run_build([self.item()], reg, {"42":record}, check=lambda _:None)

    def test_override_without_baseline_does_not_create_registry(self):
        record = {"name":"Test","expected":None,"icon":"better","source":"evidence","reason":"corrected"}
        _, reg, report = self.run_build([self.item()], {}, {"42":record})
        self.assertEqual(reg,{})
        self.assertEqual(report["items"][0]["icon"],"better")

    def test_override_propagates_only_to_exact_model_identity(self):
        entry = {"id":"42","name":"Test","icon":url("better")}
        target = {"itemId":"42","name":"Test","icon":"old","tooltip":{"itemId":42}}
        propagate_reviewed_icons({"one":target}, [entry])
        self.assertEqual(target["icon"], url("better"))
        self.assertEqual(target["fieldSources"]["icon"],"reviewed-icon-override")
        for bad in ({"itemId":"43","name":"Test"}, {"itemId":"42","name":"Other"}, {**target,"tooltip":{"itemId":43}}):
            with self.assertRaises(ValueError):
                propagate_reviewed_icons({"one":bad}, [entry])
        with self.assertRaises(ValueError):
            propagate_reviewed_icons({"one":target,"two":{"itemId":"43","name":"Test"}}, [entry])

    def test_strict_icon_paths(self):
        self.assertEqual(icon_name("https://wow.zamimg.com/images/wow/icons/large/INV_SWORD_01.jpg"),"inv_sword_01")
        for value in ("https://evil.example/inv_sword.jpg", "../x", "a"*129, "x?y"):
            self.assertEqual(icon_name(value),"")


if __name__ == "__main__":
    unittest.main()
