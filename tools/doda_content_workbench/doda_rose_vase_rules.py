"""ROSE evidence vase types and rules; definitions only, no scene links or runtime pickup."""
import argparse
import re
from pathlib import Path
import doda_network_rules as net

VASE_TYPES_FILE = "vase_types.csv"
VASE_COLUMNS = ["vase_type_id", "display_name", "description", "sort_order", "active"]
TOOL_VERSION = "0.1.0"


def validate_vase_types(root, result):
    root = Path(root)
    rows = net.read_table(
        root / "data_authoring/source" / VASE_TYPES_FILE,
        VASE_COLUMNS, "vase_types", result,
    )
    items, seen = [], set()
    for row in rows or []:
        ctx = "[vase_types] Line " + str(row.get("_line", "?"))
        vid = row["vase_type_id"]
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", vid) or vid in seen:
            result.errors.append(ctx + ": invalid or duplicate vase_type_id " + vid)
        seen.add(vid)
        for name in ("display_name", "description"):
            if not row[name]:
                result.errors.append(ctx + ": " + name + " is required")
        order = net._int(row["sort_order"], ctx, "sort_order", result)
        if order is not None and order < 0:
            result.errors.append(ctx + ": sort_order must be nonnegative")
        active = net._bool(row["active"], ctx, result)
        items.append({
            "vaseTypeId": vid, "displayName": row["display_name"],
            "description": row["description"], "sortOrder": order,
            "active": active,
        })
    return sorted(
        items, key=lambda item: (item["sortOrder"] or 0, item["vaseTypeId"])
    )


def validate_rose_vase_rules(root, result):
    return {"vaseTypes": validate_vase_types(root, result)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate",))
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args(argv)
    result = net.Result()
    validate_rose_vase_rules(args.root, result)
    for message in result.warnings:
        print("WARNING:", message)
    for message in result.errors:
        print("ERROR:", message)
    print("RESULT:", "PASS" if result.valid else "FAIL")
    return 0 if result.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())