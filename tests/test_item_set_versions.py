import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
with patch.dict(sys.modules, {"requests": object()}):
    builder = importlib.import_module("scripts.build_bis_item_metadata")
from scripts.build_data_model import class_variant


class SetTests(unittest.TestCase):
    def setUp(self):
        self.old = {"id": 10, "item_set": "Darkmantle Armor", "slot": "Wrist"}
        self.new = {"id": 20, "setName": "Darkmantle Armor", "type": 6}
        self.record = {"presetIds": {"20"}}

    def choose(self, sources=None):
        return builder.set_variant(self.record, [self.old], [self.new], sources or {}, {1:"Ironforge"}, {})

    def test_require_exact_set_slot_and_one_numeric_target(self):
        self.assertEqual(self.choose(), "sim")
        self.record = {"bisIds": {"20", ""}}
        self.assertEqual(self.choose(), "sim")
        self.record["bisIds"].add("10")
        self.assertIsNone(self.choose())
        self.record = {"presetIds": {"20", "30"}}
        self.assertIsNone(self.choose())
        self.record = {"presetIds": {"20"}}
        self.new["type"] = 7
        self.assertIsNone(self.choose())
        self.new.update(type=6, setName="Unknown")
        self.assertIsNone(self.choose())

    def test_quest_and_vendor_require_source_evidence(self):
        self.record.update(bisIds={""}, bisDrops={"Vendor: Deliana (Ironforge)"})
        self.assertIsNone(self.choose())
        self.new["sources"] = [{"soldBy": {"npcName":"Deliana","zoneId":1,"npcId":5}}]
        self.assertEqual(self.choose(), "sim")
        self.record["bisDrops"] = {"Quest: Example (Ironforge / Orgrimmar)"}
        quests = [{"kind":"quest","name":"Example","zone":z,"source_id":k}
                  for k,z in enumerate(["Ironforge","Orgrimmar"],1)]
        self.assertIsNone(self.choose({"10":quests[:1]}))
        self.assertEqual(self.choose({"10":quests}), "kb")

    def test_class_selection_checks_explicit_id(self):
        row = {"id": 1, "classes":["Warlock"], "alternateItems":{"2":{"id":2,"classes":["Mage"]}}}
        self.assertEqual(class_variant(row,"mage","2")["id"], 2)
        self.assertEqual(class_variant(row,"mage","")["id"], 2)
        for cls, key in [("mage","1"), ("rogue","")]:
            with self.assertRaises(ValueError):
                class_variant(row,cls,key)
        row["classes"] = ["Mage"]
        with self.assertRaises(ValueError):
            class_variant(row,"mage","")
