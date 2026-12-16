#!/usr/bin/env python3
r"""DoDA Content Workbench - vial catalog (authoring only, no runtime).
Seeded once from the DoDA-docs records per GDD-768. After seeding, the Workbench holds the working copy
(GDD-767). Vials follow the Cultist alchemy belt, not the mission tiers. The numeric drop range lives on
hostiles (GDD-709)."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import doda_network_rules as net

TOOL_VERSION = "0.1.0"
VIAL_ROLES_FILE = "vial_roles.csv"
ALCHEMY_VIALS_FILE = "alchemy_vials.csv"
ENUM_FILE = "enum_catalog.csv"
ENUM_COLUMNS = ["enum_group", "enum_value", "display_label", "description", "sort_order", "active"]
VIAL_ROLE_COLUMNS = ["vial_id", "display_name", "color", "description", "source_reference", "sort_order", "active"]
ALCHEMY_VIAL_COLUMNS = ["alchemy_vial_id", "cultist_class", "cultist_variant", "vial_id", "no_gameplay_vials",
                        "amount", "note", "source_reference", "sort_order", "active"]
COLOR_GROUP = "VIAL_COLOR"
CULTIST_GROUP = "CULTIST_CLASS"
ID_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
VARIANT_RE = re.compile(r"^[a-z]$")
RULES = {"vialsFollowCultistVariantsNotMissionTiers": True, "noGameplayVialsRowsAreExclusive": True,
         "numericDropRangeLivesOnHostiles": True}
OPEN_ITEMS = {
    "VIAL-OPEN-01": "The numeric vial drop range lives on hostiles (GDD-709) and is not built yet.",
    "VIAL-OPEN-02": "Variant rows were expanded once from the per-class docs records (GDD-768).",
}


def _camel(name):
    head, *rest = name.split("_")
    return head + "".join(part.capitalize() for part in rest)


def _enum_index(src):
    path = src / ENUM_FILE
    if not path.is_file():
        return None
    rows = net.read_table(path, ENUM_COLUMNS, "enum_catalog", net.Result()) or []
    index = {}
    for e in rows:
        if e["active"].strip().upper() == "TRUE":
            index.setdefault(e["enum_group"], set()).add(e["enum_value"])
    return index


def validate_vials(root, res):
    src = root / "data_authoring" / "source"
    enums = _enum_index(src)
    unchecked = set()

    def check_enum(ctx, column, value, group):
        if not value:
            return
        if enums is None:
            if column not in unchecked:
                unchecked.add(column)
                res.warnings.append(f"{column} values were not checked because enum_catalog.csv is not present")
            return
        if value not in enums.get(group, set()):
            res.errors.append(f"{ctx}: unknown {column} '{value}' (not an active {group} value in enum_catalog)")

    roles, role_active, seen, colors = [], {}, set(), {}
    for r in net.read_table(src / VIAL_ROLES_FILE, VIAL_ROLE_COLUMNS, "vial_roles", res) or []:
        ctx = f"[vial_roles] Line {r['_line']}"
        vid = r["vial_id"]
        if not vid or vid in seen:
            res.errors.append(f"{ctx}: blank or duplicate vial_id '{vid}'")
            continue
        seen.add(vid)
        if not ID_RE.match(vid):
            res.errors.append(f"{ctx}: vial_id '{vid}' must use upper-case letters, digits and underscores")
        if not r["display_name"]:
            res.errors.append(f"{ctx}: display_name is required")
        active = net._bool(r["active"], ctx, res)
        color = r["color"]
        if not color:
            res.errors.append(f"{ctx}: color is required")
        else:
            check_enum(ctx, "color", color, COLOR_GROUP)
            if color in colors:
                res.errors.append(f"{ctx}: color '{color}' is already used by role '{colors[color]}'")
            else:
                colors[color] = vid
        if not r["source_reference"]:
            res.errors.append(f"{ctx}: source_reference is required")
        role_active[vid] = active
        roles.append({"vialId": vid, "displayName": r["display_name"], "color": color or None,
                      "description": r["description"] or None, "sourceReference": r["source_reference"] or None,
                      "sortOrder": net._int(r["sort_order"], ctx, "sort_order", res), "active": active})

    assignments, seen_ids, seen_keys = [], set(), set()
    none_counts, real_keys = {}, set()
    for r in net.read_table(src / ALCHEMY_VIALS_FILE, ALCHEMY_VIAL_COLUMNS, "alchemy_vials", res) or []:
        ctx = f"[alchemy_vials] Line {r['_line']}"
        aid = r["alchemy_vial_id"]
        if not aid or aid in seen_ids:
            res.errors.append(f"{ctx}: blank or duplicate alchemy_vial_id '{aid}'")
            continue
        seen_ids.add(aid)
        if not ID_RE.match(aid):
            res.errors.append(f"{ctx}: alchemy_vial_id '{aid}' must use upper-case letters, digits and underscores")
        active = net._bool(r["active"], ctx, res)
        no_vials = net._bool(r["no_gameplay_vials"], ctx, res)
        cclass, cvariant, vid = r["cultist_class"], r["cultist_variant"], r["vial_id"]
        if not cclass:
            res.errors.append(f"{ctx}: cultist_class is required")
        check_enum(ctx, "cultist_class", cclass, CULTIST_GROUP)
        if cvariant and not VARIANT_RE.match(cvariant):
            res.errors.append(f"{ctx}: cultist_variant must be a single lowercase letter")
        if no_vials:
            if vid:
                res.errors.append(f"{ctx}: a no-vials row must have a blank vial_id")
            if not r["note"]:
                res.errors.append(f"{ctx}: a no-vials row requires a note")
            if r["amount"]:
                res.errors.append(f"{ctx}: a no-vials row must have a blank amount")
            none_counts[(cclass, cvariant)] = none_counts.get((cclass, cvariant), 0) + 1
        else:
            if not vid:
                res.errors.append(f"{ctx}: vial_id is required unless no_gameplay_vials is true")
            elif vid not in role_active:
                res.errors.append(f"{ctx}: unknown vial_id '{vid}'")
            elif active and not role_active[vid]:
                res.errors.append(f"{ctx}: active alchemy vial uses inactive role '{vid}'")
            if not r["amount"]:
                res.errors.append(f"{ctx}: amount is required")
            key = (cclass, cvariant, vid)
            if key in seen_keys:
                res.errors.append(f"{ctx}: duplicate cultist_class, cultist_variant and vial_id '{cclass}' '{cvariant}' '{vid}'")
            seen_keys.add(key)
            real_keys.add((cclass, cvariant))
        if not r["source_reference"]:
            res.errors.append(f"{ctx}: source_reference is required")
        assignments.append({"alchemyVialId": aid, "cultistClass": cclass or None, "cultistVariant": cvariant or None,
                            "vialId": vid or None, "noGameplayVials": no_vials, "amount": r["amount"] or None,
                            "note": r["note"] or None, "sourceReference": r["source_reference"] or None,
                            "sortOrder": net._int(r["sort_order"], ctx, "sort_order", res), "active": active})
    for key, count in none_counts.items():
        if count > 1:
            res.errors.append(f"[alchemy_vials] {key[0]} '{key[1]}' has {count} no-vials rows; only one is allowed")
        if key in real_keys:
            res.errors.append(f"[alchemy_vials] {key[0]} '{key[1]}' has both a no-vials row and vial rows")
    return {"vialRoles": sorted(roles, key=lambda x: (x["sortOrder"] or 0, x["vialId"])),
            "alchemyVials": sorted(assignments, key=lambda x: (x["sortOrder"] or 0, x["alchemyVialId"]))}


def export(root):
    res = net.Result()
    data = validate_vials(root, res)
    if not res.valid:
        return res, None
    out = root / "generated" / "data" / "vial_catalog.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema": "doda.vial_catalog", "toolVersion": TOOL_VERSION,
               "generatedAtUtc": datetime.now(timezone.utc).isoformat(), **data,
               "rules": RULES, "openItems": OPEN_ITEMS, "runtimeImplemented": False}
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out)
    return res, out


def main(argv=None):
    p = argparse.ArgumentParser(description="DoDA vial catalog: validate or export.")
    p.add_argument("command", choices=["validate", "export"])
    p.add_argument("--root", type=Path, default=None)
    a = p.parse_args(argv)
    root = a.root.resolve() if a.root else net.find_project_root(Path(__file__).parent)
    out = None
    if a.command == "validate":
        res = net.Result()
        validate_vials(root, res)
    else:
        res, out = export(root)
    for w in res.warnings:
        print("WARNING:", w)
    for e in res.errors:
        print("ERROR:", e)
    print("Rows:", res.stats)
    if out:
        print("Exported:", out, "sha256", hashlib.sha256(out.read_bytes()).hexdigest())
    print("RESULT:", "PASS" if res.valid else "FAIL")
    return 0 if res.valid else 1


if __name__ == "__main__":
    sys.exit(main())
