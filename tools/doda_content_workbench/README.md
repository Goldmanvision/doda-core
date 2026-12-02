# DoDA Content Workbench

This folder contains the CLI-first content authoring, validation, export, and
eventual desktop GUI tooling for DoDA.

## Source-of-truth policy

- `data_authoring/source/` contains editable CSV source data.
- `data_authoring/schemas/` contains schemas and controlled-value definitions.
- `generated/` contains rebuildable machine-generated outputs.
- `build/` contains generated PK3 artifacts.
- Do not manually edit `generated/` or `build/` outputs.

## Initial commands

Activate the environment:

```powershell
& .\tools\doda_content_workbench\.venv\Scripts\Activate.ps1
```

Run the future command-line tool:

```powershell
python -m doda_workbench --help
```

## Command line

`doda_workbench_cli.py` runs the same validation and export logic as the GUI without opening it. The shared code is in `doda_headless.py`, which imports no tkinter. Run these from this folder; add `--root <path>` to name the project and `--json` for one JSON object on stdout.

    python doda_workbench_cli.py validate-all
    python doda_workbench_cli.py export-all --dry-run
    python doda_workbench_cli.py export-all
    python doda_workbench_cli.py check-registry
    python doda_workbench_cli.py list-pages
    python doda_workbench_cli.py diff-summary --against HEAD

- `validate-all` validates the authored source and then every rules catalog. It stops if the source is invalid.
- `export-all` exports the content, rebuilds the pk3, then runs the rules and catalog exports and regenerates the ZScript catalog, the same as the GUI's Export All.
- `export-all --dry-run` validates and lists the files an export would write. It writes nothing.
- `diff-summary` classifies changes under `generated/` and `build/` as noise-only (timestamp and path fields), content changes, new or deleted files, or unclassified. It does not change export output.
- Exit code 0 means pass, 1 means failure and 2 means the project root or git could not be used.

## Running the tests

From this folder:

    python -B -m unittest discover -s tests -p "test_*.py"

The suite runs without a display and without Unity. It passed on Python 3.14.6 before the command-line interface was added and after the GUI wrapper change.
