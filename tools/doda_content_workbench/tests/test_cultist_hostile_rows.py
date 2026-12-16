import sys
import unittest
from pathlib import Path

WORK = Path(__file__).resolve().parents[1]
ROOT = WORK.parents[1]
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

import doda_hostile_rules as hr
import doda_network_rules as net
import doda_spell_rules as sp

EXPECTED = {("CULTIST_1", "a"), ("CULTIST_1", "b"), ("CULTIST_2", "a"), ("CULTIST_2", "b"),
            ("CULTIST_3", "a"), ("CULTIST_3", "b"), ("CULTIST_4", "a"), ("CULTIST_4", "b"),
            ("CULTIST_5", None), ("CULTIST_6", None), ("CULTIST_7", None)}


class CultistHostileRowTests(unittest.TestCase):
    def setUp(self):
        self.res = net.Result()
        data = hr.validate_hostiles(ROOT, self.res)
        self.rows = [h for h in data["hostiles"] if h["cultistClass"]]

    def test_catalog_validates(self):
        self.assertEqual(self.res.errors, [])

    def test_variant_list_matches_the_tier_pages(self):
        self.assertEqual(len(self.rows), 11)
        self.assertEqual({(h["cultistClass"], h["cultistVariant"]) for h in self.rows}, EXPECTED)

    def test_cultist_rows_are_separate_from_mission_tiers(self):
        self.assertTrue(all(h["tierId"] is None and not h["authoredOnly"] for h in self.rows))

    def test_tier_spells_have_hostile_rows(self):
        res = net.Result()
        spells = sp.validate_spells(ROOT, res)
        pairs = {(t["cultistClass"], t["cultistVariant"]) for t in spells["tierSpells"]}
        self.assertTrue(pairs <= {(h["cultistClass"], h["cultistVariant"]) for h in self.rows}, pairs)


if __name__ == "__main__":
    unittest.main()
