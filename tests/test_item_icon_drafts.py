import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_item_icons import resolve, FileIds
from prepare_icon_override import merge


class IconDraftTests(unittest.TestCase):
    def setUp(self):
        self.payload = {"items":[{"id":"42","name":"Fixture","icon":"old_icon"},
                                {"id":"43","name":"Other","icon":"other_icon"}]}
        self.registry = {"42":{"name":"Fixture","icon":"old_icon","source":"source"}}
        self.base = {"version":1,"items":{}}
        self.draft = {"version":1,"items":{"42":{"name":"Fixture","expected":"old_icon",
                     "icon":"new_icon","source":"evidence","reason":"reviewed"}}}
    def resolver(self, metadata, registry, candidate):
        return resolve(metadata, registry, candidate, check=lambda _:True,
                       fetch=lambda *_:self.fail("Unexpected lookup"))

    def test_merge_validates_and_preserves_every_input(self):
        base, draft, metadata, registry = map(copy.deepcopy, (self.base,self.draft,self.payload,self.registry))
        base["items"]["43"]={"name":"Other","expected":None,"icon":"new_other","source":"evidence","reason":"reviewed"}
        original=copy.deepcopy((base,draft,metadata,registry))
        candidate=merge(base,draft,metadata,registry,self.resolver)
        self.assertEqual(set(candidate["items"]),{"42","43"})
        self.assertEqual((base,draft,metadata,registry),original)
        with self.assertRaisesRegex(ValueError,"Existing override"):
            merge(candidate,draft,metadata,registry,self.resolver)

    def test_stale_baseline_and_ambiguous_names_rejected(self):
        for changed in ({"42":{"name":"Fixture","icon":"changed","source":"source"}}, {}):
            with self.assertRaisesRegex(ValueError,"baseline changed"):
                merge(self.base,self.draft,self.payload,changed,self.resolver)
        payload=copy.deepcopy(self.payload)
        payload["items"][1]["name"]=" fixture "
        with self.assertRaisesRegex(ValueError,"ambiguous normalized name"):
            merge(self.base,self.draft,payload,self.registry,self.resolver)

    def test_report_reviewability_and_candidate_trace(self):
        _,_,report=resolve(self.payload,self.registry,self.base,check=lambda _:True,
                           fetch=lambda *_:self.fail("Unexpected lookup"))
        self.assertTrue(report["items"][0]["reviewable"])
        _,_,report=resolve({"items":[{"id":"42","name":"Fixture","icon":""}]},{},self.base,
                           check=lambda _:False,fetch=lambda *_:("123456",False,"candidate"),
                           file_ids=FileIds({}, None, loader=lambda:{}))
        self.assertEqual(report["items"][0]["apiCandidate"],"123456")
        self.assertEqual(report["items"][0]["lookup"],"file-id-unavailable")
        self.assertTrue(report["items"][0]["reviewable"])
        _,_,report=resolve(self.payload,self.registry,self.draft,check=lambda _:True)
        self.assertFalse(report["items"][0]["reviewable"])

if __name__=="__main__":
    unittest.main()
