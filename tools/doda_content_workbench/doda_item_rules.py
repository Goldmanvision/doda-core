"""DoDA items and gear: authoring definitions only, no runtime (Ticket 24, GDD-946, GDD-947, GDD-981)."""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import doda_evidence_instance_rules as evidence_rules
import doda_network_rules as net
import doda_weapon_rules as weapon_rules

ITEMS_FILE = "items.csv"
ITEM_COLUMNS = [
    "item_id", "display_name", "description", "footprint_cells", "can_rotate",
    "stack_limit", "worn_category", "belt_subcategory", "capacity_cells",
    "typed_slots", "weapon_id", "sort_order", "active", "weight_kg", "rose_evidence_id",
]
ENUM_FILE = "enum_catalog.csv"
ENUM_COLUMNS = ["enum_group", "enum_value", "display_label", "description", "sort_order", "active"]
WORN_GROUP = "WORN_CATEGORY"
BELT_GROUP = "BELT_SUBCATEGORY"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = "2026-12-19.1"
ID_RE = re.compile(r"[A-Z][A-Z0-9_]*")
CELL_RE = re.compile(r"(\d+),(\d+)")
SLOT_RE = re.compile(r"([A-Z][A-Z0-9_]*):([1-9][0-9]*)")
TRUE_VALUES = ("true", "1", "yes")
RULES = {
    "footprintCellsAreOneEdgeConnectedShape": True,
    "stackLimitIsAtLeastOne": True,
    "wornCategoryAndBeltSubcategoryComeFromEnumCatalog": True,
    "heldOnlyWeaponsHaveNoItemRow": True,
    "noWeightLimit": True,
    "itemWeightIsKilogramsAndInformationOnly": True,
    "runtimeInventoryImplemented": False,
}
OPEN_ITEMS = {
    "ITEM-OPEN-01": "Final footprint and slot values, and the base capacity with nothing worn (GDD-949).",
    "ITEM-OPEN-02": "The typed_slots text format (TYPE:count; ...) is a proposal and is not confirmed against GDD-947.",
    "ITEM-OPEN-03": "The final lists of worn categories and belt sub-categories; the enum values are placeholders.",
    "ITEM-OPEN-04": "Which weapon rows stay in the weapons catalog and the .38 revolver row (GDD-982).",
}


def _truthy(value):
    return value.strip().lower() in TRUE_VALUES


def _enum_values(root, group):
    rows = net.read_table(
        root / "data_authoring" / "source" / ENUM_FILE, ENUM_COLUMNS, "enum_catalog", net.Result()
    ) or []
    return {r["enum_value"] for r in rows if r["enum_group"] == group and _truthy(r["active"])}


def _weapon_index(root):
    rows = net.read_table(
        root / "data_authoring" / "source" / weapon_rules.WEAPONS_FILE,
        weapon_rules.WEAPON_COLUMNS, "weapons", net.Result()
    ) or []
    return {
        r["weapon_id"]: {"carry": r["carry_mode"].upper(), "active": _truthy(r["active"])}
        for r in rows
    }


def _evidence_index(root):
    rows = net.read_table(
        root / "data_authoring" / "source" / evidence_rules.INSTANCES_FILE,
        evidence_rules.COLUMNS, "evidence_type_instances", net.Result()
    ) or []
    return {
        r["evidence_instance_id"]: {
            "rose": r["is_rose"].strip().lower() == "true",
            "active": _truthy(r["active"]),
        }
        for r in rows
    }


def _connected(cells):
    remaining = set(cells)
    seen = {cells[0]}
    stack = [cells[0]]
    while stack:
        x, y = stack.pop()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n in remaining and n not in seen:
                seen.add(n)
                stack.append(n)
    return len(seen) == len(remaining)


def _parse_footprint(raw, ctx, result):
    tokens = [t.strip() for t in raw.split(";") if t.strip()]
    if not tokens:
        result.errors.append(ctx + ": footprint_cells is required")
        return None
    cells = []
    for token in tokens:
        m = CELL_RE.fullmatch(token)
        if not m:
            result.errors.append(ctx + ": footprint_cells has a bad cell '" + token + "' (use x,y;x,y)")
            return None
        cells.append((int(m.group(1)), int(m.group(2))))
    if len(set(cells)) != len(cells):
        result.errors.append(ctx + ": footprint_cells repeats a cell")
        return None
    if not _connected(cells):
        result.errors.append(ctx + ": footprint_cells must touch edge to edge as one shape")
        return None
    min_x = min(c[0] for c in cells)
    min_y = min(c[1] for c in cells)
    return sorted((c[0] - min_x, c[1] - min_y) for c in cells)


def _parse_slots(raw, ctx, result):
    slots = []
    for token in [t.strip() for t in raw.split(";") if t.strip()]:
        m = SLOT_RE.fullmatch(token)
        if not m:
            result.errors.append(ctx + ": typed_slots has a bad entry '" + token + "' (use TYPE:count;TYPE:count)")
            continue
        slots.append({"slotType": m.group(1), "count": int(m.group(2))})
    return slots


def _parse_weight(raw, ctx, result):
    text = raw.strip()
    if not re.fullmatch(r"[0-9]+(\.[0-9]+)?", text):
        result.errors.append(ctx + ": weight_kg must be a nonnegative decimal number of kilograms, got '" + raw + "'")
        return None
    return float(text)


def validate_items(root, result):
    root = Path(root)
    rows = net.read_table(root / "data_authoring" / "source" / ITEMS_FILE, ITEM_COLUMNS, "items", result)
    worn = _enum_values(root, WORN_GROUP)
    belt = _enum_values(root, BELT_GROUP)
    weapons = _weapon_index(root)
    evidence = _evidence_index(root)
    rose_owner = {}
    items, seen = [], set()
    for row in rows or []:
        ctx = "[items] Line " + str(row.get("_line", "?"))
        iid = row["item_id"]
        if not ID_RE.fullmatch(iid) or iid in seen:
            result.errors.append(ctx + ": invalid or duplicate item_id " + iid)
        seen.add(iid)
        if not row["display_name"]:
            result.errors.append(ctx + ": display_name is required")
        cells = _parse_footprint(row["footprint_cells"], ctx, result)
        rotate = net._bool(row["can_rotate"], ctx, result)
        stack = net._int(row["stack_limit"], ctx, "stack_limit", result)
        if stack is not None and stack < 1:
            result.errors.append(ctx + ": stack_limit must be at least 1")
        wc = row["worn_category"]
        if wc and wc not in worn:
            result.errors.append(ctx + ": worn_category '" + wc + "' is not an active WORN_CATEGORY value in enum_catalog.csv")
        bs = row["belt_subcategory"]
        if bs and bs not in belt:
            result.errors.append(ctx + ": belt_subcategory '" + bs + "' is not an active BELT_SUBCATEGORY value in enum_catalog.csv")
        raw_capacity = row["capacity_cells"]
        capacity = 0 if raw_capacity == "" else net._int(raw_capacity, ctx, "capacity_cells", result)
        if capacity is not None and capacity < 0:
            result.errors.append(ctx + ": capacity_cells must be zero or more")
        slots = _parse_slots(row["typed_slots"], ctx, result)
        active = net._bool(row["active"], ctx, result)
        weight = _parse_weight(row["weight_kg"], ctx, result)
        rose_id = row["rose_evidence_id"]
        if rose_id:
            info = evidence.get(rose_id)
            if info is None:
                result.errors.append(ctx + ": rose_evidence_id " + rose_id + " is not an evidence_instance_id in evidence_type_instances.csv")
            elif not info["rose"]:
                result.errors.append(ctx + ": rose_evidence_id " + rose_id + " is not a ROSE evidence type (is_rose is false)")
            elif active:
                if rose_id in rose_owner:
                    result.errors.append(ctx + ": rose_evidence_id " + rose_id + " is already used by active item " + rose_owner[rose_id])
                else:
                    rose_owner[rose_id] = iid
        wid = row["weapon_id"]
        if wid:
            weapon = weapons.get(wid)
            if weapon is None:
                result.errors.append(ctx + ": unknown weapon_id " + wid)
            elif weapon["carry"] == "HELD_ONLY":
                result.errors.append(ctx + ": weapon_id " + wid + " is HELD_ONLY and cannot have an inventory item row (GDD-749)")
            elif active and not weapon["active"]:
                result.warnings.append(ctx + ": active item references inactive weapon " + wid)
        order = net._int(row["sort_order"], ctx, "sort_order", result)
        if order is not None and order < 0:
            result.errors.append(ctx + ": sort_order must be nonnegative")
        items.append({
            "itemId": iid, "displayName": row["display_name"], "description": row["description"],
            "footprintCells": [{"x": c[0], "y": c[1]} for c in cells] if cells else None,
            "footprintWidth": (max(c[0] for c in cells) + 1) if cells else None,
            "footprintHeight": (max(c[1] for c in cells) + 1) if cells else None,
            "canRotate": rotate, "stackLimit": stack,
            "wornCategory": wc or None, "beltSubcategory": bs or None,
            "capacityCells": capacity, "typedSlots": slots, "weaponId": wid or None,
            "sortOrder": order, "active": active,
            "weightKg": weight, "roseEvidenceId": rose_id or None,
        })
    for eid in sorted(evidence):
        if evidence[eid]["rose"] and evidence[eid]["active"] and eid not in rose_owner:
            result.warnings.append("[items] ROSE evidence type " + eid + " has no active item row (set rose_evidence_id on an item)")
    return {"items": sorted(items, key=lambda i: (i["sortOrder"] or 0, i["itemId"]))}


def export(root):
    root = Path(root)
    result = net.Result()
    data = validate_items(root, result)
    if not result.valid:
        return result, None
    path = root / "generated" / "data" / "item_catalog.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "doda.item_catalog",
        "contractVersion": CONTRACT_VERSION,
        "toolVersion": TOOL_VERSION,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "runtimeImplemented": False,
        "items": data["items"],
        "rules": RULES,
        "openItems": OPEN_ITEMS,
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
        validate_items(args.root, result)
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