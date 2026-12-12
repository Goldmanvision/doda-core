"""ROSE evidence vase types and rules; definitions only, no scene links or runtime pickup."""
import argparse
import re
from pathlib import Path
import doda_network_rules as net
import doda_evidence_instance_rules as evidence_rules

VASE_TYPES_FILE = "vase_types.csv"
VASE_COLUMNS = ["vase_type_id", "display_name", "description", "sort_order", "active"]
TOOL_VERSION = "0.1.0"
RULES_FILE = "evidence_vase_rules.csv"
RULE_COLUMNS = ["evidence_instance_id", "vase_type_id", "active", "notes"]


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


def validate_evidence_vase_rules(root, result, vase_types):
    root = Path(root)
    scratch = net.Result()
    evidence_rows = net.read_table(
        root / "data_authoring/source" / evidence_rules.INSTANCES_FILE,
        evidence_rules.COLUMNS, "evidence_type_instances", scratch,
    )
    evidence = {
        row["evidence_instance_id"]: {
            "isRose": row["is_rose"].strip().lower() == "true",
            "active": row["active"].strip().lower() in ("true", "1", "yes"),
        }
        for row in evidence_rows or []
    }
    vases = {item["vaseTypeId"]: item for item in vase_types}
    rows = net.read_table(
        root / "data_authoring/source" / RULES_FILE,
        RULE_COLUMNS, "evidence_vase_rules", result,
    )
    items, seen = [], set()
    for row in rows or []:
        ctx = "[evidence_vase_rules] Line " + str(row.get("_line", "?"))
        eid, vid = row["evidence_instance_id"], row["vase_type_id"]
        if (eid, vid) in seen:
            result.errors.append(ctx + ": duplicate rule " + eid + " / " + vid)
        seen.add((eid, vid))
        active = net._bool(row["active"], ctx, result)
        instance = evidence.get(eid)
        if instance is None:
            result.errors.append(ctx + ": unknown evidence_instance_id " + eid)
        elif not instance["isRose"]:
            result.errors.append(ctx + ": evidence instance is not a ROSE: " + eid)
        vase = vases.get(vid)
        if vase is None:
            result.errors.append(ctx + ": unknown vase_type_id " + vid)
        elif active and not vase["active"]:
            result.errors.append(
                ctx + ": active rule references inactive vase type " + vid
            )
        items.append({
            "evidenceInstanceId": eid, "vaseTypeId": vid,
            "active": active, "notes": row["notes"],
        })
    covered = {
        item["evidenceInstanceId"] for item in items
        if item["active"] and vases.get(item["vaseTypeId"], {}).get("active")
    }
    for eid in sorted(evidence):
        info = evidence[eid]
        if info["isRose"] and info["active"] and eid not in covered:
            result.warnings.append(
                "[evidence_vase_rules] Active ROSE evidence has no active "
                "allowed vase type: " + eid
            )
    return sorted(
        items, key=lambda item: (item["evidenceInstanceId"], item["vaseTypeId"])
    )


def validate_rose_vase_rules(root, result):
    vase_types = validate_vase_types(root, result)
    rules = validate_evidence_vase_rules(root, result, vase_types)
    return {"vaseTypes": vase_types, "rules": rules}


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