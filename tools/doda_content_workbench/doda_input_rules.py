#!/usr/bin/env python3
r"""DoDA Content Workbench - input action and binding catalog (authoring only, no runtime).
Actions say what the player can do. Bindings say which key and trigger invoke an action.
Nothing here is delivered to the game or to any key configuration."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import doda_network_rules as net

TOOL_VERSION = "0.2.0"
ACTIONS_FILE = "input_actions.csv"
BINDINGS_FILE = "input_bindings.csv"
ACTION_COLUMNS = ["action_id", "display_name", "context", "required", "source_reference",
                  "description", "sort_order", "active"]
BINDING_COLUMNS = ["binding_id", "action_id", "key", "trigger_type", "tap_ms", "hold_ms", "double_tap_ms",
                   "source_reference", "description", "sort_order", "active"]
CONTEXTS = ("ANY", "SINGLE_WEAPON", "AKIMBO")
TRIGGERS = ("ON_PRESS", "ON_RELEASE", "ON_TAP", "ON_HOLD", "ON_DOUBLE_TAP")
RAW_TRIGGERS = ("ON_PRESS", "ON_RELEASE")
TIMED_TRIGGERS = ("ON_TAP", "ON_HOLD", "ON_DOUBLE_TAP")
OPEN_ITEMS = {
    "INP-OPEN-01": "Tap, hold and double-tap durations (250 ms) are placeholders, not owner decisions.",
    "INP-OPEN-02": "Akimbo per-hand fire mode behavior and the status of the legacy B key.",
    "INP-OPEN-03": "Tap on key 4 for the active hand, the lean key, TAPLINE equipment handling and the legacy key 1 holster.",
}


def _duration(raw, ctx, field, res):
    if not raw:
        return None
    value = net._int(raw, ctx, field, res)
    if value is not None and value < 1:
        res.errors.append(f"{ctx}: {field} must be a positive whole number")
        return None
    return value


def _overlap(a, b):
    return a == b or "ANY" in (a, b)


def validate_inputs(root, res):
    src = root / "data_authoring" / "source"
    action_rows = net.read_table(src / ACTIONS_FILE, ACTION_COLUMNS, "input_actions", res) or []
    binding_rows = net.read_table(src / BINDINGS_FILE, BINDING_COLUMNS, "input_bindings", res) or []
    actions = {}
    for r in action_rows:
        ctx = f"[input_actions] Line {r['_line']}"
        aid = r["action_id"]
        if not aid or aid in actions:
            res.errors.append(f"{ctx}: blank or duplicate action_id '{aid}'")
            continue
        if not r["display_name"]:
            res.errors.append(f"{ctx}: display_name is required")
        context = r["context"].upper()
        if context not in CONTEXTS:
            res.errors.append(f"{ctx}: context must be one of {', '.join(CONTEXTS)}")
        actions[aid] = {"actionId": aid, "displayName": r["display_name"], "context": context,
                        "required": net._bool(r["required"], ctx, res),
                        "sourceReference": r["source_reference"] or None,
                        "description": r["description"],
                        "sortOrder": net._int(r["sort_order"], ctx, "sort_order", res),
                        "active": net._bool(r["active"], ctx, res)}
    bindings, seen = [], set()
    for r in binding_rows:
        ctx = f"[input_bindings] Line {r['_line']}"
        bid = r["binding_id"]
        if not bid or bid in seen:
            res.errors.append(f"{ctx}: blank or duplicate binding_id '{bid}'")
            continue
        seen.add(bid)
        aid = r["action_id"]
        if aid not in actions:
            res.errors.append(f"{ctx}: unknown action_id '{aid}'")
        trigger = r["trigger_type"].upper()
        if trigger not in TRIGGERS:
            res.errors.append(f"{ctx}: trigger_type must be one of {', '.join(TRIGGERS)}")
        tap = _duration(r["tap_ms"], ctx, "tap_ms", res)
        hold = _duration(r["hold_ms"], ctx, "hold_ms", res)
        double = _duration(r["double_tap_ms"], ctx, "double_tap_ms", res)
        if trigger == "ON_TAP" and not r["tap_ms"]:
            res.errors.append(f"{ctx}: tap_ms is required for ON_TAP")
        if trigger == "ON_HOLD" and not r["hold_ms"]:
            res.errors.append(f"{ctx}: hold_ms is required for ON_HOLD")
        if trigger == "ON_DOUBLE_TAP" and not r["double_tap_ms"]:
            res.errors.append(f"{ctx}: double_tap_ms is required for ON_DOUBLE_TAP")
        active = net._bool(r["active"], ctx, res)
        key = r["key"]
        if active and not key:
            res.warnings.append(f"{ctx}: active binding '{bid}' has no key")
        bindings.append({"bindingId": bid, "actionId": aid, "key": key or None, "triggerType": trigger,
                         "tapMs": tap, "holdMs": hold, "doubleTapMs": double,
                         "sourceReference": r["source_reference"] or None,
                         "description": r["description"],
                         "sortOrder": net._int(r["sort_order"], ctx, "sort_order", res), "active": active})
    live = [b for b in bindings if b["active"] and b["key"] and b["actionId"] in actions
            and actions[b["actionId"]]["active"]]
    for i, a in enumerate(live):
        for b in live[i + 1:]:
            if (a["key"].casefold() == b["key"].casefold() and a["triggerType"] == b["triggerType"]
                    and _overlap(actions[a["actionId"]]["context"], actions[b["actionId"]]["context"])):
                res.warnings.append(
                    f"[input_bindings] Active bindings '{a['bindingId']}' and '{b['bindingId']}' both use "
                    f"{a['key']} {a['triggerType']} in overlapping contexts")
    for a in live:
        if a["triggerType"] not in RAW_TRIGGERS:
            continue
        for b in live:
            if (b["triggerType"] in TIMED_TRIGGERS and a["key"].casefold() == b["key"].casefold()
                    and _overlap(actions[a["actionId"]]["context"], actions[b["actionId"]]["context"])):
                res.warnings.append(
                    f"[input_bindings] Active {a['triggerType']} binding '{a['bindingId']}' shares key "
                    f"{a['key']} with timed {b['triggerType']} binding '{b['bindingId']}' in overlapping "
                    f"contexts; the raw edge may fire as well")
    bound = {b["actionId"] for b in bindings if b["active"]}
    for aid, a in actions.items():
        if a["required"] and a["active"] and aid not in bound:
            res.warnings.append(f"[input_actions] Required action '{aid}' has no active binding")
    order = lambda x: (x["sortOrder"] or 0, x.get("actionId") or x.get("bindingId"))
    return {"actions": sorted(actions.values(), key=order), "bindings": sorted(bindings, key=order)}


def export(root):
    res = net.Result()
    data = validate_inputs(root, res)
    if not res.valid:
        return res, None
    out = root / "generated" / "data" / "input_binding_catalog.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema": "doda.input_binding_catalog", "toolVersion": TOOL_VERSION,
               "generatedAtUtc": datetime.now(timezone.utc).isoformat(), **data,
               "contexts": list(CONTEXTS), "triggers": list(TRIGGERS), "openItems": OPEN_ITEMS,
               "authoringOnly": True, "runtimeImplemented": False}
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out)
    return res, out


def main(argv=None):
    p = argparse.ArgumentParser(description="DoDA input catalog: validate or export.")
    p.add_argument("command", choices=["validate", "export"])
    p.add_argument("--root", type=Path, default=None)
    a = p.parse_args(argv)
    root = a.root.resolve() if a.root else net.find_project_root(Path(__file__).parent)
    out = None
    if a.command == "validate":
        res = net.Result()
        validate_inputs(root, res)
    else:
        res, out = export(root)
    for w in res.warnings:
        print("WARNING:", w)
    for e in res.errors:
        print("ERROR:", e)
    if out is not None:
        print("Exported:", out)
    print("RESULT:", "PASS" if res.valid else "FAIL")
    return 0 if res.valid else 1


if __name__ == "__main__":
    sys.exit(main())
