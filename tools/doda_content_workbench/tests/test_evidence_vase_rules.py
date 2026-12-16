import csv
import tempfile
import unittest
from pathlib import Path
import doda_evidence_instance_rules as evidence
import doda_network_rules as net
import doda_rose_vase_rules as rose_vase


def evidence_row(iid, is_rose, active):
    return {
        "evidence_instance_id": iid, "display_name": iid,
        "evidence_resource_id": "EVIDENCE_PAPER", "base_value_min": "1",
        "base_value_max": "1", "description": "Test.", "sort_order": "10",
        "is_rose": is_rose, "active": active,
    }


def vase_row(vid, active):
    return {
        "vase_type_id": vid, "display_name": vid, "description": "Test.",
        "sort_order": "10", "active": active,
    }


def rule_row(eid, vid, active):
    return {
        "evidence_instance_id": eid, "vase_type_id": vid,
        "active": active, "notes": "",
    }


class EvidenceVaseRuleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.src = self.root / "data_authoring/source"
        self.src.mkdir(parents=True)
        self.evidence_rows = [evidence_row("EVI_ROSE_NOTE", "true", "true")]
        self.vase_rows = [vase_row("VASE_TABLE_TOP", "true")]
        self.rule_rows = [rule_row("EVI_ROSE_NOTE", "VASE_TABLE_TOP", "true")]
        self.rule_columns = rose_vase.RULE_COLUMNS
        self.write_rules = True

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, columns, rows):
        with (self.src / name).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)

    def validate(self):
        self.write(evidence.INSTANCES_FILE, evidence.COLUMNS, self.evidence_rows)
        self.write(rose_vase.VASE_TYPES_FILE, rose_vase.VASE_COLUMNS, self.vase_rows)
        if self.write_rules:
            self.write(rose_vase.RULES_FILE, self.rule_columns, self.rule_rows)
        result = net.Result()
        data = rose_vase.validate_rose_vase_rules(self.root, result)
        return result, data

    def coverage_warnings(self, result):
        return [w for w in result.warnings if "no active allowed vase type" in w]

    def test_valid_rule(self):
        result, data = self.validate()
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(self.coverage_warnings(result), [])
        self.assertEqual(data["rules"], [{
            "evidenceInstanceId": "EVI_ROSE_NOTE", "vaseTypeId": "VASE_TABLE_TOP",
            "active": True, "notes": "",
        }])

    def test_rose_without_rule_warns(self):
        self.rule_rows = []
        result, data = self.validate()
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(len(self.coverage_warnings(result)), 1)
        self.assertEqual(data["rules"], [])

    def test_missing_rules_file_is_skipped_and_warns(self):
        self.write_rules = False
        result, data = self.validate()
        self.assertTrue(result.valid, result.errors)
        self.assertTrue(any("not present" in w for w in result.warnings))
        self.assertEqual(len(self.coverage_warnings(result)), 1)

    def test_inactive_rose_is_not_warned(self):
        self.evidence_rows = [evidence_row("EVI_ROSE_NOTE", "true", "false")]
        self.rule_rows = []
        result, data = self.validate()
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(self.coverage_warnings(result), [])

    def test_non_rose_evidence_is_error(self):
        self.evidence_rows = [evidence_row("EVI_ROSE_NOTE", "false", "true")]
        self.assertFalse(self.validate()[0].valid)

    def test_unknown_evidence_is_error(self):
        self.rule_rows[0]["evidence_instance_id"] = "EVI_MISSING"
        self.assertFalse(self.validate()[0].valid)

    def test_unknown_vase_type_is_error(self):
        self.rule_rows[0]["vase_type_id"] = "VASE_MISSING"
        self.assertFalse(self.validate()[0].valid)

    def test_active_rule_with_inactive_vase_is_error(self):
        self.vase_rows = [vase_row("VASE_TABLE_TOP", "false")]
        self.assertFalse(self.validate()[0].valid)

    def test_inactive_rule_with_inactive_vase_is_allowed_but_not_covering(self):
        self.vase_rows = [vase_row("VASE_TABLE_TOP", "false")]
        self.rule_rows[0]["active"] = "false"
        result, data = self.validate()
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(len(self.coverage_warnings(result)), 1)

    def test_duplicate_pair_is_error(self):
        self.rule_rows.append(dict(self.rule_rows[0]))
        self.assertFalse(self.validate()[0].valid)

    def test_invalid_active_is_error(self):
        self.rule_rows[0]["active"] = "maybe"
        self.assertFalse(self.validate()[0].valid)

    def test_missing_header_column_is_error(self):
        self.rule_columns = rose_vase.RULE_COLUMNS[:-1]
        self.rule_rows = [{k: v for k, v in self.rule_rows[0].items() if k != "notes"}]
        self.assertFalse(self.validate()[0].valid)

    def test_two_vase_types_for_one_evidence(self):
        self.vase_rows.append(vase_row("VASE_SHELF", "true"))
        self.rule_rows.append(rule_row("EVI_ROSE_NOTE", "VASE_SHELF", "true"))
        result, data = self.validate()
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(
            [item["vaseTypeId"] for item in data["rules"]],
            ["VASE_SHELF", "VASE_TABLE_TOP"],
        )


if __name__ == "__main__":
    unittest.main()