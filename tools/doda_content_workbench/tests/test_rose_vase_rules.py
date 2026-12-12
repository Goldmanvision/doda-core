import csv
import tempfile
import unittest
from pathlib import Path
import doda_network_rules as net
import doda_rose_vase_rules as rose_vase


class VaseTypeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.src = self.root / "data_authoring/source"
        self.src.mkdir(parents=True)
        self.columns = rose_vase.VASE_COLUMNS
        self.rows = [dict(zip(rose_vase.VASE_COLUMNS, (
            "VASE_TABLE_TOP", "Table top", "A flat surface holding loose items.",
            "10", "true",
        )))]

    def tearDown(self):
        self.tmp.cleanup()

    def validate(self):
        with (self.src / rose_vase.VASE_TYPES_FILE).open(
            "w", encoding="utf-8", newline=""
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=self.columns)
            writer.writeheader()
            writer.writerows(self.rows)
        result = net.Result()
        data = rose_vase.validate_rose_vase_rules(self.root, result)
        return result, data

    def test_valid_definition(self):
        result, data = self.validate()
        self.assertTrue(result.valid, result.errors)
        item = data["vaseTypes"][0]
        self.assertEqual(item["vaseTypeId"], "VASE_TABLE_TOP")
        self.assertEqual(item["sortOrder"], 10)
        self.assertTrue(item["active"])

    def test_empty_table_is_valid(self):
        self.rows = []
        result, data = self.validate()
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(data["vaseTypes"], [])

    def test_missing_file_is_skipped(self):
        result = net.Result()
        data = rose_vase.validate_rose_vase_rules(self.root, result)
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(data, {"vaseTypes": [], "rules": []})
        self.assertTrue(any("not present" in w for w in result.warnings))

    def test_duplicate(self):
        self.rows.append(dict(self.rows[0]))
        self.assertFalse(self.validate()[0].valid)

    def test_invalid_id(self):
        for value in ("bad id", "", "1START", "lower"):
            with self.subTest(value=value):
                self.rows[0]["vase_type_id"] = value
                self.assertFalse(self.validate()[0].valid)

    def test_required_text(self):
        for field in ("display_name", "description"):
            with self.subTest(field=field):
                original = self.rows[0][field]
                self.rows[0][field] = ""
                self.assertFalse(self.validate()[0].valid)
                self.rows[0][field] = original

    def test_invalid_active(self):
        self.rows[0]["active"] = "maybe"
        self.assertFalse(self.validate()[0].valid)

    def test_invalid_sort(self):
        for value in ("-1", "abc", ""):
            with self.subTest(value=value):
                self.rows[0]["sort_order"] = value
                self.assertFalse(self.validate()[0].valid)

    def test_missing_header_column(self):
        self.columns = rose_vase.VASE_COLUMNS[:-1]
        self.rows = [{k: v for k, v in self.rows[0].items() if k != "active"}]
        self.assertFalse(self.validate()[0].valid)

    def test_sorted_by_sort_order(self):
        second = dict(self.rows[0], vase_type_id="VASE_SHELF", sort_order="5")
        self.rows.append(second)
        result, data = self.validate()
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(
            [item["vaseTypeId"] for item in data["vaseTypes"]],
            ["VASE_SHELF", "VASE_TABLE_TOP"],
        )


if __name__ == "__main__":
    unittest.main()