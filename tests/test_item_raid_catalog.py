import unittest
from scripts.raid_catalog import catalog, prepare


class RaidCatalogTest(unittest.TestCase):
    def item(self, n, zone, kind="drop"):
        return dict(name="Test", itemId=str(n), tooltip=dict(itemId=n, sources=[dict(kind=kind, zone=zone)]))

    def setUp(self):
        self.items = [self.item(1, "The Barrow Deeps"), self.item(2, "Hyjal Summit"),
                      self.item(3, "Onyxia's Lair (raid)"), self.item(4, "Hyjal Summit", "quest")]
        self.initial = catalog(self.items)

    def test_exact(self):
        self.assertEqual(self.initial["zones"]["hyjal-summit"], [2])
        self.assertEqual(prepare(self.initial, self.initial), "")

    def test_reject(self):
        with self.assertRaises(ValueError):
            prepare(self.initial, catalog(self.items[:-1]))
        with self.assertRaises(ValueError):
            catalog(self.items + self.items)

    def test_guard(self):
        new = catalog(self.items + [self.item(5, "Barrow Deeps")])
        patch = prepare(self.initial, new)
        self.assertIn("stale catalog", patch)
        self.assertIn("'barrow-deeps',unnest(array[5])", patch)
        self.assertNotIn("delete ", patch.lower())
        self.initial["all"][0] = "1);invalid"
        with self.assertRaises(ValueError):
            prepare(self.initial, new)
