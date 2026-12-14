import inspect
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

WORK = Path(__file__).resolve().parents[1]
ROOT = WORK.parents[1]
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

import doda_network_editor as editor
import doda_page_registry as registry
import doda_rose_vase_rules as rose_vase


class RoseVaseRegistryTests(unittest.TestCase):
    def test_columns(self):
        self.assertEqual(
            registry.TABLE_METADATA["vase_types"].columns, rose_vase.VASE_COLUMNS
        )
        self.assertEqual(
            registry.TABLE_METADATA["evidence_vase_rules"].columns, rose_vase.RULE_COLUMNS
        )

    def test_filenames_and_keys(self):
        vase = registry.TABLE_METADATA["vase_types"]
        rules = registry.TABLE_METADATA["evidence_vase_rules"]
        self.assertEqual(vase.filename, rose_vase.VASE_TYPES_FILE)
        self.assertEqual(rules.filename, rose_vase.RULES_FILE)
        self.assertEqual(vase.key_columns, ("vase_type_id",))
        self.assertEqual(rules.key_columns, ("evidence_instance_id", "vase_type_id"))

    def test_pages_and_registry(self):
        for tab, table in (
            ("Vase Types \u2014 Editor", "vase_types"),
            ("Evidence Vase Rules \u2014 Editor", "evidence_vase_rules"),
        ):
            page = registry.page_for_tab_text(tab)
            self.assertEqual(page.group, "Content")
            self.assertEqual(page.tables, (table,))
        self.assertEqual(registry.check_registry(), [])

    def test_field_metadata(self):
        vase = {f.name: f for f in registry.TABLE_METADATA["vase_types"].fields}
        self.assertEqual(vase["sort_order"].kind, "int")
        self.assertEqual(vase["active"].kind, "bool")
        self.assertTrue(vase["description"].multiline)
        self.assertTrue(all(f.required for f in vase.values()))
        rules = {f.name: f for f in registry.TABLE_METADATA["evidence_vase_rules"].fields}
        self.assertEqual(rules["active"].kind, "bool")
        self.assertTrue(rules["notes"].multiline)
        self.assertFalse(rules["notes"].required)
        self.assertTrue(rules["evidence_instance_id"].required)
        self.assertTrue(rules["vase_type_id"].required)


class RoseVaseEditorValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.src = cls.root / "data_authoring" / "source"
        shutil.copytree(ROOT / "data_authoring" / "source", cls.src)
        spec = registry.TABLE_METADATA["evidence_type_instances"]
        cls.evidence_rows = editor.read_rows(cls.src / spec.filename, spec)
        for row in cls.evidence_rows:
            row["is_rose"] = "false"
        assert len(cls.evidence_rows) >= 2

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.rose_id = self.evidence_rows[0]["evidence_instance_id"]
        self.plain_id = self.evidence_rows[1]["evidence_instance_id"]
        rows = [dict(row) for row in self.evidence_rows]
        rows[0]["is_rose"] = "true"
        self.write("evidence_type_instances", rows)
        self.write("vase_types", [self.vase("VASE_A", "true"), self.vase("VASE_B", "false")])
        self.write("evidence_vase_rules", [])

    def write(self, table, rows):
        spec = registry.TABLE_METADATA[table]
        editor.write_rows(self.src / spec.filename, spec, rows)

    @staticmethod
    def vase(vid, active):
        return {
            "vase_type_id": vid, "display_name": vid, "description": "Test.",
            "sort_order": "10", "active": active,
        }

    @staticmethod
    def rule(eid, vid, active):
        return {
            "evidence_instance_id": eid, "vase_type_id": vid,
            "active": active, "notes": "",
        }

    def check(self, table, rows):
        return editor.validate_candidate(self.root, table, rows)

    def has_error(self, result, text):
        return any(text in error for error in result.errors)

    def test_valid_rule_passes(self):
        result = self.check("evidence_vase_rules", [self.rule(self.rose_id, "VASE_A", "true")])
        self.assertEqual(result.errors, [])

    def test_empty_rules_pass(self):
        self.assertEqual(self.check("evidence_vase_rules", []).errors, [])

    def test_unknown_vase_type_blocks(self):
        result = self.check("evidence_vase_rules", [self.rule(self.rose_id, "VASE_NONE", "true")])
        self.assertTrue(self.has_error(result, "unknown vase_type_id"), result.errors)

    def test_non_rose_evidence_blocks(self):
        result = self.check("evidence_vase_rules", [self.rule(self.plain_id, "VASE_A", "true")])
        self.assertTrue(self.has_error(result, "is not a ROSE"), result.errors)

    def test_unknown_evidence_blocks(self):
        result = self.check("evidence_vase_rules", [self.rule("EVI_NONE", "VASE_A", "true")])
        self.assertTrue(self.has_error(result, "unknown evidence_instance_id"), result.errors)

    def test_duplicate_rule_blocks(self):
        row = self.rule(self.rose_id, "VASE_A", "true")
        result = self.check("evidence_vase_rules", [row, dict(row)])
        self.assertTrue(self.has_error(result, "duplicate rule"), result.errors)

    def test_active_rule_with_inactive_vase_blocks(self):
        result = self.check("evidence_vase_rules", [self.rule(self.rose_id, "VASE_B", "true")])
        self.assertTrue(self.has_error(result, "inactive vase type"), result.errors)

    def test_inactive_rule_with_inactive_vase_passes(self):
        result = self.check("evidence_vase_rules", [self.rule(self.rose_id, "VASE_B", "false")])
        self.assertEqual(result.errors, [])

    def test_duplicate_vase_type_blocks(self):
        result = self.check("vase_types", [self.vase("VASE_A", "true"), self.vase("VASE_A", "true")])
        self.assertTrue(self.has_error(result, "duplicate"), result.errors)

    def test_bad_vase_active_blocks(self):
        result = self.check("vase_types", [self.vase("VASE_A", "maybe")])
        self.assertTrue(result.errors)

    def test_empty_vase_types_pass(self):
        self.assertEqual(self.check("vase_types", []).errors, [])

    def test_deactivating_a_used_vase_type_blocks(self):
        self.write("evidence_vase_rules", [self.rule(self.rose_id, "VASE_A", "true")])
        result = self.check("vase_types", [self.vase("VASE_A", "false"), self.vase("VASE_B", "false")])
        self.assertTrue(self.has_error(result, "inactive vase type"), result.errors)

    def test_removing_the_rose_flag_of_a_used_instance_blocks(self):
        self.write("evidence_vase_rules", [self.rule(self.rose_id, "VASE_A", "true")])
        rows = [dict(row) for row in self.evidence_rows]
        result = self.check("evidence_type_instances", rows)
        self.assertTrue(self.has_error(result, "is not a ROSE"), result.errors)

    def test_deleting_a_used_instance_blocks(self):
        self.write("evidence_vase_rules", [self.rule(self.rose_id, "VASE_A", "true")])
        rows = [dict(row) for row in self.evidence_rows[1:]]
        result = self.check("evidence_type_instances", rows)
        self.assertTrue(self.has_error(result, "unknown evidence_instance_id"), result.errors)


class RoseVaseEditorTabTests(unittest.TestCase):
    def test_tabs_are_installed(self):
        source = inspect.getsource(editor.install_network_editor)
        self.assertIn('"vase_types", "Vase Types"', source)
        self.assertIn('"evidence_vase_rules", "Evidence Vase Rules"', source)
        self.assertIn("Vase Types \u2014 Editor", source)
        self.assertIn("Evidence Vase Rules \u2014 Editor", source)


if __name__ == "__main__":
    unittest.main()