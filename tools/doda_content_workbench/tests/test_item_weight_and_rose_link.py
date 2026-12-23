import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import doda_item_rules as rules  # noqa: E402
import doda_network_rules as net  # noqa: E402

ROOT = TOOLS.parents[1]


def copy_root(tmp):
    target = Path(tmp)
    shutil.copytree(ROOT / "data_authoring" / "source", target / "data_authoring" / "source")
    return target


def rewrite(root, mutate):
    path = root / "data_authoring" / "source" / "items.csv"
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        rows = list(reader)
    mutate(rows)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, quoting=csv.QUOTE_ALL, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def set_field(item_id, field, value):
    def mutate(rows):
        for row in rows:
            if row["item_id"] == item_id:
                row[field] = value
    return mutate


def validate(root):
    result = net.Result()
    data = rules.validate_items(root, result)
    return result, data


class ItemWeightAndRoseLinkTests(unittest.TestCase):
    def test_current_data_is_valid_with_weights_and_rose_links(self):
        result, data = validate(ROOT)
        self.assertEqual(result.errors, [])
        items = {i["itemId"]: i for i in data["items"]}
        for item in items.values():
            self.assertIsInstance(item["weightKg"], float)
            self.assertGreaterEqual(item["weightKg"], 0.0)
        drive = items["ITEM_ROSE_HARD_DRIVE"]
        self.assertEqual((drive["footprintWidth"], drive["footprintHeight"]), (2, 3))
        self.assertAlmostEqual(drive["weightKg"], 0.7)
        self.assertEqual(drive["roseEvidenceId"], "EVI_HARD_DRIVE_CONTRABAND")
        binder = items["ITEM_ROSE_SIGNED_DOCUMENT_BINDER"]
        self.assertEqual((binder["footprintWidth"], binder["footprintHeight"]), (3, 4))
        self.assertAlmostEqual(binder["weightKg"], 1.5)
        self.assertEqual(binder["roseEvidenceId"], "EVI_SIGNED_TYPED_DOCUMENT")
        self.assertIsNone(items["ITEM_TEST_JACKET"]["roseEvidenceId"])

    def test_rose_without_item_is_a_warning_not_an_error(self):
        result, _ = validate(ROOT)
        self.assertTrue(any("EVI_HANDWRITTEN_NOTE" in w for w in result.warnings))
        self.assertFalse(any("EVI_HARD_DRIVE_CONTRABAND" in w for w in result.warnings))
        self.assertEqual(result.errors, [])

    def check_error(self, mutate, expected):
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_root(tmp)
            rewrite(root, mutate)
            result, _ = validate(root)
            self.assertTrue(any(expected in e for e in result.errors), result.errors)

    def test_blank_weight_is_an_error(self):
        self.check_error(set_field("ITEM_TEST_BELT", "weight_kg", ""), "weight_kg")

    def test_negative_weight_is_an_error(self):
        self.check_error(set_field("ITEM_TEST_BELT", "weight_kg", "-1"), "weight_kg")

    def test_text_weight_is_an_error(self):
        self.check_error(set_field("ITEM_TEST_BELT", "weight_kg", "heavy"), "weight_kg")

    def test_unknown_rose_evidence_is_an_error(self):
        self.check_error(set_field("ITEM_TEST_BANDAGE", "rose_evidence_id", "EVI_NOPE"), "is not an evidence_instance_id")

    def test_duplicate_rose_evidence_is_an_error(self):
        self.check_error(set_field("ITEM_TEST_JACKET", "rose_evidence_id", "EVI_HARD_DRIVE_CONTRABAND"), "already used")

    def test_export_has_the_new_contract_version_and_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_root(tmp)
            result, path = rules.export(root)
            self.assertEqual(result.errors, [])
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["contractVersion"], "2026-12-19.1")
            self.assertTrue(payload["rules"]["noWeightLimit"])
            by_id = {i["itemId"]: i for i in payload["items"]}
            self.assertAlmostEqual(by_id["ITEM_ROSE_HARD_DRIVE"]["weightKg"], 0.7)
            self.assertEqual(by_id["ITEM_ROSE_SIGNED_DOCUMENT_BINDER"]["roseEvidenceId"], "EVI_SIGNED_TYPED_DOCUMENT")


if __name__ == "__main__":
    unittest.main()