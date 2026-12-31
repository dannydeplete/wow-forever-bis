import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
with patch.dict(sys.modules, {"requests": object()}):
    builder = importlib.import_module("scripts.build_bis_item_metadata")


class RaidPairTests(unittest.TestCase):
    def setUp(self):
        self.policy = {"version": 1, "raidZones": ["Hyjal Summit"], "enableRaidDropMatch": True}
        self.record = {"bisDrops": {"Drop: Kathris the Haunted (Hyjal Summit)"}, "bisIds": {""}}
        self.raid = {"id": 42, "sources": [{"drop": {"zoneId": 1, "npcId": 23}}]}
        self.craft = {"id": 41, "sources": [{"crafted": {"spellId": 12}}]}

    def choose(self, sims=None, kb=None):
        return builder.raid_pair(self.policy, self.record, kb or [], sims or [self.craft, self.raid],
                                 {1: "Hyjal Summit"}, {23: "Kathris"})

    def test_scoped_pair(self):
        self.assertEqual(self.choose(), (self.raid, self.craft))
        self.record.update(bisIds={"42", ""}, presetIds={"41"})
        self.assertEqual(self.choose([self.raid, self.craft]), (self.raid, self.craft))
        self.assertIsNone(self.choose(kb=[{"id": 43}]))
        self.policy["enableRaidDropMatch"] = False
        self.assertIsNone(self.choose())

    def test_conflicting_evidence(self):
        for bis, presets in [({"41"}, set()), ({"42","43"}, set()), ({""},{"41"}), ({"42"},{"43"})]:
            self.record.update(bisIds=bis, presetIds=presets)
            self.assertIsNone(self.choose())
        self.record.update(bisIds={""}, presetIds=set())
        self.record["bisDrops"].add("")
        self.assertIsNone(self.choose())
        self.record["bisDrops"] = {"Drop: Other (Barrow Deeps)"}
        self.assertIsNone(self.choose())

    def test_unproven_pair(self):
        for other in [self.raid, dict(self.raid,id=43), dict(self.craft,sources=[]),
                      dict(self.craft,id=42), dict(self.craft,sources=self.craft["sources"]*2)]:
            self.assertIsNone(self.choose([self.raid, other]))
        self.assertIsNone(self.choose([self.raid, self.craft, self.craft]))

    def test_exact_encounter_and_named_chest(self):
        self.assertIsNone(self.choose([dict(self.raid, sources=[{"drop": {
            "zoneId": 1, "npcId": 99, "npcName": "Other"}}]), self.craft]))
        self.policy["raidZones"] = ["Barrow Deeps"]
        self.record["bisDrops"] = {"Drop: Sonya Darkhallow (Barrow Deeps)"}
        chest = {"id": 42, "sources": [{"drop": {"zoneId": 2, "otherName": "Cache of the Warden"}}]}
        def choose():
            return builder.raid_pair(self.policy, self.record, [], [self.craft, chest],
                                     {2: "The Barrow Deeps"}, {})
        self.assertEqual(choose(), (chest, self.craft))
        self.record["bisDrops"] = {"Drop: Ravus and Darlissa (Barrow Deeps)"}
        self.assertIsNone(choose())
        chest["sources"] = [{"drop": {"zoneId": 2, "npcName": "Ravus", "npcId": 259905}}]
        self.assertEqual(choose(), (chest, self.craft))

    def test_policy_schema(self):
        self.assertEqual(builder.source_policy(self.policy), self.policy)
        for changes in ({"version": True}, {"enableRaidDropMatch": 1}, {"url": "https://invalid"},
                        {"raidZones": []}, {"raidZones": ["Raid", "raid"]}, {"raidZones": ["https://invalid"]}):
            with self.assertRaises(ValueError):
                builder.source_policy(dict(self.policy, **changes))
