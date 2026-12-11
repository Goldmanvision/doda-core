#!/usr/bin/env python3
r"""DoDA Content Workbench - hostile catalog (authoring only, no runtime).
Hostiles share the player's weapon catalog (TERR-09). Tier matches mission tiers, except hostiles
used only in authored mission areas. No balance values are authored here, apart from the optional
vial_drop_min and vial_drop_max total range (GDD-709, GDD-768)."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import doda_network_rules as net
import doda_territory_rules as terr
import doda_weapon_rules as wpn

TOOL_VERSION = "0.2.0"
HOSTILES_FILE = "hostiles.csv"
HOSTILE_COLUMNS = ["hostile_id", "display_name", "engine_class", "weapon_id", "tier_id", "cultist_class", "cultist_variant", "vial_drop_min", "vial_drop_max", "authored_only",
                   "placeholder", "source_reference", "description", "sort_order", "active"]
CLASS_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
VARIANT_RE = re.compile(r"^[a-z]$")
COUNT_RE = re.compile(r"^[0-9]+$")
ENUM_FILE = "enum_catalog.csv"
ENUM_COLUMNS = ["enum_group", "enum_value", "display_label", "description", "sort_order", "active"]
CULTIST_GROUP = "CULTIST_CLASS"
RULES = {"sharedWeaponCatalog": True, "tierMatchesMissionTiers": True, "cultistClassSeparateFromMissionTier": True,
         "authoredMissionAreasMayIgnoreTier": True, "agentsAndPlayerShareWeapons": True}
OPEN_ITEMS = {
    "HOST-OPEN-01": "Engine class names for each hostile.",
    "HOST-OPEN-02": "Hit points, damage and other balance values.",
    "HOST-OPEN-03": "Tier assignments, once mission tiers exist.",
    "HOST-OPEN-04": "Human hostiles other than the Cultists, if any. The Freedoom placeholders were removed (GDD-758).",
    "HOST-OPEN-05": "How hostile count and tier weight the mission dice.",
    "HOST-OPEN-06": "How weapons and spells attach to the Cultist rows, and when the rows are activated (GDD-746, GDD-757).",
}


def _ids(src, name, cols, key, label):
    scratch = net.Result()
    rows = net.read_table(src / name, cols, label, scratch) or []
    return {r[key]: r for r in rows}


def validate_hostiles(root, res):
    src = root / "data_authoring" / "source"
    weapons = _ids(src, wpn.WEAPONS_FILE, wpn.WEAPON_COLUMNS, "weapon_id", "weapons")
    tiers = _ids(src, terr.TIERS_FILE, terr.TIER_COLUMNS, "tier_id", "mission_tiers")
    cultist_classes = None
    enum_path = src / ENUM_FILE
    if enum_path.is_file():
        enum_rows = net.read_table(enum_path, ENUM_COLUMNS, "enum_catalog", net.Result()) or []
        cultist_classes = {e["enum_value"] for e in enum_rows
                           if e["enum_group"] == CULTIST_GROUP and e["active"].upper() == "TRUE"}
    seen_variants = set()
    rows = net.read_table(src / HOSTILES_FILE, HOSTILE_COLUMNS, "hostiles", res) or []
    seen, classes, items = set(), set(), []
    for r in rows:
        ctx = f"[hostiles] Line {r['_line']}"
        hid = r["hostile_id"]
        if not hid or hid in seen:
            res.errors.append(f"{ctx}: blank or duplicate hostile_id '{hid}'")
            continue
        seen.add(hid)
        if not r["display_name"]:
            res.errors.append(f"{ctx}: display_name is required")
        active = net._bool(r["active"], ctx, res)
        authored = net._bool(r["authored_only"], ctx, res)
        placeholder = net._bool(r["placeholder"], ctx, res)
        ec = r["engine_class"]
        if ec:
            if not CLASS_RE.match(ec):
                res.errors.append(f"{ctx}: engine_class must be a class name (letters, digits and underscore)")
            elif ec.casefold() in classes:
                res.errors.append(f"{ctx}: duplicate engine_class '{ec}'")
            classes.add(ec.casefold())
        elif active:
            res.warnings.append(f"{ctx}: active hostile '{hid}' has no engine_class yet")
        wid = r["weapon_id"]
        if wid:
            weapon = weapons.get(wid)
            if weapon is None:
                res.errors.append(f"{ctx}: unknown weapon_id '{wid}'")
            elif active and weapon["active"].strip().lower() != "true":
                res.errors.append(f"{ctx}: active hostile uses inactive weapon '{wid}'")
        tid = r["tier_id"]
        if tid:
            if authored:
                res.errors.append(f"{ctx}: an authored_only hostile must not have a tier_id")
            elif tid not in tiers:
                res.errors.append(f"{ctx}: unknown tier_id '{tid}'")
        elif active and not authored:
            res.warnings.append(f"{ctx}: active hostile '{hid}' has no tier_id yet")
        cclass = r["cultist_class"]
        cvariant = r["cultist_variant"]
        if cvariant and not cclass:
            res.errors.append(f"{ctx}: cultist_variant requires a cultist_class")
        if cvariant and not VARIANT_RE.match(cvariant):
            res.errors.append(f"{ctx}: cultist_variant must be a single lowercase letter")
        if cclass:
            if cultist_classes is None:
                res.warnings.append(f"{ctx}: cultist_class '{cclass}' was not checked because enum_catalog.csv is not present")
            elif cclass not in cultist_classes:
                res.errors.append(f"{ctx}: unknown cultist_class '{cclass}' (not an active {CULTIST_GROUP} value in enum_catalog)")
            pair = (cclass, cvariant)
            if pair in seen_variants:
                res.errors.append(f"{ctx}: duplicate cultist_class and cultist_variant '{cclass}' '{cvariant}'")
            seen_variants.add(pair)
        vmin_raw = r["vial_drop_min"].strip()
        vmax_raw = r["vial_drop_max"].strip()
        vmin = vmax = None
        if bool(vmin_raw) != bool(vmax_raw):
            res.errors.append(f"{ctx}: vial_drop_min and vial_drop_max must both be set or both be blank")
        elif vmin_raw:
            if not COUNT_RE.match(vmin_raw) or not COUNT_RE.match(vmax_raw):
                res.errors.append(f"{ctx}: vial_drop_min and vial_drop_max must be whole numbers, 0 or more")
            else:
                vmin, vmax = int(vmin_raw), int(vmax_raw)
                if vmax < vmin:
                    res.errors.append(f"{ctx}: vial_drop_max must be at least vial_drop_min")
        items.append({"hostileId": hid, "displayName": r["display_name"], "engineClass": ec or None,
                      "weaponId": wid or None, "tierId": tid or None, "cultistClass": cclass or None, "cultistVariant": cvariant or None, "vialDropMin": vmin, "vialDropMax": vmax, "authoredOnly": authored,
                      "placeholder": placeholder, "sourceReference": r["source_reference"] or None,
                      "description": r["description"],
                      "sortOrder": net._int(r["sort_order"], ctx, "sort_order", res), "active": active})
    return {"hostiles": sorted(items, key=lambda x: (x["sortOrder"] or 0, x["hostileId"]))}


def export(root):
    res = net.Result()
    data = validate_hostiles(root, res)
    if not res.valid:
        return res, None
    out = root / "generated" / "data" / "hostile_catalog.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema": "doda.hostile_catalog", "toolVersion": TOOL_VERSION,
               "generatedAtUtc": datetime.now(timezone.utc).isoformat(), **data,
               "rules": RULES, "openItems": OPEN_ITEMS, "runtimeImplemented": False}
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out)
    return res, out


def main(argv=None):
    p = argparse.ArgumentParser(description="DoDA hostile catalog: validate or export.")
    p.add_argument("command", choices=["validate", "export"])
    p.add_argument("--root", type=Path, default=None)
    a = p.parse_args(argv)
    root = a.root.resolve() if a.root else net.find_project_root(Path(__file__).parent)
    out = None
    if a.command == "validate":
        res = net.Result()
        validate_hostiles(root, res)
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