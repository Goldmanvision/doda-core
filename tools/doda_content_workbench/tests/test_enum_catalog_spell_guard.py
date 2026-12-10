import csv
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest

WORK = Path(__file__).resolve().parents[1]
ROOT = WORK.parents[1]
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

import doda_enum_catalog_editor as module

SOURCE = ROOT / "data_authoring" / "source"


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames), [dict(row) for row in reader]


def _write(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class EnumCatalogSpellGuardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="enum-spell-guard-")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.source = self.work / "source"
        self.source.mkdir()
        for path in SOURCE.glob("*.csv"):
            shutil.copy2(path, self.source / path.name)
        for name in ("vial_roles.csv", "alchemy_vials.csv"):
            (self.source / name).unlink(missing_ok=True)
        hostile_fields, hostile_rows = _read(self.source / "hostiles.csv")
        for row in hostile_rows:
            row.update(cultist_class="", cultist_variant="")
        _write(self.source / "hostiles.csv", hostile_fields, hostile_rows)
        self.editor = SimpleNamespace(
            app=SimpleNamespace(source_directory=self.source, validator_path=WORK / "doda_content_workbench.py"),
            digest=module.EnumCatalogEditor.digest,
        )

    def _run(self, drop=None):
        fields, rows = _read(self.source / "enum_catalog.csv")
        rows = [r for r in rows if not (drop and (r["enum_group"], r["enum_value"]) == drop)]
        path = self.work / "candidate.csv"
        _write(path, fields, rows)
        return module.EnumCatalogEditor.candidate_valid(self.editor, path)

    def test_unchanged_enum_catalog_passes(self):
        valid, output = self._run()
        self.assertTrue(valid, output)

    def test_deleting_a_class_used_by_tier_spells_is_blocked(self):
        valid, output = self._run(("CULTIST_CLASS", "CULTIST_3"))
        self.assertFalse(valid)
        self.assertIn("SPELL ERROR", output)
        self.assertIn("unknown cultist_class", output)

    def test_deleting_a_delivery_used_by_a_spell_is_blocked(self):
        valid, output = self._run(("SPELL_DELIVERY", "PROJECTILE"))
        self.assertFalse(valid)
        self.assertIn("unknown delivery", output)

    def test_deleting_an_unused_class_is_allowed(self):
        valid, output = self._run(("CULTIST_CLASS", "CULTIST_5"))
        self.assertTrue(valid, output)


if __name__ == "__main__":
    unittest.main()
