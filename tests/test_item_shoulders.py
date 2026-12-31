from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import importlib
import sys
import unittest
from unittest.mock import patch

class ShoulderTests(unittest.TestCase):
    def test_scoped_ids(self):
        with patch.dict(sys.modules, {"requests":object()}):
            choose=importlib.import_module("scripts.build_bis_item_metadata").scoped_shoulders
        kb=[{"id":18320}]
        raid={"id":280882}
        crafted={"id":273942}
        name="demonheart spaulders"
        self.assertEqual(choose(name,{"bisIds":{"","280882"}},kb,[crafted,raid]),([],[raid],[crafted]))
        self.assertEqual(choose(name,{"bisIds":{"280882"}},kb,[crafted]),([],[],[crafted]))
        self.assertEqual(choose("other",{},kb,[raid]),(kb,[raid],[]))
        with self.assertRaises(ValueError):
            choose(name,{"bisIds":{"280882","273942"}},kb,[raid])
        with self.assertRaises(ValueError):
            choose(name,{"bisIds":{"280882"}},kb,[raid,raid])
