import unittest
from scripts.build_item_icons import resolve
from scripts.icon_file_ids import parse


class VariantTests(unittest.TestCase):
    def run_case(self, icons, key="", registry=None, check=True, api="inv_plate"):
        evidence = {"conflict":bool(key), "variants":[{"id":str(i+1),"icon":icon}
                                                     for i, icon in enumerate(icons)]}
        payload = {"items":[{"name":"Fixture","id":key,"iconEvidence":evidence}]}
        return resolve(payload,registry or {},{"version":1,"items":{}},check=lambda _:check,
                       fetch=lambda *_:(api,False,"candidate" if api else "not-found"))

    def test_artwork_only_no_id_or_registry_write(self):
        for key in ("","1"):
            payload, registry, report = self.run_case(["inv_plate","INV_PLATE"],key)
            self.assertEqual(payload["items"][0]["id"],key)
            self.assertTrue(payload["items"][0]["icon"].endswith("/inv_plate.jpg"))
            self.assertEqual(registry,{})
            self.assertEqual((report["shared"],report["verified"]),(1,0))
            self.assertFalse(report["items"][0]["reviewable"])

    def test_missing_evidence_and_disagreement(self):
        for values in (["inv_plate"], ["inv_plate","inv_other"], ["inv_plate",""], ["temp","temp"]):
            self.assertEqual(self.run_case(values,api="")[2]["shared"],0)
        self.assertEqual(self.run_case(["inv_plate","inv_plate"],check=False)[2]["shared"],0)
        self.assertEqual(self.run_case(["inv_plate",""])[2]["shared"],1)

    def test_registry_disagreement_blocks(self):
        reg={"1":{"icon":"old","name":"Fixture","source":"wowsims"}}
        payload, after, report=self.run_case(["inv_plate","inv_plate"],"1",reg)
        self.assertEqual(after,reg)
        self.assertEqual(report["shared"],0)
        self.assertTrue(payload["items"][0]["icon"].endswith("/old.jpg"))

    def test_safe_hyphenated_filename(self):
        self.assertEqual(parse([b"123;interface/icons/inv_item-01.blp",b"12;interface/icons/../bad.blp"]),{"123":"inv_item-01"})

    def test_conflicting_tooltip_requires_both_variants(self):
        item={"id":"1","name":"Fixture","tooltip":{"itemId":2},"iconEvidence":{"conflict":True,
              "variants":[{"id":"1","icon":"inv_plate"},{"id":"2","icon":"inv_plate"}]}}
        for tip, expected in [(2,1),(3,0)]:
            item["tooltip"]["itemId"]=tip
            payload, registry, report=resolve({"items":[item]}, {}, {"version":1,"items":{}},check=lambda _:True)
            self.assertEqual(report["shared"],expected)
            self.assertEqual(payload["items"][0]["tooltip"]["itemId"],tip)
            self.assertEqual(registry,{})
