"""Tests for the headless Workbench module and command-line interface (Ticket 13)."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

WORK = Path(__file__).resolve().parents[1]
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

import doda_headless as headless
import doda_workbench_cli as cli
import doda_network_rules as net
import doda_export_freshness as freshness

VALIDATE_CALLS = [
    ("doda_network_rules", "validate_contract"), ("doda_network_rules", "validate_network"),
    ("doda_equipment_rules", "validate_equipment"), ("doda_care_rules", "validate_care"),
    ("doda_condition_rules", "validate_conditions"), ("doda_agent_attribute_rules", "validate_attributes"),
    ("doda_personal_care_rules", "validate_personal_care"), ("doda_time_rules", "validate_time_settings"),
    ("doda_recreation_content_rules", "validate_recreation_content"), ("doda_sobriety_rules", "validate_sobriety"),
    ("doda_territory_rules", "validate_territory"), ("doda_weapon_rules", "validate_weapons"),
    ("doda_input_rules", "validate_inputs"), ("doda_hostile_rules", "validate_hostiles"),
    ("doda_progression_identity_rules", "validate_identities"),
    ("doda_authored_mission_rules", "validate_authored_missions"),
    ("doda_resource_rules", "validate_resources"), ("doda_task_flow_rules", "validate_flows"),
    ("doda_task_staffing_rules", "validate_staffing"), ("doda_collection_rules", "validate_collection"),
    ("doda_collection_model_rules", "validate_models"), ("doda_evidence_instance_rules", "validate_instances"),
    ("doda_task_prerequisite_rules", "validate_prerequisites"), ("doda_vehicle_rules", "validate_vehicles"),
    ("doda_spell_rules", "validate_spells"),
    ("doda_vial_rules", "validate_vials"),
]

EXPORT_ORDER = [module for module, _path, _gated in headless.RULES_OUTPUTS]
FIRST_NINE = EXPORT_ORDER[:9]
ZSCRIPT_GATE = {"doda_equipment_rules", "doda_care_rules", "doda_condition_rules",
                "doda_agent_attribute_rules", "doda_personal_care_rules", "doda_time_rules",
                "doda_recreation_content_rules"}


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class HeadlessImportTests(unittest.TestCase):
    def test_headless_and_cli_import_without_tkinter(self):
        code = ("import sys; import doda_headless, doda_workbench_cli; "
                "sys.exit(1 if 'tkinter' in sys.modules else 0)")
        completed = subprocess.run([sys.executable, "-B", "-c", code], cwd=str(WORK))
        self.assertEqual(completed.returncode, 0)


class PlannedOutputTests(unittest.TestCase):
    def test_rules_outputs_are_named_by_the_module_that_writes_them(self):
        for module, path, _gated in headless.RULES_OUTPUTS + tuple((m, p, True) for m, p in headless.ZSCRIPT_OUTPUTS):
            source = (WORK / f"{module}.py").read_text(encoding="utf-8-sig")
            self.assertIn(Path(path).name, source, f"{module} does not mention {path}")

    def test_content_outputs_are_named_by_the_content_exporter(self):
        source = (WORK / "doda_content_export.py").read_text(encoding="utf-8-sig")
        for path in headless.CONTENT_OUTPUTS:
            self.assertIn(Path(path).name, source)

    def test_plan_lists_every_output_once(self):
        paths = [item["path"] for item in headless.planned_outputs()]
        self.assertEqual(len(paths), len(set(paths)))
        self.assertEqual(len(paths), len(headless.CONTENT_OUTPUTS) + len(headless.RULES_OUTPUTS)
                         + len(headless.ZSCRIPT_OUTPUTS))


class ValidateRulesTests(unittest.TestCase):
    def namespaces(self, calls, failing=None):
        spaces = {}
        for module, func in VALIDATE_CALLS:
            space = spaces.setdefault(module, SimpleNamespace())
            if module == "doda_network_rules":
                space.Result = net.Result

            def recorder(*args, _name=f"{module}.{func}"):
                calls.append(_name)
                if failing == _name:
                    args[-1].errors.append("boom")
            setattr(space, func, recorder)
        return spaces

    def run_validate(self, failing=None):
        calls = []
        spaces = self.namespaces(calls, failing)
        fresh = SimpleNamespace(inspect_freshness=lambda root: SimpleNamespace(warnings=["stale"]))
        with ExitStack() as stack:
            for module, space in spaces.items():
                stack.enter_context(patch.object(headless, module, space))
            stack.enter_context(patch.object(headless, "doda_export_freshness", fresh))
            result = headless.validate_rules(Path("."))
        return calls, result

    def test_validators_run_in_gui_order(self):
        calls, result = self.run_validate()
        self.assertEqual(calls, [f"{m}.{f}" for m, f in VALIDATE_CALLS])
        self.assertTrue(result.valid)

    def test_freshness_warnings_only_when_valid(self):
        _calls, ok = self.run_validate()
        self.assertIn("stale", ok.warnings)
        _calls, bad = self.run_validate(failing="doda_care_rules.validate_care")
        self.assertFalse(bad.valid)
        self.assertNotIn("stale", bad.warnings)


class ExportRulesTests(unittest.TestCase):
    def run_export(self, failing=()):
        calls = []
        logs = []
        spaces = {}
        for module in EXPORT_ORDER:
            def export(root, _name=module):
                calls.append(_name)
                result = net.Result()
                if _name in failing:
                    result.errors.append("boom")
                return result, Path(_name + ".json")
            spaces[module] = SimpleNamespace(export=export)
        spaces["doda_network_rules"].Result = net.Result

        def generate(root):
            calls.append("zscript")
            return Path("catalog.zs"), "a" * 64, True
        zscript = SimpleNamespace(generate=generate)
        with ExitStack() as stack:
            for module, space in spaces.items():
                stack.enter_context(patch.object(headless, module, space))
            stack.enter_context(patch.object(headless, "doda_zscript_catalog", zscript))
            result, out_path = headless.export_rules(Path("."), logs.append)
        return calls, logs, result, out_path

    def test_full_export_order_and_zscript(self):
        calls, logs, result, out_path = self.run_export()
        self.assertEqual(calls, EXPORT_ORDER + ["zscript"])
        self.assertTrue(result.valid)
        self.assertEqual(out_path, Path("doda_network_rules.json"))
        self.assertIn("Task prerequisites exported: doda_task_prerequisite_rules.json", logs)
        self.assertTrue(any(line.startswith("ZScript catalog regenerated: catalog.zs sha256 " + "a" * 16) for line in logs))

    def test_failure_in_first_nine_skips_the_gated_exports(self):
        calls, _logs, result, _out = self.run_export(failing=("doda_vehicle_rules",))
        self.assertEqual(calls, FIRST_NINE)
        self.assertFalse(result.valid)

    def test_zscript_needs_the_seven_catalog_exports_valid(self):
        for module in ZSCRIPT_GATE:
            calls, _logs, result, _out = self.run_export(failing=(module,))
            self.assertNotIn("zscript", calls, module)
            self.assertFalse(result.valid)

    def test_announce_note_is_logged_only_when_requested(self):
        logs = []
        with patch.object(headless, "doda_network_rules", SimpleNamespace(export=lambda r: (_ for _ in ()).throw(RuntimeError("stop")))):
            with self.assertRaises(RuntimeError):
                headless.export_rules(Path("."), logs.append, announce=True)
        self.assertTrue(logs and logs[0].startswith("Rules-only export reuses"))


class CliCommandTests(unittest.TestCase):
    def good_source(self):
        return SimpleNamespace(errors=[], warnings=[], valid=True)

    def test_validate_all_stops_when_source_is_invalid(self):
        bad = SimpleNamespace(errors=["bad"], warnings=[], valid=False)
        with patch.object(cli.headless, "validate_source", return_value=(bad, Path("r.json"))), \
                patch.object(cli.headless, "validate_rules") as rules, \
                patch.object(cli.core, "print_result"):
            code, out, _err = run_cli(["validate-all", "--root", "."])
        self.assertEqual(code, 1)
        rules.assert_not_called()
        self.assertIn("RESULT: FAIL", out)

    def test_validate_all_passes_and_fails_with_rules(self):
        for errors, expected in (([], 0), (["x"], 1)):
            result = net.Result()
            result.errors.extend(errors)
            with patch.object(cli.headless, "validate_source", return_value=(self.good_source(), Path("r.json"))), \
                    patch.object(cli.headless, "validate_rules", return_value=result), \
                    patch.object(cli.core, "print_result"):
                code, _out, _err = run_cli(["validate-all", "--root", "."])
            self.assertEqual(code, expected)

    def test_export_all_dry_run_writes_nothing_and_lists_outputs(self):
        with patch.object(cli.headless, "validate_source_only", return_value=self.good_source()), \
                patch.object(cli.headless, "validate_rules", return_value=net.Result()), \
                patch.object(cli.headless, "export_content_files") as content, \
                patch.object(cli.headless, "export_rules") as rules, \
                patch.object(cli.headless, "validate_source") as with_report:
            code, out, _err = run_cli(["export-all", "--dry-run", "--root", "."])
        self.assertEqual(code, 0)
        content.assert_not_called()
        rules.assert_not_called()
        with_report.assert_not_called()
        self.assertIn("build/doda-generated-content.pk3", out)
        self.assertIn("generated/data/input_binding_catalog.json", out)
        self.assertIn("this command wrote nothing", out)

    def test_export_all_stops_when_content_export_fails(self):
        with patch.object(cli.headless, "export_content_files", side_effect=RuntimeError("no")), \
                patch.object(cli.headless, "export_rules") as rules:
            code, out, _err = run_cli(["export-all", "--root", "."])
        self.assertEqual(code, 1)
        rules.assert_not_called()
        self.assertIn("catalog was not regenerated", out)

    def test_export_all_reports_incomplete_when_rules_fail(self):
        failed = net.Result()
        failed.errors.append("boom")
        with patch.object(cli.headless, "export_content_files", return_value=({"pk3_overlay": Path("a.pk3")}, [])), \
                patch.object(cli.headless, "export_rules", return_value=(failed, None)):
            code, out, _err = run_cli(["export-all", "--root", "."])
        self.assertEqual(code, 1)
        self.assertIn("no full success", out)

    def test_export_all_success_rebuilds_pk3_then_exports_rules(self):
        order = []
        with patch.object(cli.headless, "export_content_files", side_effect=lambda r: order.append("content") or ({"pk3_overlay": Path("a.pk3")}, [])), \
                patch.object(cli.headless, "export_rules", side_effect=lambda r, log, a: order.append("rules") or (net.Result(), None)):
            code, out, _err = run_cli(["export-all", "--root", "."])
        self.assertEqual(code, 0)
        self.assertEqual(order, ["content", "rules"])
        self.assertIn("Export All completed", out)

    def test_check_registry_exit_codes(self):
        with patch.object(cli.headless, "check_registry", return_value=["problem"]):
            self.assertEqual(run_cli(["check-registry", "--root", "."])[0], 1)
        with patch.object(cli.headless, "check_registry", return_value=[]):
            self.assertEqual(run_cli(["check-registry", "--root", "."])[0], 0)

    def test_list_pages_json_matches_registry(self):
        code, out, _err = run_cli(["list-pages", "--root", ".", "--json"])
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(payload["exitCode"], 0)
        self.assertEqual(len(payload["pages"]), len(headless.doda_page_registry.PAGES))

    def test_json_mode_keeps_stdout_machine_readable(self):
        with patch.object(cli.headless, "check_registry", return_value=["problem"]):
            code, out, err = run_cli(["check-registry", "--root", ".", "--json"])
        self.assertEqual(json.loads(out)["valid"], False)
        self.assertIn("PROBLEM: problem", err)

    def test_unknown_command_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                cli.main(["nope"])


class DiffClassificationTests(unittest.TestCase):
    def test_timestamp_and_path_changes_are_noise(self):
        old = json.dumps({"generatedAtUtc": "a", "projectRoot": "C:/x", "rows": [1]}).encode()
        new = json.dumps({"generatedAtUtc": "b", "projectRoot": "D:/y", "rows": [1]}).encode()
        self.assertEqual(cli.classify_change("generated/data/a.json", old, new), "noise-only")

    def test_row_change_is_content_change(self):
        old = json.dumps({"generatedAtUtc": "a", "rows": [1]}).encode()
        new = json.dumps({"generatedAtUtc": "b", "rows": [2]}).encode()
        self.assertEqual(cli.classify_change("generated/data/a.json", old, new), "content-change")

    def test_new_deleted_and_non_json(self):
        self.assertEqual(cli.classify_change("a.json", None, b"{}"), "new-file")
        self.assertEqual(cli.classify_change("a.json", b"{}", None), "deleted")
        self.assertEqual(cli.classify_change("build/a.pk3", b"x", b"y"), "binary-change")

    def test_manifest_hash_follows_noise_only_output(self):
        key = "generated/data/department_content.json"
        old = json.dumps({"generatedAtUtc": "a", "outputFiles": {key: "h1", "other": "k"}}).encode()
        new = json.dumps({"generatedAtUtc": "b", "outputFiles": {key: "h2", "other": "k"}}).encode()
        path = "generated/manifest/content_manifest.json"
        self.assertEqual(cli.classify_change(path, old, new, {key}), "noise-only")
        self.assertEqual(cli.classify_change(path, old, new, set()), "content-change")
        changed = json.dumps({"generatedAtUtc": "b", "outputFiles": {key: "h2", "other": "z"}}).encode()
        self.assertEqual(cli.classify_change(path, old, changed, {key}), "content-change")


class BinaryChangeTests(unittest.TestCase):
    def test_changed_non_json_file_is_binary_change(self):
        self.assertEqual(cli.classify_change("build/a.pk3", b"x", b"y"), "binary-change")

    def test_identical_non_json_bytes_are_noise_only(self):
        self.assertEqual(cli.classify_change("build/a.pk3", b"same", b"same"), "noise-only")

    def test_invalid_json_stays_unclassified(self):
        self.assertEqual(cli.classify_change("generated/a.json", b"{", b"{}"), "unclassified")

    def test_diff_summary_labels_a_changed_pk3_binary_change(self):
        def fake_git(root, args):
            if args[0] == "diff":
                return 0, b"M\tbuild/doda-generated-content.pk3\n"
            if args[0] == "ls-files":
                return 0, b""
            return 0, b"old bytes"
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "build" / "doda-generated-content.pk3"
            target.parent.mkdir()
            target.write_bytes(b"new bytes")
            with patch.object(cli, "_git", side_effect=fake_git):
                results = cli.summarize_diff(folder)
        self.assertEqual(results, {"build/doda-generated-content.pk3": "binary-change"})

    def test_diff_summary_command_counts_binary_changes(self):
        with patch.object(cli, "summarize_diff", return_value={"build/a.pk3": "binary-change"}):
            code, out, _err = run_cli(["diff-summary", "--root", "."])
        self.assertEqual(code, 0)
        self.assertIn("binary-change: 1", out)


class StatusAndCatalogTests(unittest.TestCase):
    def report(self, catalog_state):
        catalog = freshness.Stage(catalog_state, "Older than the JSON.", "Run Export All.")
        return freshness.FreshnessReport(freshness.Stage(freshness.CURRENT, "Matches."), catalog)

    def run_status(self, report, *extra):
        with patch.object(cli.freshness, "inspect_freshness", return_value=report) as inspect, \
                patch.object(cli.headless, "export_content_files") as content, \
                patch.object(cli.headless, "export_rules") as rules:
            result = run_cli(["status", "--root", ".", *extra])
        inspect.assert_called_once()
        content.assert_not_called()
        rules.assert_not_called()
        return result

    def test_status_warns_but_exits_zero_when_stale(self):
        code, out, _err = self.run_status(self.report(freshness.STALE))
        self.assertEqual(code, 0)
        self.assertIn("ZScript catalog vs JSON: STALE", out)
        self.assertIn("PASS (with warnings)", out)

    def test_status_strict_fails_when_stale(self):
        code, out, _err = self.run_status(self.report(freshness.STALE), "--strict")
        self.assertEqual(code, 1)
        self.assertIn("FAIL", out)

    def test_status_current_passes_even_when_strict(self):
        code, out, _err = self.run_status(self.report(freshness.CURRENT), "--strict")
        self.assertEqual(code, 0)
        self.assertIn("RESULT: PASS", out)

    def test_status_json_payload(self):
        code, out, _err = self.run_status(self.report(freshness.MISSING), "--json")
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(data["command"], "status")
        self.assertFalse(data["current"])
        self.assertEqual(data["catalog"]["state"], freshness.MISSING)
        self.assertEqual(len(data["warnings"]), 1)
        self.assertEqual(data["errors"], [])

    def run_catalog(self, *extra, **patch_kwargs):
        with patch.object(cli.zscript_catalog, "is_current", **patch_kwargs), \
                patch.object(cli.zscript_catalog, "generate") as generate:
            result = run_cli(["check-catalog", "--root", ".", *extra])
        generate.assert_not_called()
        return result

    def test_check_catalog_current_exits_zero(self):
        code, out, _err = self.run_catalog(return_value=True)
        self.assertEqual(code, 0)
        self.assertIn("PASS (catalog current)", out)

    def test_check_catalog_stale_exits_one(self):
        code, out, _err = self.run_catalog(return_value=False)
        self.assertEqual(code, 1)
        self.assertIn("FAIL (catalog stale or missing)", out)

    def test_check_catalog_error_exits_one(self):
        code, out, _err = self.run_catalog(side_effect=FileNotFoundError("missing source"))
        self.assertEqual(code, 1)
        self.assertIn("could not run", out)

    def test_check_catalog_json_payload(self):
        code, out, _err = self.run_catalog("--json", return_value=False)
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(data["command"], "check-catalog")
        self.assertFalse(data["current"])
        self.assertEqual(len(data["errors"]), 1)


class TestCommandTests(unittest.TestCase):
    def suite(self, outcome):
        class Sample(unittest.TestCase):
            def test_one(self):
                if outcome == "fail":
                    self.fail("boom")
                if outcome == "error":
                    raise RuntimeError("bad")
                if outcome == "skip":
                    self.skipTest("later")
        return unittest.TestSuite([Sample("test_one")])

    def run_test_cmd(self, suite, *extra):
        with patch.object(cli.unittest.TestLoader, "discover", return_value=suite) as discover:
            result = run_cli(["test", "--root", ".", *extra])
        return result, discover

    def test_passing_run_exits_zero_with_default_pattern(self):
        (code, out, _err), discover = self.run_test_cmd(self.suite("pass"))
        self.assertEqual(code, 0)
        self.assertIn("RESULT: PASS", out)
        self.assertEqual(discover.call_args.kwargs["pattern"], "test*.py")

    def test_pattern_is_passed_to_discovery(self):
        (_code, _out, _err), discover = self.run_test_cmd(self.suite("pass"), "--pattern", "test_x*.py")
        self.assertEqual(discover.call_args.kwargs["pattern"], "test_x*.py")

    def test_failure_exits_one_and_json_lists_it(self):
        (code, out, _err), _discover = self.run_test_cmd(self.suite("fail"), "--json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertFalse(data["valid"])
        self.assertEqual((data["testsRun"], data["failed"], data["errored"], data["skipped"]), (1, 1, 0, 0))
        self.assertEqual(len(data["errors"]), 1)
        self.assertTrue(data["errors"][0].startswith("FAIL: "))

    def test_error_exits_one(self):
        (code, out, _err), _discover = self.run_test_cmd(self.suite("error"), "--json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(data["errored"], 1)
        self.assertTrue(data["errors"][0].startswith("ERROR: "))

    def test_skipped_test_still_passes(self):
        (code, out, _err), _discover = self.run_test_cmd(self.suite("skip"), "--json")
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(data["skipped"], 1)

    def test_no_matching_tests_is_a_failure(self):
        (code, out, _err), _discover = self.run_test_cmd(unittest.TestSuite())
        self.assertEqual(code, 1)
        self.assertIn("No tests matched", out)


class OutputOptionTests(unittest.TestCase):
    def run_registry(self, *extra):
        with patch.object(cli.headless, "check_registry", return_value=[]):
            return run_cli(["check-registry", "--root", ".", *extra])

    def test_out_writes_the_same_text_as_stdout_without_bom(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "result.txt"
            code, out, _err = self.run_registry("--out", str(target))
            self.assertEqual(code, 0)
            self.assertIn("RESULT: PASS", out)
            self.assertEqual(target.read_text(encoding="utf-8"), out)
            self.assertFalse(target.read_bytes().startswith(b"\xef\xbb\xbf"))

    def test_out_with_json_writes_the_json_object(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "result.json"
            code, out, _err = self.run_registry("--json", "--out", str(target))
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), json.loads(out))

    def test_out_into_a_missing_folder_exits_two_and_keeps_stdout(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "missing" / "result.txt"
            code, out, err = self.run_registry("--out", str(target))
        self.assertEqual(code, 2)
        self.assertIn("could not write", err)
        self.assertIn("RESULT: PASS", out)

    def test_clipboard_pipes_the_output_to_powershell(self):
        done = SimpleNamespace(returncode=0, stderr=b"")
        with patch.object(cli.sys, "platform", "win32"), \
                patch.object(cli.subprocess, "run", return_value=done) as run:
            code, out, _err = self.run_registry("--clipboard")
        self.assertEqual(code, 0)
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0][0], "powershell.exe")
        self.assertIn("Set-Clipboard", run.call_args.args[0][-1])
        self.assertEqual(run.call_args.kwargs["input"], out.encode("utf-8"))

    def test_clipboard_failure_exits_two_and_keeps_stdout(self):
        done = SimpleNamespace(returncode=1, stderr=b"nope")
        with patch.object(cli.sys, "platform", "win32"), \
                patch.object(cli.subprocess, "run", return_value=done):
            code, out, err = self.run_registry("--clipboard")
        self.assertEqual(code, 2)
        self.assertIn("could not copy to the clipboard", err)
        self.assertIn("RESULT: PASS", out)

    def test_clipboard_is_windows_only(self):
        with patch.object(cli.sys, "platform", "linux"), \
                patch.object(cli.subprocess, "run") as run:
            code, _out, err = self.run_registry("--clipboard")
        self.assertEqual(code, 2)
        self.assertIn("Windows only", err)
        run.assert_not_called()

    def test_nothing_is_copied_unless_requested(self):
        with patch.object(cli.subprocess, "run") as run:
            code, _out, _err = self.run_registry()
        self.assertEqual(code, 0)
        run.assert_not_called()

    def test_every_command_accepts_out_and_clipboard(self):
        parser = cli.build_parser()
        for name in cli.COMMANDS:
            args = parser.parse_args([name, "--out", "x.txt", "--clipboard"])
            self.assertEqual(args.out, Path("x.txt"))
            self.assertTrue(args.clipboard)


class GuiWrapperTests(unittest.TestCase):
    def test_run_network_rules_only_delegates_to_headless(self):
        import ast
        tree = ast.parse((WORK / "doda_content_gui.py").read_text(encoding="utf-8-sig"))
        node = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "run_network_rules")
        called = {(c.func.value.id, c.func.attr) for c in ast.walk(node)
                  if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                  and isinstance(c.func.value, ast.Name)}
        self.assertIn(("doda_headless", "export_rules"), called)
        self.assertIn(("doda_headless", "validate_rules"), called)
        self.assertEqual([n for n, _ in called if n.startswith("doda_") and n != "doda_headless"], [])


if __name__ == "__main__":
    unittest.main()
