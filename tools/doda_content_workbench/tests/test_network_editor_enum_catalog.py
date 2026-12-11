import csv
from pathlib import Path
import sys
import unittest

WORK = Path(__file__).resolve().parents[1]
ROOT = WORK.parents[1]
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

import doda_hostile_rules as hostile_rules
import doda_network_editor as editor


def _rows_with_draft(**values):
    path = ROOT / "data_authoring" / "source" / hostile_rules.HOSTILES_FILE
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = [dict(row) for row in csv.DictReader(handle)]
    draft = dict(rows[0])
    draft.update(hostile_id="TEST_CULTIST_DRAFT", display_name="Test Cultist Draft",
                 engine_class="", active="false", sort_order="990",
                 cultist_class="", cultist_variant="")
    draft.update(values)
    return rows + [draft]


class NetworkEditorEnumCatalogTests(unittest.TestCase):
    def test_valid_cultist_class_passes_in_candidate_validation(self):
        result = editor.validate_candidate(
            ROOT, "hostiles", _rows_with_draft(cultist_class="CULTIST_3", cultist_variant="z"))
        self.assertTrue(result.valid, result.errors)
        self.assertFalse(any("not checked" in w for w in result.warnings), result.warnings)

    def test_unknown_cultist_class_is_rejected_in_candidate_validation(self):
        result = editor.validate_candidate(
            ROOT, "hostiles", _rows_with_draft(cultist_class="CULTIST_99"))
        self.assertFalse(result.valid)
        self.assertTrue(any("unknown cultist_class" in e for e in result.errors), result.errors)

    def test_variant_without_class_is_rejected(self):
        result = editor.validate_candidate(
            ROOT, "hostiles", _rows_with_draft(cultist_variant="a"))
        self.assertFalse(result.valid)
        self.assertTrue(any("requires a cultist_class" in e for e in result.errors), result.errors)


if __name__ == "__main__":
    unittest.main()