import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

WORK = Path(__file__).resolve().parents[1]
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

import doda_evidence_instance_rules as evidence
import doda_headless as headless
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


class RoseVaseExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.src = self.root / "data_authoring/source"
        self.src.mkdir(parents=True)
        self.evidence_rows = [
            evidence_row("EVI_ROSE_NOTE", "true", "true"),
            evidence_row("EVI_PLAIN", "false", "true"),
        ]
        self.vase_rows = [vase_row("VASE_A", "true"), vase_row("VASE_B", "false")]
        self.rule_rows = [
            rule_row("EVI_ROSE_NOTE", "VASE_A", "true"),
            rule_row("EVI_ROSE_NOTE", "VASE_B", "false"),
        ]

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, columns, rows):
        with (self.src / name).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)

    def export(self):
        self.write(evidence.INSTANCES_FILE, evidence.COLUMNS, self.evidence_rows)
        self.write(rose_vase.VASE_TYPES_FILE, rose_vase.VASE_COLUMNS, self.vase_rows)
        self.write(rose_vase.RULES_FILE, rose_vase.RULE_COLUMNS, self.rule_rows)
        return rose_vase.export(self.root)

    def load(self, path):
        return json.loads(path.read_text(encoding="utf-8"))

    def test_export_content(self):
        result, path = self.export()
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(path, self.root / "generated/data/rose_vase_rules.json")
        payload = self.load(path)
        self.assertEqual(payload["schema"], "doda.rose_vase_rules")
        self.assertEqual(payload["contractVersion"], rose_vase.CONTRACT_VERSION)
        self.assertFalse(payload["runtimeImplemented"])
        self.assertEqual(
            [v["vaseTypeId"] for v in payload["vaseTypes"]], ["VASE_A", "VASE_B"]
        )
        self.assertEqual(
            payload["roseEvidence"],
            [{"evidenceInstanceId": "EVI_ROSE_NOTE", "active": True}],
        )
        self.assertEqual(len(payload["evidenceVaseRules"]), 2)
        self.assertEqual(
            payload["allowedVaseTypesByEvidence"], {"EVI_ROSE_NOTE": ["VASE_A"]}
        )
        self.assertFalse(payload["rules"]["sceneLinksImplemented"])
        self.assertEqual(sorted(payload["openItems"]), ["ROSE-01", "ROSE-02"])
        self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_invalid_source_writes_nothing(self):
        self.rule_rows.append(dict(self.rule_rows[0]))
        result, path = self.export()
        self.assertFalse(result.valid)
        self.assertIsNone(path)
        self.assertFalse((self.root / "generated/data/rose_vase_rules.json").exists())

    def test_empty_tables_export_empty_collections(self):
        self.evidence_rows, self.vase_rows, self.rule_rows = [], [], []
        result, path = self.export()
        self.assertTrue(result.valid, result.errors)
        payload = self.load(path)
        self.assertEqual(payload["vaseTypes"], [])
        self.assertEqual(payload["roseEvidence"], [])
        self.assertEqual(payload["evidenceVaseRules"], [])
        self.assertEqual(payload["allowedVaseTypesByEvidence"], {})

    def test_rose_without_rule_exports_empty_allowed_list_and_warns(self):
        self.rule_rows = []
        result, path = self.export()
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(
            self.load(path)["allowedVaseTypesByEvidence"], {"EVI_ROSE_NOTE": []}
        )
        self.assertTrue(any("no active allowed vase type" in w for w in result.warnings))

    def test_inactive_rose_is_listed_with_its_flag(self):
        self.evidence_rows = [evidence_row("EVI_ROSE_NOTE", "true", "false")]
        self.rule_rows = []
        result, path = self.export()
        payload = self.load(path)
        self.assertEqual(
            payload["roseEvidence"],
            [{"evidenceInstanceId": "EVI_ROSE_NOTE", "active": False}],
        )

    def test_cli_export(self):
        self.export()
        (self.root / "generated/data/rose_vase_rules.json").unlink()
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = rose_vase.main(["export", "--root", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("Exported:", buffer.getvalue())
        self.assertTrue((self.root / "generated/data/rose_vase_rules.json").exists())

    def test_cli_export_fails_on_invalid_source(self):
        self.rule_rows.append(dict(self.rule_rows[0]))
        self.export()
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = rose_vase.main(["export", "--root", str(self.root)])
        self.assertEqual(code, 1)
        self.assertIn("RESULT: FAIL", buffer.getvalue())


class RoseVaseWiringTests(unittest.TestCase):
    def test_rules_outputs_include_the_export(self):
        entry = ("doda_rose_vase_rules", "generated/data/rose_vase_rules.json", True)
        self.assertIn(entry, headless.RULES_OUTPUTS)

    def test_planned_outputs_include_the_export(self):
        paths = [item["path"] for item in headless.planned_outputs()]
        self.assertIn("generated/data/rose_vase_rules.json", paths)


if __name__ == "__main__":
    unittest.main()