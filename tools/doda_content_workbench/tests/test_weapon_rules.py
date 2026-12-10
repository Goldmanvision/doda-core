import csv
import json
import shutil
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import doda_network_rules as net
import doda_weapon_rules as wpn


def _w(wid, wtype="PISTOL", ec="", tags="", order=10, active="false", fire_modes="", default="", burst="", carry="HOLSTERABLE"):
    return {"weapon_id": wid, "display_name": wid, "weapon_type": wtype, "carry_mode": carry, "engine_class": ec, "tags": tags,
            "fire_modes": fire_modes, "default_fire_mode": default, "burst_rounds": burst,
            "source_reference": "test", "description": "", "sort_order": str(order), "active": active}


class WeaponTests(unittest.TestCase):
    def setUp(self):
        self.roots = []

    def tearDown(self):
        for root in self.roots:
            shutil.rmtree(root, ignore_errors=True)

    def make_root(self, rows):
        root = Path(tempfile.gettempdir()) / f"doda_wpn_test_{uuid.uuid4().hex}"
        src = root / "data_authoring" / "source"
        src.mkdir(parents=True)
        with (src / wpn.WEAPONS_FILE).open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=wpn.WEAPON_COLUMNS, lineterminator="\r\n")
            w.writeheader()
            w.writerows(rows)
        self.roots.append(root)
        return root

    def run_rows(self, rows):
        res = net.Result()
        data = wpn.validate_weapons(self.make_root(rows), res)
        return res, data

    def has(self, res, text):
        return any(text in e for e in res.errors)

    def test_valid(self):
        res, data = self.run_rows([_w("A", tags="SUPPRESSED;X"), _w("B", "SMG", order=20)])
        self.assertEqual(res.errors, [])
        self.assertEqual(data["weapons"][0]["tags"], ["SUPPRESSED", "X"])

    def test_bad_type_and_duplicates(self):
        res, _ = self.run_rows([_w("A", "BOW")])
        self.assertTrue(self.has(res, "weapon_type must be one of"))
        res, _ = self.run_rows([_w("A"), _w("A")])
        self.assertTrue(self.has(res, "duplicate weapon_id"))

    def test_class_rules(self):
        res, _ = self.run_rows([_w("A", ec="Bad Name")])
        self.assertTrue(self.has(res, "engine_class must be a class name"))
        res, _ = self.run_rows([_w("A", ec="Gun"), _w("B", ec="gun")])
        self.assertTrue(self.has(res, "duplicate engine_class"))

    def test_tags(self):
        res, _ = self.run_rows([_w("A", tags="lower")])
        self.assertTrue(self.has(res, "tags must be uppercase"))
        res, _ = self.run_rows([_w("A", tags="X;X")])
        self.assertTrue(self.has(res, "tags has repeats"))

    def test_active_without_class_warns(self):
        res, _ = self.run_rows([_w("A", active="true")])
        self.assertEqual(res.errors, [])
        self.assertTrue(any("no engine_class yet" in x for x in res.warnings))

    def test_fire_modes_valid(self):
        res, data = self.run_rows([_w("A", "SMG", fire_modes="SEMI;BURST;AUTO", default="SEMI", burst="3"), _w("B", order=20)])
        self.assertEqual(res.errors, [])
        first, second = data["weapons"]
        self.assertEqual(first["fireModes"], ["SEMI", "BURST", "AUTO"])
        self.assertEqual(first["defaultFireMode"], "SEMI")
        self.assertEqual(first["burstRounds"], 3)
        self.assertEqual(second["fireModes"], [])
        self.assertIsNone(second["defaultFireMode"])
        self.assertIsNone(second["burstRounds"])

    def test_default_fire_mode_is_first_listed_when_blank(self):
        res, data = self.run_rows([_w("A", fire_modes="AUTO;SEMI")])
        self.assertEqual(res.errors, [])
        self.assertEqual(data["weapons"][0]["defaultFireMode"], "AUTO")

    def test_fire_mode_errors(self):
        res, _ = self.run_rows([_w("A", fire_modes="SEMI;LASER")])
        self.assertTrue(self.has(res, "fire_modes must be from"))
        res, _ = self.run_rows([_w("A", fire_modes="SEMI;SEMI")])
        self.assertTrue(self.has(res, "fire_modes has repeats"))
        res, _ = self.run_rows([_w("A", default="SEMI")])
        self.assertTrue(self.has(res, "default_fire_mode requires fire_modes"))
        res, _ = self.run_rows([_w("A", fire_modes="SEMI", default="AUTO")])
        self.assertTrue(self.has(res, "is not listed in fire_modes"))

    def test_burst_rounds_rules(self):
        res, _ = self.run_rows([_w("A", fire_modes="SEMI;BURST")])
        self.assertTrue(self.has(res, "burst_rounds is required when BURST is listed"))
        res, _ = self.run_rows([_w("A", fire_modes="SEMI", burst="3")])
        self.assertTrue(self.has(res, "burst_rounds requires BURST"))
        res, _ = self.run_rows([_w("A", fire_modes="BURST", burst="0")])
        self.assertTrue(self.has(res, "positive whole number"))
        res, _ = self.run_rows([_w("A", fire_modes="BURST", burst="x")])
        self.assertTrue(self.has(res, "must be an integer"))

    def test_carry_mode_rules(self):
        res, _ = self.run_rows([_w("A", carry="")])
        self.assertTrue(self.has(res, "carry_mode must be one of"))
        res, _ = self.run_rows([_w("A", carry="BACKPACK")])
        self.assertTrue(self.has(res, "carry_mode must be one of"))

    def test_held_only_melee_weapon(self):
        res, data = self.run_rows([_w("A", "MELEE", carry="HELD_ONLY")])
        self.assertEqual(res.errors, [])
        self.assertEqual(data["weapons"][0]["weaponType"], "MELEE")
        self.assertEqual(data["weapons"][0]["carryMode"], "HELD_ONLY")
        self.assertIn("GDD-749", wpn.RULES["heldOnlyMeaning"])
    def test_export_not_runtime(self):
        res, out = wpn.export(self.make_root([_w("A")]))
        self.assertTrue(res.valid, res.errors)
        self.assertFalse(json.loads(out.read_text(encoding="utf-8"))["runtimeImplemented"])

    def test_shipped_data(self):
        res = net.Result()
        wpn.validate_weapons(net.find_project_root(Path(__file__).resolve().parent), res)
        self.assertEqual(res.errors, [])


if __name__ == "__main__":
    unittest.main()