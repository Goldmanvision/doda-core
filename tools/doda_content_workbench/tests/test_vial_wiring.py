import sys
import unittest
from pathlib import Path

WORK = Path(__file__).resolve().parents[1]
ROOT = WORK.parents[1]
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

import doda_headless as headless
import doda_network_editor as editor
import doda_page_registry as reg
import doda_vial_rules as vr


class VialWiringTests(unittest.TestCase):
    def _rows(self, table):
        spec = reg.TABLE_METADATA[table]
        return spec, editor.read_rows(ROOT / "data_authoring" / "source" / spec.filename, spec)

    def test_registry_is_consistent(self):
        self.assertEqual(reg.check_registry(), [])

    def test_pages_and_columns(self):
        ids = {p.page_id for p in reg.PAGES}
        self.assertTrue({"vial_roles", "alchemy_vials"} <= ids)
        self.assertEqual(reg.TABLE_METADATA["vial_roles"].columns, vr.VIAL_ROLE_COLUMNS)
        self.assertEqual(reg.TABLE_METADATA["alchemy_vials"].columns, vr.ALCHEMY_VIAL_COLUMNS)
        self.assertEqual(reg.TABLE_METADATA["alchemy_vials"].key_columns, ("alchemy_vial_id",))

    def test_editor_validation_accepts_real_rows(self):
        for table in ("vial_roles", "alchemy_vials"):
            spec, rows = self._rows(table)
            self.assertGreater(len(rows), 0)
            res = editor.validate_candidate(ROOT, table, rows)
            self.assertEqual(res.errors, [], table)

    def test_editor_validation_blocks_unknown_color(self):
        spec, rows = self._rows("vial_roles")
        rows[0] = dict(rows[0], color="ORANGE")
        res = editor.validate_candidate(ROOT, "vial_roles", rows)
        self.assertTrue(any("unknown color" in e for e in res.errors), res.errors)

    def test_headless_wiring(self):
        self.assertIn(("doda_vial_rules", "generated/data/vial_catalog.json", True), headless.RULES_OUTPUTS)


if __name__ == "__main__":
    unittest.main()
