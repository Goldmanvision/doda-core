#!/usr/bin/env python3
r"""DoDA Content Workbench - spell catalog (authoring only, no runtime).
Seeded once from the DoDA-docs records per GDD-755. The docs records are reviewed reference material, not
the official source of truth (GDD-762), and no sync design is approved. Numbers are placeholders for the
Unity Engine work (GDD-743)."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import doda_network_rules as net

TOOL_VERSION = "0.1.0"
SPELLS_FILE = "spells.csv"
TIER_SPELLS_FILE = "tier_spells.csv"
ENUM_FILE = "enum_catalog.csv"
ENUM_COLUMNS = ["enum_group", "enum_value", "display_label", "description", "sort_order", "active"]
NUMBER_COLUMNS = ["projectile_speed", "area_radius", "effect_duration", "explosive_impulse",
                  "animation_time", "mana_per_cast", "mana_per_second"]
REQUIRED_WHEN_SET = ["animation_time", "mana_per_cast"]
SPELL_COLUMNS = (["spell_id", "display_name", "icon", "description", "delivery", "effect", "damage_type",
                  "damage_rating", "range_rating", "mana_rating", "projectile_drop_rating", "rating_note"]
                 + NUMBER_COLUMNS + ["number_status", "typing_basis", "source_reference", "sort_order", "active"])
TIER_SPELL_COLUMNS = ["tier_spell_id", "cultist_class", "cultist_variant", "spell_id", "caption", "note",
                      "source_reference", "sort_order", "active"]
STATUS_VALUES = ("PLACEHOLDER", "SET")
ENUM_GROUPS = {"delivery": "SPELL_DELIVERY", "effect": "SPELL_EFFECT", "damage_type": "SPELL_DAMAGE_TYPE",
               "damage_rating": "SPELL_MAGNITUDE", "mana_rating": "SPELL_MAGNITUDE",
               "projectile_drop_rating": "SPELL_MAGNITUDE", "range_rating": "SPELL_RANGE"}
CULTIST_GROUP = "CULTIST_CLASS"
ID_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
VARIANT_RE = re.compile(r"^[a-z]$")
RULES = {"numbersArePlaceholdersUntilTuned": True, "spellsHaveNoCooldowns": True,
         "cultistClassSeparateFromMissionTier": True}
OPEN_ITEMS = {
    "SPELL-OPEN-01": "Spell numbers are tuned in the Unity Engine work (GDD-743).",
    "SPELL-OPEN-02": "Delivery, effect and damage type values the owner did not state are assistant proposals.",
    "SPELL-OPEN-03": "Necrotic bolt is not recorded and the Poison damage type has no spell yet.",
}


def _camel(name):
    head, *rest = name.split("_")
    return head + "".join(part.capitalize() for part in rest)


def _number(value, ctx, column, res):
    text = value.strip()
    if not text:
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        res.errors.append(f"{ctx}: {column} must be a number")
        return None
    if not number.is_finite() or number < 0:
        res.errors.append(f"{ctx}: {column} must be a non-negative number")
        return None
    return float(number)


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


def validate_spells(root, res):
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

    spells, active_by_id, seen = [], {}, set()
    for r in net.read_table(src / SPELLS_FILE, SPELL_COLUMNS, "spells", res) or []:
        ctx = f"[spells] Line {r['_line']}"
        sid = r["spell_id"]
        if not sid or sid in seen:
            res.errors.append(f"{ctx}: blank or duplicate spell_id '{sid}'")
            continue
        seen.add(sid)
        if not ID_RE.match(sid):
            res.errors.append(f"{ctx}: spell_id '{sid}' must use upper-case letters, digits and underscores")
        if not r["display_name"]:
            res.errors.append(f"{ctx}: display_name is required")
        active = net._bool(r["active"], ctx, res)
        for column in ("delivery", "effect"):
            if not r[column]:
                res.errors.append(f"{ctx}: {column} is required")
        for column, group in ENUM_GROUPS.items():
            check_enum(ctx, column, r[column], group)
        numbers = {c: _number(r[c], ctx, c, res) for c in NUMBER_COLUMNS}
        status = r["number_status"]
        if status not in STATUS_VALUES:
            res.errors.append(f"{ctx}: number_status must be one of {', '.join(STATUS_VALUES)}")
        elif status == "SET":
            for column in REQUIRED_WHEN_SET:
                if numbers[column] is None:
                    res.errors.append(f"{ctx}: number_status SET requires {column}")
        elif active:
            res.warnings.append(f"{ctx}: active spell '{sid}' still has placeholder numbers (to be tuned in Unity, GDD-743)")
        active_by_id[sid] = active
        item = {"spellId": sid, "displayName": r["display_name"], "icon": r["icon"] or None,
                "description": r["description"], "delivery": r["delivery"], "effect": r["effect"],
                "damageType": r["damage_type"] or None, "damageRating": r["damage_rating"] or None,
                "rangeRating": r["range_rating"] or None, "manaRating": r["mana_rating"] or None,
                "projectileDropRating": r["projectile_drop_rating"] or None,
                "ratingNote": r["rating_note"] or None}
        item.update({_camel(c): numbers[c] for c in NUMBER_COLUMNS})
        item.update({"numberStatus": status, "typingBasis": r["typing_basis"] or None,
                     "sourceReference": r["source_reference"] or None,
                     "sortOrder": net._int(r["sort_order"], ctx, "sort_order", res), "active": active})
        spells.append(item)

    tier_spells, seen_ids, seen_keys = [], set(), set()
    for r in net.read_table(src / TIER_SPELLS_FILE, TIER_SPELL_COLUMNS, "tier_spells", res) or []:
        ctx = f"[tier_spells] Line {r['_line']}"
        tid = r["tier_spell_id"]
        if not tid or tid in seen_ids:
            res.errors.append(f"{ctx}: blank or duplicate tier_spell_id '{tid}'")
            continue
        seen_ids.add(tid)
        if not ID_RE.match(tid):
            res.errors.append(f"{ctx}: tier_spell_id '{tid}' must use upper-case letters, digits and underscores")
        active = net._bool(r["active"], ctx, res)
        cclass, cvariant, sid = r["cultist_class"], r["cultist_variant"], r["spell_id"]
        if not cclass:
            res.errors.append(f"{ctx}: cultist_class is required")
        check_enum(ctx, "cultist_class", cclass, CULTIST_GROUP)
        if cvariant and not VARIANT_RE.match(cvariant):
            res.errors.append(f"{ctx}: cultist_variant must be a single lowercase letter")
        if not sid:
            res.errors.append(f"{ctx}: spell_id is required")
        elif sid not in active_by_id:
            res.errors.append(f"{ctx}: unknown spell_id '{sid}'")
        elif active and not active_by_id[sid]:
            res.errors.append(f"{ctx}: active tier spell uses inactive spell '{sid}'")
        key = (cclass, cvariant, sid)
        if key in seen_keys:
            res.errors.append(f"{ctx}: duplicate cultist_class, cultist_variant and spell_id '{cclass}' '{cvariant}' '{sid}'")
        seen_keys.add(key)
        tier_spells.append({"tierSpellId": tid, "cultistClass": cclass or None, "cultistVariant": cvariant or None,
                            "spellId": sid or None, "caption": r["caption"] or None, "note": r["note"] or None,
                            "sourceReference": r["source_reference"] or None,
                            "sortOrder": net._int(r["sort_order"], ctx, "sort_order", res), "active": active})
    return {"spells": sorted(spells, key=lambda x: (x["sortOrder"] or 0, x["spellId"])),
            "tierSpells": sorted(tier_spells, key=lambda x: (x["sortOrder"] or 0, x["tierSpellId"]))}


def export(root):
    res = net.Result()
    data = validate_spells(root, res)
    if not res.valid:
        return res, None
    out = root / "generated" / "data" / "spell_catalog.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema": "doda.spell_catalog", "toolVersion": TOOL_VERSION,
               "generatedAtUtc": datetime.now(timezone.utc).isoformat(), **data,
               "rules": RULES, "openItems": OPEN_ITEMS, "runtimeImplemented": False}
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out)
    return res, out


def main(argv=None):
    p = argparse.ArgumentParser(description="DoDA spell catalog: validate or export.")
    p.add_argument("command", choices=["validate", "export"])
    p.add_argument("--root", type=Path, default=None)
    a = p.parse_args(argv)
    root = a.root.resolve() if a.root else net.find_project_root(Path(__file__).parent)
    out = None
    if a.command == "validate":
        res = net.Result()
        validate_spells(root, res)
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
