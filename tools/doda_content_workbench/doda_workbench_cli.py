"""Command-line interface for the DoDA Content Workbench (Ticket 13).

Commands: validate-all, export-all (with --dry-run), check-registry,
list-pages, diff-summary, status, check-catalog and test (Ticket 18). Exit code 0 means pass, 1 means failure and
2 means the project root or git could not be used, or that --out or
--clipboard failed. With --json the human text
goes to stderr and one JSON object goes to stdout.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

import doda_headless as headless
import doda_content_workbench as core
import doda_export_freshness as freshness
import doda_zscript_catalog as zscript_catalog

NOISE_KEYS = ("generatedAtUtc", "projectRoot")


def _log(message):
    print(message)


def _strip_noise(value):
    if isinstance(value, dict):
        return {k: _strip_noise(v) for k, v in value.items() if k not in NOISE_KEYS}
    if isinstance(value, list):
        return [_strip_noise(v) for v in value]
    return value


def classify_change(path, old_bytes, new_bytes, noise_only_paths=()):
    """Classify one changed generated file.

    Returns new-file, deleted, noise-only, content-change, binary-change or
    unclassified. A changed non-JSON file is binary-change when its SHA-256 hash
    differs and noise-only when its bytes are identical.
    Noise is generatedAtUtc and projectRoot. In the manifest, output hashes of
    files that are themselves noise-only are also treated as noise.
    """
    if old_bytes is None:
        return "new-file"
    if new_bytes is None:
        return "deleted"
    if not str(path).endswith(".json"):
        if hashlib.sha256(old_bytes).digest() == hashlib.sha256(new_bytes).digest():
            return "noise-only"
        return "binary-change"
    try:
        old = json.loads(old_bytes.decode("utf-8-sig"))
        new = json.loads(new_bytes.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        return "unclassified"
    old_n = _strip_noise(old)
    new_n = _strip_noise(new)
    if str(path).endswith("content_manifest.json") and isinstance(old_n, dict) and isinstance(new_n, dict):
        for doc in (old_n, new_n):
            outputs = doc.get("outputFiles")
            if isinstance(outputs, dict):
                for key in list(outputs):
                    if key in noise_only_paths:
                        outputs.pop(key)
    return "noise-only" if old_n == new_n else "content-change"


def _git(root, args):
    completed = subprocess.run(["git", "-C", str(root)] + list(args), capture_output=True)
    return completed.returncode, completed.stdout + (b"" if completed.returncode == 0 else completed.stderr)


def summarize_diff(root, ref="HEAD"):
    """Classify changes under generated/ and build/ against a git ref."""
    code, out = _git(root, ["diff", "--name-status", ref, "--", "generated", "build"])
    if code != 0:
        raise RuntimeError("git diff failed: " + out.decode("utf-8", "replace").strip())
    entries = []
    for line in out.decode("utf-8", "replace").splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            entries.append((parts[0][:1], parts[-1]))
    code, listed = _git(root, ["ls-files", "--others", "--exclude-standard", "--", "generated", "build"])
    if code != 0:
        raise RuntimeError("git ls-files failed: " + listed.decode("utf-8", "replace").strip())
    untracked = [p for p in listed.decode("utf-8", "replace").splitlines() if p]
    results = {}
    noise = set()
    for status, path in sorted(entries, key=lambda e: e[1].endswith("content_manifest.json")):
        old = None
        new = None
        if status != "A":
            code, data = _git(root, ["show", f"{ref}:{path}"])
            old = data if code == 0 else None
        if status != "D":
            file = Path(root) / path
            new = file.read_bytes() if file.is_file() else None
        kind = classify_change(path, old, new, noise)
        if kind == "noise-only":
            noise.add(path)
        results[path] = kind
    for path in untracked:
        results.setdefault(path, "new-file")
    return results


def _report_rules(mode, result, out_path=None):
    for line in result.warnings:
        print(f"  NETWORK WARNING: {line}")
    for line in result.errors:
        print(f"  NETWORK ERROR: {line}")
    if out_path is not None:
        print(f"Network rules exported: {out_path}")
    verdict = "PASS" if result.valid else "FAIL"
    print(f"Network rules {mode}: {verdict} ({len(result.errors)} errors, {len(result.warnings)} warnings)")


def _payload(command, valid, errors, warnings, **extra):
    data = {"command": command, "valid": bool(valid), "errors": list(errors), "warnings": list(warnings)}
    data.update(extra)
    return data


def cmd_validate_all(root, args):
    source, report_path = headless.validate_source(root)
    s_errors, s_warnings, s_valid = headless.source_summary(source)
    core.print_result(root, source, report_path)
    if not s_valid:
        print("Validate All stopped: source validation failed; rules were not validated.")
        print("RESULT: FAIL")
        return 1, _payload("validate-all", False, s_errors, s_warnings, sourceValid=False, rulesValidated=False)
    try:
        rules = headless.validate_rules(root, _log)
    except Exception as error:
        print(f"ERROR: Network rules validate could not run: {error}")
        print("RESULT: FAIL")
        return 1, _payload("validate-all", False, s_errors + [str(error)], s_warnings, sourceValid=True, rulesValidated=False)
    _report_rules("validate", rules)
    print("RESULT:", "PASS" if rules.valid else "FAIL")
    return (0 if rules.valid else 1), _payload(
        "validate-all", rules.valid, s_errors + rules.errors, s_warnings + rules.warnings,
        sourceValid=True, rulesValidated=True)


def cmd_export_all(root, args):
    if args.dry_run:
        source = headless.validate_source_only(root)
        s_errors, s_warnings, s_valid = headless.source_summary(source)
        for line in s_warnings:
            print("WARNING:", line)
        for line in s_errors:
            print("ERROR:", line)
        if not s_valid:
            print("Dry run stopped: source validation failed.")
            print("RESULT: FAIL")
            return 1, _payload("export-all", False, s_errors, s_warnings, dryRun=True, plannedOutputs=[])
        try:
            rules = headless.validate_rules(root, _log)
        except Exception as error:
            print(f"ERROR: Network rules validate could not run: {error}")
            print("RESULT: FAIL")
            return 1, _payload("export-all", False, [str(error)], s_warnings, dryRun=True, plannedOutputs=[])
        _report_rules("validate", rules)
        plan = headless.planned_outputs()
        print("Dry run: a full export would write these files:")
        for item in plan:
            print(f"  [{item['stage']}] {item['path']} ({item['condition']})")
        print("A real export also writes the source validation report.")
        print("Dry run: this command wrote nothing.")
        print("RESULT:", "PASS" if rules.valid else "FAIL")
        return (0 if rules.valid else 1), _payload(
            "export-all", rules.valid, s_errors + rules.errors, s_warnings + rules.warnings,
            dryRun=True, plannedOutputs=plan)
    try:
        outputs, entries = headless.export_content_files(root)
    except (FileNotFoundError, RuntimeError, ValueError) as error:
        print(f"ERROR: {error}")
        print("Export All stopped: content export failed; catalog was not regenerated.")
        print("RESULT: FAIL")
        return 1, _payload("export-all", False, [str(error)], [], dryRun=False, contentExported=False)
    for name, path in outputs.items():
        print(f"  {name}: {path}")
    try:
        result, out_path = headless.export_rules(root, _log, False)
    except Exception as error:
        print(f"ERROR: Network rules export could not run: {error}")
        print("Export All incomplete: content/PK3 may have updated; no full success.")
        print("RESULT: FAIL")
        return 1, _payload("export-all", False, [str(error)], [], dryRun=False, contentExported=True)
    _report_rules("export", result, out_path)
    if not result.valid:
        print("Export All incomplete: content/PK3 may have updated; no full success.")
        print("RESULT: FAIL")
        return 1, _payload("export-all", False, result.errors, result.warnings, dryRun=False, contentExported=True)
    print("Export All completed: content, PK3, rules, and ZScript catalog.")
    print("RESULT: PASS")
    return 0, _payload("export-all", True, [], result.warnings, dryRun=False, contentExported=True,
                       outputs={k: str(v) for k, v in outputs.items()})


def cmd_check_registry(root, args):
    problems = headless.check_registry()
    for problem in problems:
        print("PROBLEM:", problem)
    print("RESULT:", "FAIL" if problems else "PASS")
    return (1 if problems else 0), _payload("check-registry", not problems, problems, [])


def cmd_list_pages(root, args):
    pages = headless.list_pages()
    if not args.json:
        for page in pages:
            print(f"{page['group']} | {page['page_id']} | {page['label']} | {', '.join(page['tables'])}")
        print(f"Pages: {len(pages)}")
    return 0, _payload("list-pages", True, [], [], pages=pages)


def cmd_diff_summary(root, args):
    try:
        results = summarize_diff(root, args.against)
    except (RuntimeError, OSError) as error:
        print(f"ERROR: {error}")
        return 2, _payload("diff-summary", False, [str(error)], [], against=args.against)
    counts = {}
    for path, kind in sorted(results.items()):
        counts[kind] = counts.get(kind, 0) + 1
        print(f"  {kind:15s} {path}")
    summary = ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) or "no changes"
    print(f"Diff summary against {args.against}: {summary}")
    return 0, _payload("diff-summary", True, [], [], against=args.against, files=results, counts=counts)


def _stage_data(stage):
    return {"state": stage.state, "reason": stage.reason, "nextStep": stage.next_step}


def cmd_status(root, args):
    report = freshness.inspect_freshness(root)
    for label, stage in (("Department export", report.department),
                         ("ZScript catalog vs JSON", report.catalog)):
        print(f"{label}: {stage.state}")
        if stage.state != freshness.CURRENT:
            print(f"  {stage.reason} {stage.next_step}".rstrip())
    strict = bool(getattr(args, "strict", False))
    problems = list(report.warnings)
    failed = strict and not report.current
    if failed:
        verdict = "FAIL (stale, missing or unverified, --strict)"
    elif report.current:
        verdict = "PASS"
    else:
        verdict = "PASS (with warnings)"
    print("RESULT:", verdict)
    return (1 if failed else 0), _payload(
        "status", not failed, problems if failed else [], [] if failed else problems,
        current=report.current, strict=strict,
        department=_stage_data(report.department), catalog=_stage_data(report.catalog))


def cmd_check_catalog(root, args):
    try:
        current = zscript_catalog.is_current(root)
    except Exception as error:
        print(f"ERROR: ZScript catalog check could not run: {error}")
        print("RESULT: FAIL")
        return 1, _payload("check-catalog", False, [str(error)], [], current=False)
    print("RESULT: " + ("PASS (catalog current)" if current else "FAIL (catalog stale or missing)"))
    errors = [] if current else ["ZScript catalog is stale or missing."]
    return (0 if current else 1), _payload("check-catalog", current, errors, [], current=current)


class _Tee:
    """Write to the real stdout and keep a copy of the text."""

    def __init__(self, target):
        self.target = target
        self.parts = []

    def write(self, text):
        self.parts.append(text)
        return self.target.write(text)

    def flush(self):
        self.target.flush()

    def text(self):
        return "".join(self.parts)


_CLIPBOARD_SCRIPT = (
    "[Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false); "
    "$text = [Console]::In.ReadToEnd(); Set-Clipboard -Value $text"
)


def _copy_to_clipboard(text):
    if sys.platform != "win32":
        raise OSError("--clipboard is supported on Windows only.")
    completed = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _CLIPBOARD_SCRIPT],
        input=text.encode("utf-8"), capture_output=True)
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", "replace").strip()
        raise OSError(detail or f"PowerShell exited with code {completed.returncode}.")


def _deliver(text, args):
    """Send the command text to --out and --clipboard. Returns an error message or None."""
    if args.out is not None:
        try:
            with open(args.out, "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
        except OSError as error:
            return f"could not write {args.out}: {error}"
    if args.clipboard:
        try:
            _copy_to_clipboard(text)
        except OSError as error:
            return f"could not copy to the clipboard: {error}"
    return None


def cmd_test(root, args):
    tests_dir = Path(__file__).resolve().parent / "tests"
    suite = unittest.TestLoader().discover(str(tests_dir), pattern=args.pattern)
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=1).run(suite)
    print(stream.getvalue().rstrip())
    if result.testsRun == 0:
        message = f"No tests matched pattern {args.pattern}."
        print(message)
        print("RESULT: FAIL")
        return 1, _payload("test", False, [message], [], pattern=args.pattern,
                           testsRun=0, failed=0, errored=0, skipped=0)
    problems = [f"FAIL: {case.id()}" for case, _tb in result.failures]
    problems += [f"ERROR: {case.id()}" for case, _tb in result.errors]
    ok = result.wasSuccessful()
    print("RESULT:", "PASS" if ok else "FAIL")
    return (0 if ok else 1), _payload(
        "test", ok, problems, [], pattern=args.pattern, testsRun=result.testsRun,
        failed=len(result.failures), errored=len(result.errors), skipped=len(result.skipped))


COMMANDS = {
    "validate-all": cmd_validate_all,
    "export-all": cmd_export_all,
    "check-registry": cmd_check_registry,
    "list-pages": cmd_list_pages,
    "diff-summary": cmd_diff_summary,
    "status": cmd_status,
    "check-catalog": cmd_check_catalog,
    "test": cmd_test,
}


def build_parser():
    parser = argparse.ArgumentParser(
        prog="doda_workbench_cli",
        description="DoDA Content Workbench command-line interface.",
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=Path, default=None,
                        help="Path to the doda-core project root. Defaults to auto-detection.")
    common.add_argument("--json", action="store_true",
                        help="Print one JSON object to stdout; human text goes to stderr.")
    common.add_argument("--out", type=Path, default=None, metavar="FILE",
                        help="Also write the command output (the JSON with --json) to FILE as UTF-8.")
    common.add_argument("--clipboard", action="store_true",
                        help="Also copy the command output to the clipboard (Windows PowerShell).")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate-all", parents=[common],
                   help="Validate authored source, then every rules catalog.")
    export = sub.add_parser("export-all", parents=[common],
                            help="Export content, rebuild the pk3, export rules and the ZScript catalog.")
    export.add_argument("--dry-run", action="store_true",
                        help="Validate and list the files an export would write; write nothing.")
    sub.add_parser("check-registry", parents=[common],
                   help="Check page registry metadata against the validators.")
    sub.add_parser("list-pages", parents=[common], help="List the Workbench page registry.")
    diff = sub.add_parser("diff-summary", parents=[common],
                          help="Classify changes under generated/ and build/ against a git ref.")
    diff.add_argument("--against", default="HEAD", help="Git ref to compare with. Default HEAD.")
    status = sub.add_parser("status", parents=[common],
                            help="Report export and ZScript catalog freshness; writes nothing.")
    status.add_argument("--strict", action="store_true",
                        help="Exit 1 when any export is stale, missing or unverified.")
    sub.add_parser("check-catalog", parents=[common],
                   help="Check the generated ZScript catalog is current; writes nothing.")
    test = sub.add_parser("test", parents=[common],
                          help="Run the Workbench tests and print a summary.")
    test.add_argument("--pattern", default="test*.py",
                      help="Test file pattern to run. Default test*.py.")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        root = args.root.resolve() if args.root is not None else core.find_project_root(Path.cwd())
    except FileNotFoundError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    handler = COMMANDS[args.command]
    real_stdout = sys.stdout
    wants_copy = args.out is not None or args.clipboard
    text = ""
    if args.json:
        with contextlib.redirect_stdout(sys.stderr):
            code, payload = handler(root, args)
        payload["exitCode"] = code
        text = json.dumps(payload, indent=2) + chr(10)
        real_stdout.write(text)
    elif wants_copy:
        tee = _Tee(real_stdout)
        with contextlib.redirect_stdout(tee):
            code, _ = handler(root, args)
        text = tee.text()
    else:
        code, _ = handler(root, args)
    if wants_copy:
        problem = _deliver(text, args)
        if problem is not None:
            print(f"ERROR: {problem}", file=sys.stderr)
            return 2
    return code


if __name__ == "__main__":
    sys.exit(main())
