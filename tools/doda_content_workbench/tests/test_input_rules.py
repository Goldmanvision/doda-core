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
import doda_input_rules as inp
import doda_page_registry as reg


def _a(aid, context="ANY", required="false", active="true", order=10):
    return {"action_id": aid, "display_name": aid, "context": context, "required": required,
            "source_reference": "test", "description": "", "sort_order": str(order), "active": active}


def _b(bid, aid, key="R", trigger="ON_PRESS", hold="", dbl="", active="true", order=10, tap=""):
    return {"binding_id": bid, "action_id": aid, "key": key, "trigger_type": trigger, "tap_ms": tap,
            "hold_ms": hold, "double_tap_ms": dbl, "source_reference": "test", "description": "",
            "sort_order": str(order), "active": active}


def _write(src, name, columns, rows):
    with (src / name).open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\r\n")
        w.writeheader()
        w.writerows(rows)


class InputRuleTests(unittest.TestCase):
    def setUp(self):
        self.roots = []

    def tearDown(self):
        for root in self.roots:
            shutil.rmtree(root, ignore_errors=True)

    def make_root(self, actions=None, bindings=None):
        root = Path(tempfile.gettempdir()) / f"doda_inp_test_{uuid.uuid4().hex}"
        src = root / "data_authoring" / "source"
        src.mkdir(parents=True)
        if actions is not None:
            _write(src, inp.ACTIONS_FILE, inp.ACTION_COLUMNS, actions)
        if bindings is not None:
            _write(src, inp.BINDINGS_FILE, inp.BINDING_COLUMNS, bindings)
        self.roots.append(root)
        return root

    def run_rows(self, actions, bindings):
        res = net.Result()
        data = inp.validate_inputs(self.make_root(actions, bindings), res)
        return res, data

    def has(self, res, text, kind="errors"):
        return any(text in e for e in getattr(res, kind))

    def test_valid(self):
        res, data = self.run_rows([_a("A", required="true"), _a("B", "AKIMBO", order=20)],
                                  [_b("b1", "A"), _b("b2", "B", "V", "ON_HOLD", hold="250", order=20)])
        self.assertEqual(res.errors, [])
        self.assertEqual(res.warnings, [])
        self.assertEqual(data["bindings"][1]["holdMs"], 250)

    def test_blank_and_duplicate_ids(self):
        res, _ = self.run_rows([_a("A"), _a("A")], [_b("b1", "A"), _b("b1", "A")])
        self.assertTrue(self.has(res, "blank or duplicate action_id"))
        self.assertTrue(self.has(res, "blank or duplicate binding_id"))
        res, _ = self.run_rows([_a("")], [_b("", "A")])
        self.assertTrue(self.has(res, "blank or duplicate action_id"))
        self.assertTrue(self.has(res, "blank or duplicate binding_id"))

    def test_unknown_action_trigger_and_context(self):
        res, _ = self.run_rows([_a("A", "SIDEWAYS")], [_b("b1", "NOPE", trigger="ON_SHOUT")])
        self.assertTrue(self.has(res, "context must be one of"))
        self.assertTrue(self.has(res, "unknown action_id"))
        self.assertTrue(self.has(res, "trigger_type must be one of"))

    def test_on_tap_is_a_trigger(self):
        self.assertIn("ON_TAP", inp.TRIGGERS)
        self.assertIn("tap_ms", inp.BINDING_COLUMNS)

    def test_durations(self):
        res, _ = self.run_rows([_a("A")], [_b("b1", "A", trigger="ON_HOLD"),
                                          _b("b2", "A", "V", "ON_DOUBLE_TAP"),
                                          _b("b3", "A", "C", "ON_HOLD", hold="0"),
                                          _b("b4", "A", "X", "ON_TAP"),
                                          _b("b5", "A", "Z", "ON_TAP", tap="0")])
        self.assertTrue(self.has(res, "hold_ms is required for ON_HOLD"))
        self.assertTrue(self.has(res, "double_tap_ms is required for ON_DOUBLE_TAP"))
        self.assertTrue(self.has(res, "hold_ms must be a positive whole number"))
        self.assertTrue(self.has(res, "tap_ms is required for ON_TAP"))
        self.assertTrue(self.has(res, "tap_ms must be a positive whole number"))

    def test_tap_and_hold_on_same_key_do_not_conflict(self):
        res, _ = self.run_rows([_a("A"), _a("B")],
                               [_b("b1", "A", "R", "ON_TAP", tap="250"), _b("b2", "B", "R", "ON_HOLD", hold="250")])
        self.assertEqual(res.errors, [])
        self.assertEqual(res.warnings, [])

    def test_conflict_warns_for_overlapping_contexts(self):
        res, _ = self.run_rows([_a("A"), _a("B", "AKIMBO")], [_b("b1", "A"), _b("b2", "B")])
        self.assertEqual(res.errors, [])
        self.assertTrue(self.has(res, "both use", "warnings"))

    def test_separate_contexts_and_inactive_do_not_warn(self):
        res, _ = self.run_rows([_a("A", "AKIMBO"), _a("B", "SINGLE_WEAPON"), _a("C")],
                               [_b("b1", "A"), _b("b2", "B"), _b("b3", "C", active="false")])
        self.assertEqual(res.warnings, [])

    def test_raw_edge_sharing_key_with_timed_trigger_warns(self):
        res, _ = self.run_rows([_a("A"), _a("B")],
                               [_b("b1", "A", "R", "ON_PRESS"), _b("b2", "B", "R", "ON_HOLD", hold="250")])
        self.assertEqual(res.errors, [])
        self.assertTrue(self.has(res, "shares key R with timed ON_HOLD", "warnings"))
        res, _ = self.run_rows([_a("A"), _a("B")],
                               [_b("b1", "A", "R", "ON_RELEASE"), _b("b2", "B", "R", "ON_TAP", tap="250")])
        self.assertTrue(self.has(res, "shares key R with timed ON_TAP", "warnings"))

    def test_raw_edge_with_timed_trigger_in_other_context_or_inactive_does_not_warn(self):
        res, _ = self.run_rows([_a("A", "AKIMBO"), _a("B", "SINGLE_WEAPON"), _a("C")],
                               [_b("b1", "A", "R", "ON_PRESS"), _b("b2", "B", "R", "ON_HOLD", hold="250"),
                                _b("b3", "C", "V", "ON_PRESS"), _b("b4", "C", "V", "ON_TAP", tap="250", active="false")])
        self.assertEqual(res.warnings, [])

    def test_required_action_without_active_binding_warns(self):
        res, _ = self.run_rows([_a("A", required="true")], [_b("b1", "A", active="false")])
        self.assertEqual(res.errors, [])
        self.assertTrue(self.has(res, "has no active binding", "warnings"))

    def test_active_binding_without_key_warns(self):
        res, _ = self.run_rows([_a("A")], [_b("b1", "A", key="")])
        self.assertTrue(self.has(res, "has no key", "warnings"))

    def test_missing_files_warn_only(self):
        res = net.Result()
        inp.validate_inputs(self.make_root(), res)
        self.assertEqual(res.errors, [])
        self.assertTrue(self.has(res, "Source file not present", "warnings"))

    def test_export_writes_catalog(self):
        root = self.make_root([_a("A", required="true")], [_b("b1", "A", "R", "ON_TAP", tap="250")])
        res, out = inp.export(root)
        self.assertTrue(res.valid)
        payload = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], "doda.input_binding_catalog")
        self.assertTrue(payload["authoringOnly"])
        self.assertFalse(payload["runtimeImplemented"])
        self.assertEqual(payload["bindings"][0]["tapMs"], 250)
        self.assertIn("ON_TAP", payload["triggers"])
        root = self.make_root([_a("A"), _a("A")], [])
        res, out = inp.export(root)
        self.assertFalse(res.valid)
        self.assertIsNone(out)
        self.assertFalse((root / "generated" / "data" / "input_binding_catalog.json").exists())

    def test_shipped_seed_data_is_clean(self):
        root = net.find_project_root(Path(__file__).resolve().parent)
        res = net.Result()
        data = inp.validate_inputs(root, res)
        self.assertEqual(res.errors, [])
        self.assertEqual(res.warnings, [])
        self.assertIn("ACT_RELOAD", [a["actionId"] for a in data["actions"]])
        triggers = {b["triggerType"] for b in data["bindings"]}
        self.assertIn("ON_TAP", triggers)
        self.assertNotIn("ON_RELEASE", triggers)


class InputRegistryTests(unittest.TestCase):
    def test_registry_consistent(self):
        self.assertEqual(reg.check_registry(), [])

    def test_groups_and_pages(self):
        pages = {p.page_id: p for p in reg.PAGES}
        self.assertIn("Player Data", reg.GROUP_ORDER)
        self.assertEqual(pages["weapons"].group, "Equipment")
        self.assertEqual(pages["input_actions"].group, "Player Data")
        self.assertEqual(pages["input_bindings"].group, "Player Data")

    def test_tab_text_maps(self):
        self.assertEqual(reg.page_for_tab_text("Input Actions \u2014 Editor").page_id, "input_actions")
        self.assertEqual(reg.page_for_tab_text("Input Bindings \u2014 Editor").page_id, "input_bindings")
        self.assertEqual(reg.page_for_tab_text("Weapons \u2014 Editor").page_id, "weapons")

    def test_tap_field_in_registry(self):
        self.assertIn("tap_ms", reg.TABLE_METADATA["input_bindings"].columns)


if __name__ == "__main__":
    unittest.main()
