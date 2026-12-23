import csv
import json
import shutil
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import doda_network_rules as net
import doda_spell_rules as sp

ROOT = Path(__file__).resolve().parents[3]
ENUM_VALUES = {
    "SPELL_DELIVERY": ["PROJECTILE", "HITSCAN"], "SPELL_EFFECT": ["DIRECT"],
    "SPELL_DAMAGE_TYPE": ["HEAT", "PSYCHIC"], "SPELL_MAGNITUDE": ["NA", "LOW", "MEDIUM", "HIGH"],
    "SPELL_RANGE": ["MEDIUM", "LONG"], "CULTIST_CLASS": ["CULTIST_3", "CULTIST_7"],
}


def _enums(active="TRUE"):
    return [{"enum_group": g, "enum_value": v, "display_label": v, "description": "", "sort_order": "10",
             "active": active} for g, vals in ENUM_VALUES.items() for v in vals]


def _spell(**kw):
    row = {c: "" for c in sp.SPELL_COLUMNS}
    row.update(spell_id="SPELL_A", display_name="A", icon="a.png", delivery="PROJECTILE", effect="DIRECT",
               damage_type="HEAT", damage_rating="MEDIUM", range_rating="MEDIUM", mana_rating="MEDIUM",
               projectile_drop_rating="LOW", number_status="PLACEHOLDER", source_reference="test",
               sort_order="10", active="false")
    row.update(kw)
    return row


def _tier(**kw):
    row = {c: "" for c in sp.TIER_SPELL_COLUMNS}
    row.update(tier_spell_id="TS_A", cultist_class="CULTIST_3", cultist_variant="a", spell_id="SPELL_A",
               source_reference="test", sort_order="10", active="false")
    row.update(kw)
    return row


def _write(src, name, cols, rows):
    with (src / name).open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\r\n")
        w.writeheader()
        w.writerows(rows)


class SpellRuleTests(unittest.TestCase):
    def setUp(self):
        self.roots = []

    def tearDown(self):
        for root in self.roots:
            shutil.rmtree(root, ignore_errors=True)

    def make_root(self, spells, tiers=None, enums="default"):
        root = Path(tempfile.gettempdir()) / f"doda_spell_test_{uuid.uuid4().hex}"
        src = root / "data_authoring" / "source"
        src.mkdir(parents=True)
        _write(src, sp.SPELLS_FILE, sp.SPELL_COLUMNS, spells)
        _write(src, sp.TIER_SPELLS_FILE, sp.TIER_SPELL_COLUMNS, [] if tiers is None else tiers)
        if enums == "default":
            enums = _enums()
        if enums is not None:
            _write(src, "enum_catalog.csv", sp.ENUM_COLUMNS, enums)
        self.roots.append(root)
        return root

    def run_rows(self, spells, tiers=None, **kw):
        res = net.Result()
        data = sp.validate_spells(self.make_root(spells, tiers, **kw), res)
        return res, data

    def has(self, res, text):
        return any(text in e for e in res.errors)

    def test_valid(self):
        res, data = self.run_rows([_spell()], [_tier()])
        self.assertEqual(res.errors, [])
        self.assertEqual(res.warnings, [])
        self.assertEqual(data["tierSpells"][0]["cultistClass"], "CULTIST_3")

    def test_unknown_enum_values(self):
        res, _ = self.run_rows([_spell(delivery="WARP")])
        self.assertTrue(self.has(res, "unknown delivery 'WARP'"))
        res, _ = self.run_rows([_spell(damage_type="POISON")])
        self.assertTrue(self.has(res, "unknown damage_type 'POISON'"))
        res, _ = self.run_rows([_spell(range_rating="HIGH")])
        self.assertTrue(self.has(res, "unknown range_rating 'HIGH'"))
        res, _ = self.run_rows([_spell()], enums=_enums(active="FALSE"))
        self.assertTrue(self.has(res, "unknown delivery 'PROJECTILE'"))

    def test_delivery_and_effect_required(self):
        res, _ = self.run_rows([_spell(delivery="", effect="")])
        self.assertTrue(self.has(res, "delivery is required"))
        self.assertTrue(self.has(res, "effect is required"))

    def test_set_requires_animation_time_and_mana_per_cast(self):
        res, _ = self.run_rows([_spell(number_status="SET")])
        self.assertTrue(self.has(res, "SET requires animation_time"))
        self.assertTrue(self.has(res, "SET requires mana_per_cast"))
        res, data = self.run_rows([_spell(number_status="SET", animation_time="0.8", mana_per_cast="12")])
        self.assertEqual(res.errors, [])
        self.assertEqual(data["spells"][0]["animationTime"], 0.8)
        self.assertIsNone(data["spells"][0]["projectileSpeed"])

    def test_placeholder_warns_only_when_active(self):
        res, _ = self.run_rows([_spell(active="true")])
        self.assertEqual(res.errors, [])
        self.assertTrue(any("placeholder numbers" in w for w in res.warnings))
        res, _ = self.run_rows([_spell(active="false")])
        self.assertEqual(res.warnings, [])

    def test_bad_numbers_and_status(self):
        res, _ = self.run_rows([_spell(area_radius="-1")])
        self.assertTrue(self.has(res, "area_radius must be a non-negative number"))
        res, _ = self.run_rows([_spell(effect_duration="soon")])
        self.assertTrue(self.has(res, "effect_duration must be a number"))
        res, _ = self.run_rows([_spell(number_status="MAYBE")])
        self.assertTrue(self.has(res, "number_status must be one of"))

    def test_spell_id_rules(self):
        res, _ = self.run_rows([_spell(), _spell(display_name="B", sort_order="20")])
        self.assertTrue(self.has(res, "duplicate spell_id"))
        res, _ = self.run_rows([_spell(spell_id="lower")])
        self.assertTrue(self.has(res, "upper-case letters"))

    def test_tier_spell_references(self):
        res, _ = self.run_rows([_spell()], [_tier(spell_id="SPELL_MISSING")])
        self.assertTrue(self.has(res, "unknown spell_id 'SPELL_MISSING'"))
        res, _ = self.run_rows([_spell()], [_tier(cultist_class="CULTIST_9")])
        self.assertTrue(self.has(res, "unknown cultist_class 'CULTIST_9'"))
        res, _ = self.run_rows([_spell()], [_tier(cultist_class="")])
        self.assertTrue(self.has(res, "cultist_class is required"))

    def test_tier_spell_variant_and_duplicates(self):
        res, _ = self.run_rows([_spell()], [_tier(cultist_variant="AB")])
        self.assertTrue(self.has(res, "single lowercase letter"))
        res, _ = self.run_rows([_spell()], [_tier(), _tier(tier_spell_id="TS_B", sort_order="20")])
        self.assertTrue(self.has(res, "duplicate cultist_class, cultist_variant and spell_id"))
        res, _ = self.run_rows([_spell()], [_tier(cultist_variant=""), _tier(tier_spell_id="TS_B", sort_order="20")])
        self.assertEqual(res.errors, [])

    def test_active_tier_spell_needs_active_spell(self):
        res, _ = self.run_rows([_spell(active="false")], [_tier(active="true")])
        self.assertTrue(self.has(res, "active tier spell uses inactive spell"))
        res, _ = self.run_rows([_spell(active="true")], [_tier(active="true")])
        self.assertEqual(res.errors, [])

    def test_missing_enum_file_warns_and_does_not_error(self):
        res, _ = self.run_rows([_spell()], [_tier()], enums=None)
        self.assertEqual(res.errors, [])
        self.assertTrue(any("not checked" in w for w in res.warnings))

    def test_export_shape(self):
        res, out = sp.export(self.make_root([_spell()], [_tier()]))
        self.assertTrue(res.valid, res.errors)
        payload = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], "doda.spell_catalog")
        self.assertFalse(payload["runtimeImplemented"])
        self.assertFalse(any("cooldown" in key.lower() for item in payload["spells"] for key in item))

    def test_real_seed_validates(self):
        res = net.Result()
        data = sp.validate_spells(ROOT, res)
        self.assertEqual(res.errors, [])
        self.assertEqual(len(data["spells"]), 8)
        self.assertEqual(len(data["tierSpells"]), 15)
        self.assertIn("SPELL_FIRE", {s["spellId"] for s in data["spells"]})
        self.assertTrue(all(s["numberStatus"] == "PLACEHOLDER" for s in data["spells"]))
        pairs = {(t["cultistClass"], t["cultistVariant"]) for t in data["tierSpells"]}
        self.assertEqual(pairs, {("CULTIST_3", "a"), ("CULTIST_3", "b"), ("CULTIST_7", None)})
        self.assertFalse(any("cooldown" in c for c in sp.SPELL_COLUMNS))


if __name__ == "__main__":
    unittest.main()
