"""Headless Workbench logic shared by the GUI and the command-line interface.

This module imports no tkinter. Functions take the project root and an optional
log callable, so the GUI can send messages to its Activity Log and the command
line can print them. The call order, the validity gates and the log text match
the GUI's run_network_rules as it was before Ticket 13.
"""
from __future__ import annotations

from pathlib import Path

import doda_network_rules
import doda_equipment_rules
import doda_care_rules
import doda_condition_rules
import doda_agent_attribute_rules
import doda_personal_care_rules
import doda_time_rules
import doda_recreation_content_rules
import doda_sobriety_rules
import doda_territory_rules
import doda_weapon_rules
import doda_item_rules
import doda_input_rules
import doda_hostile_rules
import doda_progression_identity_rules
import doda_authored_mission_rules
import doda_zscript_catalog
import doda_export_freshness
import doda_resource_rules
import doda_task_flow_rules
import doda_task_staffing_rules
import doda_collection_rules
import doda_collection_model_rules
import doda_evidence_instance_rules
import doda_rose_vase_rules
import doda_task_prerequisite_rules
import doda_vehicle_rules
import doda_spell_rules
import doda_vial_rules
import doda_content_workbench
import doda_content_export
import doda_page_registry

CONTENT_OUTPUTS = (
    "generated/data/department_content.json",
    "generated/language/DODA_GENERATED_LANGUAGE.txt",
    "generated/manifest/content_manifest.json",
    "build/doda-generated-content.pk3",
)

# (module, output path, gated). Gated outputs are written only when the first
# nine rules exports are valid.
RULES_OUTPUTS = (
    ("doda_network_rules", "generated/data/network_transfer_rules.json", False),
    ("doda_resource_rules", "generated/data/resource_catalog.json", False),
    ("doda_task_flow_rules", "generated/data/task_resource_flows.json", False),
    ("doda_task_staffing_rules", "generated/data/task_staffing_rules.json", False),
    ("doda_collection_rules", "generated/data/collection_receptacles.json", False),
    ("doda_collection_model_rules", "generated/data/collection_models.json", False),
    ("doda_evidence_instance_rules", "generated/data/evidence_type_instances.json", False),
    ("doda_task_prerequisite_rules", "generated/data/task_prerequisites.json", False),
    ("doda_vehicle_rules", "generated/data/vehicle_catalog.json", False),
    ("doda_equipment_rules", "generated/data/equipment_catalog.json", True),
    ("doda_care_rules", "generated/data/care_services_catalog.json", True),
    ("doda_condition_rules", "generated/data/personnel_conditions_catalog.json", True),
    ("doda_agent_attribute_rules", "generated/data/personnel_attributes_catalog.json", True),
    ("doda_personal_care_rules", "generated/data/personal_care_catalog.json", True),
    ("doda_time_rules", "generated/data/time_settings_catalog.json", True),
    ("doda_recreation_content_rules", "generated/data/recreation_content_catalog.json", True),
    ("doda_sobriety_rules", "generated/data/sobriety_catalog.json", True),
    ("doda_territory_rules", "generated/data/territory_catalog.json", True),
    ("doda_weapon_rules", "generated/data/weapon_catalog.json", True),
    ("doda_item_rules", "generated/data/item_catalog.json", True),
    ("doda_input_rules", "generated/data/input_binding_catalog.json", True),
    ("doda_hostile_rules", "generated/data/hostile_catalog.json", True),
    ("doda_progression_identity_rules", "generated/data/progression_identity_catalog.json", True),
    ("doda_authored_mission_rules", "generated/data/authored_mission_catalog.json", True),
    ("doda_spell_rules", "generated/data/spell_catalog.json", True),
    ("doda_vial_rules", "generated/data/vial_catalog.json", True),
    ("doda_rose_vase_rules", "generated/data/rose_vase_rules.json", True),
)

ZSCRIPT_OUTPUTS = (
    ("doda_zscript_catalog", "DoDA/Generated/WorkbenchCatalog.zs"),
    ("doda_zscript_catalog", "generated/data/workbench_catalog_expected_dump.txt"),
)


def _quiet(message):
    return None


def _absorb(result, other):
    result.errors += other.errors
    result.warnings += other.warnings


def _announce(log, label, path):
    if path is not None:
        log(f"{label} {path}")


def source_summary(result):
    """Return (errors, warnings, valid) for a source-validation result."""
    errors = list(getattr(result, "errors", []) or [])
    warnings = list(getattr(result, "warnings", []) or [])
    valid = bool(getattr(result, "valid", not errors))
    return errors, warnings, valid


def validate_source(project_root):
    """Validate authored CSV source and write the JSON report, as the GUI does."""
    result = doda_content_workbench.validate_project(project_root)
    report_path = doda_content_workbench.write_report(project_root, result)
    return result, report_path


def validate_source_only(project_root):
    """Validate authored CSV source without writing the report."""
    return doda_content_workbench.validate_project(project_root)


def export_content_files(project_root):
    """Export the department content, language fragment, manifest and pk3."""
    return doda_content_export.export_content(project_root)


def check_registry():
    return doda_page_registry.check_registry()


def list_pages():
    pages = []
    for page in doda_page_registry.PAGES:
        pages.append({
            "page_id": page.page_id,
            "group": page.group,
            "subgroup": page.subgroup,
            "label": page.label,
            "tab_text_prefix": page.tab_text_prefix,
            "tables": list(page.tables),
        })
    return pages


def planned_outputs():
    """Files a full export would write, with the condition for each."""
    plan = []
    for path in CONTENT_OUTPUTS:
        plan.append({"path": path, "stage": "content", "condition": "always"})
    for module, path, gated in RULES_OUTPUTS:
        if gated:
            condition = "only if the first nine rules exports are valid"
        else:
            condition = "written by the rules export"
        plan.append({"path": path, "stage": "rules", "condition": condition})
    for module, path in ZSCRIPT_OUTPUTS:
        plan.append({
            "path": path,
            "stage": "zscript",
            "condition": "only if the equipment, care, condition, agent attribute, "
                         "personal-care, time and recreation content exports are valid",
        })
    return plan


def validate_rules(project_root, log=None):
    """Validate every rules catalog in-process and return the combined result."""
    log = log or _quiet
    result = doda_network_rules.Result()
    doda_network_rules.validate_contract(result)
    doda_network_rules.validate_network(project_root, result)
    doda_equipment_rules.validate_equipment(project_root, result)
    doda_care_rules.validate_care(project_root, result)
    doda_condition_rules.validate_conditions(project_root, result)
    doda_agent_attribute_rules.validate_attributes(project_root, result)
    doda_personal_care_rules.validate_personal_care(project_root, result)
    doda_time_rules.validate_time_settings(project_root, result)
    doda_recreation_content_rules.validate_recreation_content(project_root, result)
    doda_sobriety_rules.validate_sobriety(project_root, result)
    doda_territory_rules.validate_territory(project_root, result)
    doda_weapon_rules.validate_weapons(project_root, result)
    doda_item_rules.validate_items(project_root, result)
    doda_input_rules.validate_inputs(project_root, result)
    doda_hostile_rules.validate_hostiles(project_root, result)
    doda_progression_identity_rules.validate_identities(project_root, result)
    doda_authored_mission_rules.validate_authored_missions(project_root, result)
    doda_resource_rules.validate_resources(project_root, result)
    doda_task_flow_rules.validate_flows(project_root, result)
    doda_task_staffing_rules.validate_staffing(project_root, result)
    doda_collection_rules.validate_collection(project_root, result)
    doda_collection_model_rules.validate_models(project_root, result)
    doda_evidence_instance_rules.validate_instances(project_root, result)
    doda_rose_vase_rules.validate_rose_vase_rules(project_root, result)
    doda_task_prerequisite_rules.validate_prerequisites(project_root, result)
    doda_vehicle_rules.validate_vehicles(project_root, result)
    doda_spell_rules.validate_spells(project_root, result)
    doda_vial_rules.validate_vials(project_root, result)
    if result.valid:
        result.warnings.extend(
            doda_export_freshness.inspect_freshness(project_root).warnings
        )
    return result


def export_rules(project_root, log=None, announce=False):
    """Export every rules catalog and regenerate the ZScript catalog.

    Returns (result, out_path). Gates and order match the GUI's rules export.
    """
    log = log or _quiet
    if announce:
        log("Rules-only export reuses generated/data/department_content.json; "
            "use Export All to include saved facility/capability changes.")
    result, out_path = doda_network_rules.export(project_root)
    resource_result, resource_path = doda_resource_rules.export(project_root)
    _absorb(result, resource_result)
    flow_result, flow_path = doda_task_flow_rules.export(project_root)
    _absorb(result, flow_result)
    staffing_result, staffing_path = doda_task_staffing_rules.export(project_root)
    _absorb(result, staffing_result)
    collection_result, collection_path = doda_collection_rules.export(project_root)
    _absorb(result, collection_result)
    collection_models_result, collection_models_path = doda_collection_model_rules.export(project_root)
    _absorb(result, collection_models_result)
    evidence_result, evidence_path = doda_evidence_instance_rules.export(project_root)
    _absorb(result, evidence_result)
    prerequisite_result, prerequisite_path = doda_task_prerequisite_rules.export(project_root)
    _absorb(result, prerequisite_result)
    vehicle_result, vehicle_path = doda_vehicle_rules.export(project_root)
    _absorb(result, vehicle_result)
    _announce(log, "Vehicle catalog exported:", vehicle_path)
    _announce(log, "Task prerequisites exported:", prerequisite_path)
    _announce(log, "Evidence type instances exported:", evidence_path)
    _announce(log, "Collection models exported:", collection_models_path)
    _announce(log, "Collection receptacles exported:", collection_path)
    _announce(log, "Task staffing rules exported:", staffing_path)
    _announce(log, "Task resource flows exported:", flow_path)
    _announce(log, "Resource catalog exported:", resource_path)
    if result.valid:
        equipment_result, equipment_path = doda_equipment_rules.export(project_root)
        _absorb(result, equipment_result)
        _announce(log, "Equipment catalog exported:", equipment_path)
        care_result, care_path = doda_care_rules.export(project_root)
        _absorb(result, care_result)
        _announce(log, "Care services catalog exported:", care_path)
        condition_result, condition_path = doda_condition_rules.export(project_root)
        _absorb(result, condition_result)
        _announce(log, "Personnel conditions catalog exported:", condition_path)
        attribute_result, attribute_path = doda_agent_attribute_rules.export(project_root)
        _absorb(result, attribute_result)
        _announce(log, "Personnel traits/training catalog exported:", attribute_path)
        pcare_result, pcare_path = doda_personal_care_rules.export(project_root)
        _absorb(result, pcare_result)
        _announce(log, "Personal-care catalog exported:", pcare_path)
        time_result, time_path = doda_time_rules.export(project_root)
        _absorb(result, time_result)
        _announce(log, "Time settings catalog exported:", time_path)
        rc_result, rc_path = doda_recreation_content_rules.export(project_root)
        _absorb(result, rc_result)
        _announce(log, "Recreation content catalog exported:", rc_path)
        sobriety_result, sobriety_path = doda_sobriety_rules.export(project_root)
        _absorb(result, sobriety_result)
        _announce(log, "Sobriety catalog exported:", sobriety_path)
        territory_result, territory_path = doda_territory_rules.export(project_root)
        _absorb(result, territory_result)
        _announce(log, "Territory catalog exported:", territory_path)
        weapon_result, weapon_path = doda_weapon_rules.export(project_root)
        _absorb(result, weapon_result)
        _announce(log, "Weapon catalog exported:", weapon_path)
        item_result, item_path = doda_item_rules.export(project_root)
        _absorb(result, item_result)
        _announce(log, "Item catalog exported:", item_path)
        input_result, input_path = doda_input_rules.export(project_root)
        _absorb(result, input_result)
        _announce(log, "Input binding catalog exported:", input_path)
        hostile_result, hostile_path = doda_hostile_rules.export(project_root)
        _absorb(result, hostile_result)
        _announce(log, "Hostile catalog exported:", hostile_path)
        identity_result, identity_path = doda_progression_identity_rules.export(project_root)
        _absorb(result, identity_result)
        _announce(log, "Progression identity catalog exported:", identity_path)
        mission_result, mission_path = doda_authored_mission_rules.export(project_root)
        _absorb(result, mission_result)
        _announce(log, "Authored mission catalog exported:", mission_path)
        spell_result, spell_path = doda_spell_rules.export(project_root)
        _absorb(result, spell_result)
        _announce(log, "Spell catalog exported:", spell_path)
        vial_result, vial_path = doda_vial_rules.export(project_root)
        _absorb(result, vial_result)
        _announce(log, "Vial catalog exported:", vial_path)
        rose_result, rose_path = doda_rose_vase_rules.export(project_root)
        _absorb(result, rose_result)
        _announce(log, "ROSE vase rules exported:", rose_path)
        if (equipment_result.valid and care_result.valid and condition_result.valid
                and attribute_result.valid and pcare_result.valid and time_result.valid and rc_result.valid):
            catalog_path, catalog_sha, included = doda_zscript_catalog.generate(project_root)
            log(f"ZScript catalog regenerated: {catalog_path} sha256 {catalog_sha[:16]}")
            if not included:
                result.warnings.append("zscript.txt does not include DoDA/Generated/WorkbenchCatalog.zs")
    return result, out_path
