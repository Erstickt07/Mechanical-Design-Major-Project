"""Unit tests for the validated gear data model."""

from __future__ import annotations

import math
from dataclasses import FrozenInstanceError

import pytest

from src.data import (
    GearDesignInput,
    GearMaterial,
    GearPairParameters,
    OperatingConditions,
    ValidationError,
    default_design_input,
    fatigue_limits,
)

VALID_PAIR = {
    "module_mm": 2.0,
    "pinion_teeth": 34,
    "wheel_teeth": 109,
    "pressure_angle_deg": 20.0,
    "pinion_profile_shift": 0.502,
    "wheel_profile_shift": 0.503,
    "pinion_face_width_mm": 75.0,
    "wheel_face_width_mm": 68.0,
}


def make_pair(**overrides: object) -> GearPairParameters:
    values = {**VALID_PAIR, **overrides}
    return GearPairParameters(**values)


def make_material(**overrides: object) -> GearMaterial:
    values: dict[str, object] = {
        "name": "40Cr",
        "heat_treatment": "调质",
        "hardness_hbs": 280.0,
        "contact_fatigue_limit_mpa": 600.0,
        "bending_fatigue_limit_mpa": 500.0,
    }
    values.update(overrides)
    return GearMaterial(**values)


def make_operating(**overrides: object) -> OperatingConditions:
    values: dict[str, object] = {
        "power_kw": 10.0,
        "pinion_speed_rpm": 960.0,
    }
    values.update(overrides)
    return OperatingConditions(**values)


# ---------------------------------------------------------------------------
# Default assignment data
# ---------------------------------------------------------------------------


def test_default_design_input_matches_assignment() -> None:
    design = default_design_input()
    pair = design.gear_pair
    operating = design.operating_conditions

    assert pair.module_mm == 2.0
    assert pair.pinion_teeth == 34
    assert pair.wheel_teeth == 109
    assert pair.pressure_angle_deg == 20.0
    assert pair.pinion_profile_shift == 0.502
    assert pair.wheel_profile_shift == 0.503
    assert pair.pinion_face_width_mm == 75.0
    assert pair.wheel_face_width_mm == 68.0

    assert operating.power_kw == 10.0
    assert operating.pinion_speed_rpm == 960.0
    assert operating.life_hours == pytest.approx(72000.0)
    assert operating.nominal_torque_nmm == pytest.approx(9.55e6 * 10.0 / 960.0)

    assert design.pinion_material.name == "40Cr"
    assert design.pinion_material.hardness_hbs == 280.0
    assert design.wheel_material.name == "45"
    assert design.wheel_material.hardness_hbs == 240.0
    # The record carries the A.7 MQ/ML snapshot, not the textbook figure values.
    for material in (design.pinion_material, design.wheel_material):
        assert (
            material.contact_fatigue_limit_mpa,
            material.bending_fatigue_limit_mpa,
        ) == pytest.approx(fatigue_limits(material.name, material.hardness_hbs))
    assert design.life_hours == pytest.approx(72000.0)


def test_derived_geometry_values() -> None:
    pair = make_pair()

    assert pair.transmission_ratio == pytest.approx(109.0 / 34.0)
    assert pair.standard_center_distance_mm == pytest.approx(143.0)
    assert pair.pinion_pitch_diameter_mm == pytest.approx(68.0)
    assert pair.wheel_pitch_diameter_mm == pytest.approx(218.0)
    assert pair.pressure_angle_rad == pytest.approx(math.radians(20.0))


def test_valid_input_is_ready_for_downstream_modules() -> None:
    design = default_design_input()

    # A downstream module only needs the immutable aggregate object.
    assert design.gear_pair.transmission_ratio > 1.0
    assert design.operating_conditions.nominal_torque_nmm > 0.0
    assert design.pinion_material.contact_fatigue_limit_mpa >= (
        design.wheel_material.contact_fatigue_limit_mpa
    )


# ---------------------------------------------------------------------------
# Gear pair validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [0, -2, math.nan, math.inf, -math.inf, "2", None, True],
)
def test_invalid_module_rejected(value: object) -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_pair(module_mm=value)

    assert excinfo.value.field == "module_mm"
    assert "module_mm" in str(excinfo.value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("pinion_teeth", 0),
        ("pinion_teeth", -1),
        ("wheel_teeth", 0),
    ],
)
def test_non_positive_tooth_counts_rejected(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_pair(**{field: value})

    assert excinfo.value.field == field
    assert excinfo.value.code == "below_minimum"
    assert excinfo.value.params["minimum"] == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("pinion_teeth", 34.0),
        ("pinion_teeth", 34.5),
        ("pinion_teeth", True),
        ("pinion_teeth", "34"),
        ("wheel_teeth", 109.0),
    ],
)
def test_non_integer_tooth_counts_rejected(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_pair(**{field: value})

    assert excinfo.value.field == field
    assert "integer" in excinfo.value.message


@pytest.mark.parametrize("value", [0, 90, -20, 120])
def test_out_of_range_pressure_angle_rejected(value: object) -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_pair(pressure_angle_deg=value)

    assert excinfo.value.field == "pressure_angle_deg"
    assert "0.0, 90.0" in excinfo.value.message


@pytest.mark.parametrize("value", ["20", math.nan, None])
def test_non_numeric_pressure_angle_rejected(value: object) -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_pair(pressure_angle_deg=value)

    assert excinfo.value.field == "pressure_angle_deg"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("pinion_profile_shift", -1.01),
        ("pinion_profile_shift", 1.01),
        ("wheel_profile_shift", -2),
    ],
)
def test_out_of_range_profile_shift_rejected(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_pair(**{field: value})

    assert excinfo.value.field == field
    assert "-1.0, 1.0" in excinfo.value.message


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("pinion_profile_shift", "0.5"),
        ("wheel_profile_shift", math.nan),
    ],
)
def test_non_numeric_profile_shift_rejected(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_pair(**{field: value})

    assert excinfo.value.field == field


def test_profile_shift_bounds_are_inclusive() -> None:
    pair = make_pair(pinion_profile_shift=-1.0, wheel_profile_shift=1.0)

    assert pair.pinion_profile_shift == -1.0
    assert pair.wheel_profile_shift == 1.0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("pinion_face_width_mm", 0),
        ("pinion_face_width_mm", -5),
        ("pinion_face_width_mm", None),
        ("pinion_face_width_mm", "75"),
        ("wheel_face_width_mm", 0),
        ("wheel_face_width_mm", math.inf),
    ],
)
def test_invalid_face_width_rejected(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_pair(**{field: value})

    assert excinfo.value.field == field


def test_invalid_addendum_and_clearance_rejected() -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_pair(addendum_coefficient=0)
    assert excinfo.value.field == "addendum_coefficient"

    with pytest.raises(ValidationError) as excinfo:
        make_pair(clearance_coefficient=-0.1)
    assert excinfo.value.field == "clearance_coefficient"

    pair = make_pair(clearance_coefficient=0)
    assert pair.clearance_coefficient == 0.0


def test_custom_valid_parameters_are_accepted() -> None:
    pair = make_pair(
        module_mm=3,
        pinion_teeth=20,
        wheel_teeth=60,
        pressure_angle_deg=25,
        pinion_profile_shift=0,
        wheel_profile_shift=0,
    )

    assert pair.module_mm == 3.0
    assert pair.pressure_angle_deg == 25.0
    assert pair.pinion_profile_shift == 0.0
    assert pair.transmission_ratio == pytest.approx(3.0)


# ---------------------------------------------------------------------------
# Operating condition validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("power_kw", 0),
        ("power_kw", -10),
        ("power_kw", "10"),
        ("power_kw", math.nan),
        ("power_kw", True),
        ("pinion_speed_rpm", 0),
        ("pinion_speed_rpm", -960),
        ("pinion_speed_rpm", None),
        ("life_years", 0),
        ("life_years", -15),
        ("working_days_per_year", 0),
        ("working_days_per_year", 367),
        ("working_days_per_year", 300.0),
        ("working_days_per_year", True),
        ("hours_per_day", 0),
        ("hours_per_day", 24.1),
        ("hours_per_day", -1),
    ],
)
def test_invalid_operating_conditions_rejected(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_operating(**{field: value})

    assert excinfo.value.field == field


def test_operating_condition_boundaries_accepted() -> None:
    operating = make_operating(
        life_years=1,
        working_days_per_year=366,
        hours_per_day=24,
    )

    assert operating.life_hours == pytest.approx(366.0 * 24.0)


# ---------------------------------------------------------------------------
# Material validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", ""),
        ("name", "   "),
        ("name", 40),
        ("name", None),
        ("heat_treatment", ""),
        ("hardness_hbs", 0),
        ("hardness_hbs", -280),
        ("contact_fatigue_limit_mpa", 0),
        ("contact_fatigue_limit_mpa", -600),
        ("bending_fatigue_limit_mpa", 0),
        ("tensile_strength_mpa", -1),
        ("yield_strength_mpa", 0),
    ],
)
def test_invalid_material_rejected(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_material(**{field: value})

    assert excinfo.value.field == field


def test_material_text_is_trimmed() -> None:
    material = make_material(name="  40Cr  ", heat_treatment=" 调质 ")

    assert material.name == "40Cr"
    assert material.heat_treatment == "调质"


def test_optional_material_strengths() -> None:
    material = GearMaterial(
        name="45",
        heat_treatment="正火",
        hardness_hbs=200.0,
        contact_fatigue_limit_mpa=520.0,
        bending_fatigue_limit_mpa=300.0,
    )

    assert material.tensile_strength_mpa is None
    assert material.yield_strength_mpa is None


def test_yield_strength_cannot_exceed_tensile_strength() -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_material(tensile_strength_mpa=500, yield_strength_mpa=600)

    assert excinfo.value.field == "yield_strength_mpa"


# ---------------------------------------------------------------------------
# Aggregate and error behavior
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("gear_pair", {}),
        ("pinion_material", "40Cr"),
        ("wheel_material", None),
        ("operating_conditions", {}),
    ],
)
def test_design_input_requires_model_instances(field: str, value: object) -> None:
    values: dict[str, object] = {
        "gear_pair": make_pair(),
        "pinion_material": make_material(),
        "wheel_material": make_material(name="45"),
        "operating_conditions": make_operating(),
    }
    values[field] = value

    with pytest.raises(ValidationError) as excinfo:
        GearDesignInput(**values)

    assert excinfo.value.field == field
    assert excinfo.value.code == "wrong_type"


def test_validation_error_is_value_error_with_field() -> None:
    with pytest.raises(ValidationError) as excinfo:
        make_pair(module_mm=0)

    error = excinfo.value
    assert isinstance(error, ValueError)
    assert error.field == "module_mm"
    assert error.code == "not_positive"
    assert error.params == {"number": 0.0}
    assert str(error) == f"module_mm: {error.message}"


def test_models_are_immutable() -> None:
    pair = make_pair()

    with pytest.raises(FrozenInstanceError):
        pair.module_mm = 3.0
