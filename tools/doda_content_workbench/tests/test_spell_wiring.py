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
import doda_spell_rules as sp


class SpellWiringTests(unittest.TestCase):
    def _rows(self, table):
        spec = reg.TABLE_METADATA[table]
        return spec, editor.read_rows(ROOT / "data_authoring" / "source" / spec.filename, spec)

    def test_registry_is_consistent(self):
        self.assertEqual(reg.check_registry(), [])

    def test_pages_and_columns(self):
        ids = {p.page_id for p in reg.PAGES}
        self.assertTrue({"spells", "tier_spells"} <= ids)
        self.assertEqual(reg.TABLE_METADATA["spells"].columns, sp.SPELL_COLUMNS)
        self.assertEqual(reg.TABLE_METADATA["tier_spells"].columns, sp.TIER_SPELL_COLUMNS)
        self.assertEqual(reg.TABLE_METADATA["tier_spells"].key_columns, ("tier_spell_id",))

    def test_editor_validation_accepts_real_rows(self):
        for table in ("spells", "tier_spells"):
            spec, rows = self._rows(table)
            self.assertGreater(len(rows), 0)
            res = editor.validate_candidate(ROOT, table, rows)
            self.assertEqual(res.errors, [], table)

    def test_editor_validation_blocks_unknown_values(self):
        spec, rows = self._rows("spells")
        rows[0] = dict(rows[0], delivery="WARP")
        res = editor.validate_candidate(ROOT, "spells", rows)
        self.assertTrue(any("unknown delivery" in e for e in res.errors), res.errors)

    def test_headless_wiring(self):
        self.assertIn(("doda_spell_rules", "generated/data/spell_catalog.json", True), headless.RULES_OUTPUTS)


if __name__ == "__main__":
    unittest.main()
