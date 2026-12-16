"""Tests for the parameter registry between the form and the data model."""

from __future__ import annotations

from dataclasses import replace

import pytest

from src.app.parameters import (
    FIELD_SPECS,
    HEAT_TREATMENTS,
    LOAD_CONDITION_LABELS,
    PATHS,
    SECTIONS,
    FieldError,
    FormValidationError,
    build_design,
    collect_errors,
    design_values,
    material_choices,
    path_for_field,
)
from src.core import StrengthOptions, strength_check
from src.data import (
    default_design_input,
    fatigue_limits,
)
from src.data.models import GearPairParameters, OperatingConditions
from src.data.tables import APPLICATION_FACTORS


def test_registry_covers_every_model_field() -> None:
    exposed_options = {
        spec.path.removeprefix("options.") for spec in FIELD_SPECS
        if spec.path.startswith("options.")
    }
    assert exposed_options == set(StrengthOptions.__dataclass_fields__) - {
        "contact_fatigue_limits_mpa",
        "bending_fatigue_limits_mpa",
    }
    for prefix, model in (
        ("gear_pair", GearPairParameters),
        ("operating_conditions", OperatingConditions),
    ):
        paths = {path.removeprefix(f"{prefix}.") for path in PATHS
                 if path.startswith(f"{prefix}.")}
        assert paths == set(model.__dataclass_fields__)
    assert len(set(PATHS)) == len(PATHS), "paths must be unique"
    assert {spec.section for spec in FIELD_SPECS} == set(SECTIONS)


def test_assignment_values_round_trip() -> None:
    design = default_design_input()
    values = design_values(design, StrengthOptions())
    assert set(values) == set(PATHS), "the form only edits registered fields"
    built, options = build_design(values)
    assert built.gear_pair == design.gear_pair
    assert built.operating_conditions == design.operating_conditions
    assert replace(options, support="non_symmetric") == replace(
        StrengthOptions(), support="non_symmetric"
    )
    assert values["options.support"] == "non_symmetric"
    # The materials carry the fatigue limits the check reads from appendix A.7.
    for gear, original in (("pinion", design.pinion_material), ("wheel", design.wheel_material)):
        material = getattr(built, f"{gear}_material")
        limits = fatigue_limits(original.name, original.hardness_hbs)
        assert material.name == original.name
        assert material.heat_treatment == original.heat_treatment
        assert material.hardness_hbs == original.hardness_hbs
        assert (material.contact_fatigue_limit_mpa, material.bending_fatigue_limit_mpa) == limits


def test_text_is_parsed_and_the_model_rules_report_the_field() -> None:
    values = design_values(default_design_input())
    values["gear_pair.module_mm"] = " 2.5 "
    values["gear_pair.pinion_teeth"] = "34.0"
    built, _ = build_design(values)
    assert built.gear_pair.module_mm == 2.5
    assert built.gear_pair.pinion_teeth == 34

    values["gear_pair.module_mm"] = "abc"
    values["gear_pair.pinion_teeth"] = "34.5"
    values["gear_pair.pressure_angle_deg"] = ""
    values["gear_pair.wheel_teeth"] = "0"
    errors = collect_errors(values)
    assert [(error.path, error.field) for error in errors] == [
        ("gear_pair.module_mm", "gear_pair.module_mm"),
        ("gear_pair.pinion_teeth", "gear_pair.pinion_teeth"),
        ("gear_pair.pressure_angle_deg", "gear_pair.pressure_angle_deg"),
        ("gear_pair.wheel_teeth", "wheel_teeth"),
    ]
    assert "必须是数字" in errors[0].message
    assert str(errors[-1]) == "大齿轮齿数 z₂: 不得小于 1，当前为 0"
    with pytest.raises(FormValidationError) as info:
        build_design(values)
    assert info.value.errors == errors
    assert "模数 m (mm): 必须是数字" in str(info.value)


def test_errors_of_every_section_are_attributed() -> None:
    values = design_values(default_design_input())
    values["operating_conditions.hours_per_day"] = 30.0
    values["pinion_material.hardness_hbs"] = -1.0
    values["wheel_material.name"] = "  "
    values["options.precision_grade"] = 13
    values["options.load_condition"] = "bogus"
    values["options.support"] = "bogus"
    values["options.contact_safety_factor"] = 0.0
    values["options.bending_safety_factor"] = -1.4
    values["options.elastic_coefficient"] = -189.8
    paths = [error.path for error in collect_errors(values)]
    assert paths == [
        "operating_conditions.hours_per_day",
        "pinion_material.hardness_hbs",
        "wheel_material.name",
        "options.precision_grade",
        "options.load_condition",
        "options.support",
        "options.contact_safety_factor",
        "options.bending_safety_factor",
        "options.elastic_coefficient",
    ]


def test_unknown_material_is_reported_on_its_own_field() -> None:
    values = design_values(default_design_input())
    values["wheel_material.name"] = "42CrMo"
    errors = collect_errors(values)
    assert [error.path for error in errors] == ["wheel_material.name"]
    assert "没有材料“42CrMo”的疲劳极限数据" in errors[0].message


def test_choices_reject_unknown_values() -> None:
    values = design_values(default_design_input())
    values["options.load_condition"] = "bogus"
    with pytest.raises(FormValidationError) as info:
        build_design(values)
    assert [error.path for error in info.value.errors] == ["options.load_condition"]
    values["options.load_condition"] = "heavy_impact"
    options = build_design(values)[1]
    assert options.load_condition == "heavy_impact"
    assert not strength_check(default_design_input(), options=options).satisfied
    assert set(APPLICATION_FACTORS) == set(LOAD_CONDITION_LABELS)


def test_path_for_field_only_resolves_unique_names() -> None:
    assert path_for_field("module_mm") == "gear_pair.module_mm"
    assert path_for_field("pinion_material.name") == "pinion_material.name"
    assert path_for_field("name") is None
    assert path_for_field("qs") is None


def test_field_error_falls_back_to_the_model_field_name() -> None:
    assert str(FieldError(None, "qs", "outside the valid range")) == (
        "qs: outside the valid range"
    )
    assert FieldError("gear_pair.module_mm", "module_mm", "too small").label == "模数 m (mm)"


def test_material_choices_cover_named_materials_and_hbw_categories() -> None:
    choices = material_choices()
    names = [name for _, name in choices]
    assert names[:2] == ["40Cr", "45"]
    assert "V_alloy_steel" in names
    # HV1 categories do not fit the HBS field of the form.
    assert "IF_induction_flame" not in names
    assert len(set(names)) == len(names)
    for name in names:
        design, _ = build_design(
            design_values(default_design_input(), StrengthOptions())
            | {"pinion_material.name": name, "pinion_material.hardness_hbs": 200.0}
        )
        assert design.pinion_material.name == name
    assert set(HEAT_TREATMENTS) >= {"调质", "正火"}
    assert default_design_input().pinion_material.heat_treatment in HEAT_TREATMENTS


def test_hardness_outside_the_material_range_is_reported() -> None:
    values = design_values(default_design_input())
    # 45 is a carbon steel (115–250 HBW); its limits come from that line.
    values["wheel_material.hardness_hbs"] = 300.0
    errors = collect_errors(values)
    assert [error.path for error in errors] == ["wheel_material.hardness_hbs"]
    assert "115–250" in errors[0].message
    values["wheel_material.hardness_hbs"] = 200.0
    design, _ = build_design(values)
    assert design.wheel_material.contact_fatigue_limit_mpa == pytest.approx(
        fatigue_limits("V_carbon_steel", 200.0)[0]
    )
