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
import doda_vial_rules as vr

ENUM_VALUES = {"VIAL_COLOR": ["RED", "BLUE"], "CULTIST_CLASS": ["CULTIST_2", "CULTIST_3"]}


def _enums():
    return [{"enum_group": g, "enum_value": v, "display_label": v, "description": "", "sort_order": "10",
             "active": "TRUE"} for g, vals in ENUM_VALUES.items() for v in vals]


def _role(**kw):
    row = {c: "" for c in vr.VIAL_ROLE_COLUMNS}
    row.update(vial_id="VIAL_A", display_name="A", color="RED", source_reference="test", sort_order="10", active="false")
    row.update(kw)
    return row


def _vial(**kw):
    row = {c: "" for c in vr.ALCHEMY_VIAL_COLUMNS}
    row.update(alchemy_vial_id="AV_A", cultist_class="CULTIST_2", cultist_variant="a", vial_id="VIAL_A",
               no_gameplay_vials="false", amount="randomized", source_reference="test", sort_order="10", active="false")
    row.update(kw)
    return row


def _none(**kw):
    return _vial(alchemy_vial_id="AV_NONE", cultist_class="CULTIST_3", vial_id="", no_gameplay_vials="true",
                 amount="", note="Carries no gameplay vials.", **kw)


def _write(src, name, cols, rows):
    with (src / name).open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\r\n")
        w.writeheader()
        w.writerows(rows)


class VialRuleTests(unittest.TestCase):
    def setUp(self):
        self.roots = []

    def tearDown(self):
        for root in self.roots:
            shutil.rmtree(root, ignore_errors=True)

    def make_root(self, roles, vials):
        root = Path(tempfile.gettempdir()) / f"doda_vial_test_{uuid.uuid4().hex}"
        src = root / "data_authoring" / "source"
        src.mkdir(parents=True)
        self.roots.append(root)
        _write(src, vr.VIAL_ROLES_FILE, vr.VIAL_ROLE_COLUMNS, roles)
        _write(src, vr.ALCHEMY_VIALS_FILE, vr.ALCHEMY_VIAL_COLUMNS, vials)
        _write(src, "enum_catalog.csv", vr.ENUM_COLUMNS, _enums())
        return root

    def run_rules(self, roles, vials):
        root = self.make_root(roles, vials)
        res = net.Result()
        data = vr.validate_vials(root, res)
        return res, data, root

    def assert_error(self, res, text):
        self.assertTrue(any(text in e for e in res.errors), res.errors)

    def test_valid_rows_pass(self):
        res, data, _ = self.run_rules([_role()], [_vial(), _none()])
        self.assertEqual(res.errors, [])
        self.assertEqual(len(data["vialRoles"]), 1)
        self.assertEqual(len(data["alchemyVials"]), 2)

    def test_duplicate_role_id(self):
        res, _, _ = self.run_rules([_role(), _role(color="BLUE")], [])
        self.assert_error(res, "duplicate vial_id")

    def test_bad_role_id_pattern(self):
        res, _, _ = self.run_rules([_role(vial_id="vial-a")], [])
        self.assert_error(res, "upper-case")

    def test_unknown_color(self):
        res, _, _ = self.run_rules([_role(color="ORANGE")], [])
        self.assert_error(res, "unknown color")

    def test_duplicate_color(self):
        res, _, _ = self.run_rules([_role(), _role(vial_id="VIAL_B")], [])
        self.assert_error(res, "already used")

    def test_role_needs_source_reference(self):
        res, _, _ = self.run_rules([_role(source_reference="")], [])
        self.assert_error(res, "source_reference is required")

    def test_unknown_cultist_class(self):
        res, _, _ = self.run_rules([_role()], [_vial(cultist_class="CULTIST_9")])
        self.assert_error(res, "unknown cultist_class")

    def test_unknown_vial_id(self):
        res, _, _ = self.run_rules([_role()], [_vial(vial_id="VIAL_X")])
        self.assert_error(res, "unknown vial_id")

    def test_real_row_needs_amount(self):
        res, _, _ = self.run_rules([_role()], [_vial(amount="")])
        self.assert_error(res, "amount is required")

    def test_no_vials_row_rules(self):
        res, _, _ = self.run_rules([_role()], [_none(), _vial(alchemy_vial_id="AV_B", cultist_class="CULTIST_3")])
        self.assert_error(res, "both a no-vials row and vial rows")
        res, _, _ = self.run_rules([_role()], [_vial(no_gameplay_vials="true", amount="", note="x")])
        self.assert_error(res, "blank vial_id")
        res, _, _ = self.run_rules([_role()], [_vial(alchemy_vial_id="AV_N", vial_id="", no_gameplay_vials="true", amount="", note="")])
        self.assert_error(res, "requires a note")

    def test_duplicate_assignment(self):
        res, _, _ = self.run_rules([_role()], [_vial(), _vial(alchemy_vial_id="AV_B")])
        self.assert_error(res, "duplicate cultist_class")

    def test_active_row_with_inactive_role(self):
        res, _, _ = self.run_rules([_role(active="false")], [_vial(active="true")])
        self.assert_error(res, "inactive role")

    def test_export_writes_catalog(self):
        root = self.make_root([_role()], [_vial(), _none()])
        res, out = vr.export(root)
        self.assertTrue(res.valid, res.errors)
        payload = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], "doda.vial_catalog")
        self.assertEqual(len(payload["alchemyVials"]), 2)


if __name__ == "__main__":
    unittest.main()
