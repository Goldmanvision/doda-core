"""ROSE evidence vase types and rules; definitions only, no scene links or runtime pickup."""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
import doda_network_rules as net
import doda_evidence_instance_rules as evidence_rules

VASE_TYPES_FILE = "vase_types.csv"
VASE_COLUMNS = ["vase_type_id", "display_name", "description", "sort_order", "active"]
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = "2026-12-12.1"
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


def read_evidence_flags(root):
    root = Path(root)
    rows = net.read_table(
        root / "data_authoring/source" / evidence_rules.INSTANCES_FILE,
        evidence_rules.COLUMNS, "evidence_type_instances", net.Result(),
    )
    return {
        row["evidence_instance_id"]: {
            "isRose": row["is_rose"].strip().lower() == "true",
            "active": row["active"].strip().lower() in ("true", "1", "yes"),
        }
        for row in rows or []
    }


def validate_evidence_vase_rules(root, result, vase_types):
    root = Path(root)
    evidence = read_evidence_flags(root)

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


def export(root):
    root = Path(root)
    result = net.Result()
    data = validate_rose_vase_rules(root, result)
    if not result.valid:
        return result, None
    evidence = read_evidence_flags(root)
    active_vases = {
        item["vaseTypeId"] for item in data["vaseTypes"] if item["active"]
    }
    rose = sorted(eid for eid, info in evidence.items() if info["isRose"])
    allowed = {
        eid: sorted(
            item["vaseTypeId"] for item in data["rules"]
            if item["evidenceInstanceId"] == eid and item["active"]
            and item["vaseTypeId"] in active_vases
        )
        for eid in rose
    }
    path = root / "generated/data/rose_vase_rules.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "doda.rose_vase_rules",
        "contractVersion": CONTRACT_VERSION,
        "toolVersion": TOOL_VERSION,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "runtimeImplemented": False,
        "vaseTypes": data["vaseTypes"],
        "roseEvidence": [
            {"evidenceInstanceId": eid, "active": evidence[eid]["active"]}
            for eid in rose
        ],
        "evidenceVaseRules": data["rules"],
        "allowedVaseTypesByEvidence": allowed,
        "rules": {
            "roseFlagLivesOnEvidenceTypeInstances": True,
            "allowedVaseTypesComeFromActiveRulesOnly": True,
            "inactiveVaseTypesAreNeverAllowed": True,
            "definitionsCreateNoScenePlacement": True,
            "sceneLinksImplemented": False,
            "runtimePickupImplemented": False,
        },
        "openItems": {
            "ROSE-01": "Scene links and runtime placement, selection and pickup of vases.",
            "ROSE-02": "Player-facing handling of an active ROSE evidence instance with no allowed vase type; validation currently warns.",
        },
    }
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
    return result, path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "export"))
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args(argv)
    path = None
    if args.command == "export":
        result, path = export(args.root)
    else:
        result = net.Result()
        validate_rose_vase_rules(args.root, result)
    for message in result.warnings:
        print("WARNING:", message)
    for message in result.errors:
        print("ERROR:", message)
    if path:
        print("Exported:", path)
    print("RESULT:", "PASS" if result.valid else "FAIL")
    return 0 if result.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())