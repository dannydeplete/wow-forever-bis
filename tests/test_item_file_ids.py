import hashlib
import unittest
from scripts.icon_file_ids import FileIds, parse, verified_chunks
from scripts.build_item_icons import resolve


class FileIdTests(unittest.TestCase):
    def test_exact_paths_and_duplicates(self):
        rows = [b"123;Interface/ICONS/INV_Belt_01.blp", b"2;other/icon.blp",
                b"3;interface/icons/../bad.blp", b"4;interface/icons/temp.blp",
                b"5;interface/icons/a.blp", b"5;interface/icons/b.blp", b"5;interface/icons/a.blp"]
        self.assertEqual(parse(rows), {"123":"inv_belt_01"})

    def test_rejects_modified_download(self):
        raw = b"1;interface/icons/a.blp"
        digest = hashlib.sha256(raw).hexdigest()
        self.assertEqual(verified_chunks([raw],len(raw),digest),{"1":"a"})
        for value in (raw[:-1], raw+b"x", raw.upper()):
            with self.assertRaises(ValueError):
                verified_chunks([value],len(raw),digest)

    def test_controlled_recovery_and_fallbacks(self):
        reg = {k:dict(name=k,source="wowsims",icon="icon_"+k) for k in ("647","812","871")}
        ids = {k:"icon_"+k for k in reg}
        for mapping,check,status in [({}, True, "file-id-unavailable"), ({"100":"new"},True,"file-id-unconfirmed"),
                (ids,True,"file-id-unknown"), ({**ids,"100":"new"},False,"candidate-broken"),
                ({**ids,"100":"new"},True,"file-id-recovered")]:
            def fetch(key,name):
                return ("100" if key=="42" else key,False,"candidate")
            resolver = FileIds(reg,fetch,lambda:mapping)
            _,updated,report = resolve({"items":[{"id":"42","name":"Fixture"}]},reg,
                {"version":1,"items":{}},check=lambda name:check,fetch=fetch,file_ids=resolver)
            self.assertEqual(report["items"][0]["lookup"],status)
            if status=="file-id-recovered":
                self.assertEqual(updated["42"]["fileDataId"],"100")
                self.assertEqual(updated["42"]["icon"],"new")
            else:
                self.assertEqual(updated,reg)
