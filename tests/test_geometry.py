"""Unit tests for the angular-modified spur gear pair geometry."""

from __future__ import annotations

import math
from dataclasses import FrozenInstanceError

import pytest

from src.core import (
    GearGeometry,
    GearPairGeometry,
    gear_pair_geometry,
    inverse_involute,
    involute,
    working_pressure_angle_rad,
)
from src.data import DEFAULT_GEAR_PAIR, GearPairParameters, ValidationError, tooth_form_factors

# ---------------------------------------------------------------------------
# Reference values
# ---------------------------------------------------------------------------

#: Textbook example 10-1 (standard gears, ``x = 0``) read-off values.
EXAMPLE_PAIR = GearPairParameters(
    module_mm=2.0,
    pinion_teeth=24,
    wheel_teeth=77,
    pressure_angle_deg=20.0,
    pinion_profile_shift=0.0,
    wheel_profile_shift=0.0,
    pinion_face_width_mm=68.0,
    wheel_face_width_mm=68.0,
)
EXAMPLE_TIP_PRESSURE_ANGLES_DEG = (29.841, 23.666)
EXAMPLE_CONTACT_RATIO = 1.711

#: Assignment inputs (``DEFAULT_GEAR_PAIR``) checked by hand with 30-digit
#: arithmetic: inv(alpha') = 2 x 1.005 tan20 deg / 143 + inv(20 deg)
#: = 0.020020329118211, hence alpha' = 21.988248 deg.
ASSIGNMENT = {
    "working_pressure_angle_deg": 21.9882482506795,
    "center_distance_mm": 144.917226846692,
    "center_distance_change_factor": 0.958613423345792,
    "addendum_reduction_factor": 0.0463865766542078,
    "contact_ratio": 1.57815557605423,
    "pinion": {
        "reference_diameter_mm": 68.0,
        "base_diameter_mm": 63.8990982134418,
        "tip_diameter_mm": 73.8224536933832,
        "root_diameter_mm": 65.008,
        "addendum_mm": 2.91122684669158,
        "dedendum_mm": 1.496,
        "tooth_thickness_mm": 3.87244488399633,
        "working_pitch_diameter_mm": 68.9116882907345,
        "working_tooth_thickness_mm": 3.57181502804462,
        "tip_pressure_angle_deg": 30.0512191317261,
        "tip_tooth_thickness_mm": 1.3141882449263,
    },
    "wheel": {
        "reference_diameter_mm": 218.0,
        "base_diameter_mm": 204.852991331328,
        "tip_diameter_mm": 223.826453693383,
        "root_diameter_mm": 215.012,
        "addendum_mm": 2.91322684669158,
        "dedendum_mm": 1.494,
        "tooth_thickness_mm": 3.87390076493339,
        "working_pitch_diameter_mm": 220.922765402649,
        "working_tooth_thickness_mm": 2.79561008020953,
        "tip_pressure_angle_deg": 23.7613942879699,
        "tip_tooth_thickness_mm": 1.59839257927624,
    },
}

# ---------------------------------------------------------------------------
# Involute function and solver
# ---------------------------------------------------------------------------


def test_involute_matches_definition_and_known_value() -> None:
    assert involute(0.0) == pytest.approx(0.0)
    assert involute(math.pi / 4.0) == pytest.approx(1.0 - math.pi / 4.0)
    assert involute(math.radians(20.0)) == pytest.approx(0.014904, abs=1.0e-6)


def test_inverse_involute_round_trips() -> None:
    for angle_deg in (0.5, 5.0, 20.0, 21.9882482506795, 30.0, 45.0, 60.0, 85.0):
        angle = math.radians(angle_deg)
        solved = inverse_involute(involute(angle))
        assert solved == pytest.approx(angle, abs=1.0e-12)
        # ``inv`` itself carries float noise of order ulp(tan a) + ulp(a).
        assert involute(solved) == pytest.approx(involute(angle), abs=1.0e-12)


def test_inverse_involute_handles_zero_and_rejects_invalid_values() -> None:
    assert inverse_involute(0.0) == 0.0
    with pytest.raises(ValidationError):
        inverse_involute(-1.0e-3)
    with pytest.raises(ValidationError):
        inverse_involute(math.inf)
    with pytest.raises(ValidationError):
        inverse_involute(math.nan)
    with pytest.raises(ValidationError):
        inverse_involute(1.0e12)


def test_inverse_involute_is_monotonic() -> None:
    values = [0.0, 0.001, 0.014904, 0.05, 0.2, 1.0, 5.0]
    solved = [inverse_involute(value) for value in values]
    assert solved == sorted(solved)
    assert all(0.0 <= angle < math.pi / 2.0 for angle in solved)


# ---------------------------------------------------------------------------
# Working pressure angle
# ---------------------------------------------------------------------------


def test_working_pressure_angle_of_standard_pair_equals_pressure_angle() -> None:
    assert working_pressure_angle_rad(EXAMPLE_PAIR) == pytest.approx(
        EXAMPLE_PAIR.pressure_angle_rad, abs=1.0e-12
    )


def test_working_pressure_angle_satisfies_backlash_free_equation() -> None:
    alpha = DEFAULT_GEAR_PAIR.pressure_angle_rad
    working = working_pressure_angle_rad(DEFAULT_GEAR_PAIR)
    expected = 2.0 * (
        DEFAULT_GEAR_PAIR.pinion_profile_shift + DEFAULT_GEAR_PAIR.wheel_profile_shift
    ) * math.tan(alpha) / (
        DEFAULT_GEAR_PAIR.pinion_teeth + DEFAULT_GEAR_PAIR.wheel_teeth
    ) + involute(alpha)
    assert involute(working) == pytest.approx(expected, abs=1.0e-15)
    assert working == pytest.approx(math.radians(21.9882482506795), abs=1.0e-12)


def test_working_pressure_angle_rejects_non_pair_and_negative_target() -> None:
    with pytest.raises(ValidationError) as excinfo:
        working_pressure_angle_rad("not a pair")  # type: ignore[arg-type]
    assert excinfo.value.field == "gear_pair"

    too_negative = GearPairParameters(
        module_mm=2.0,
        pinion_teeth=20,
        wheel_teeth=40,
        pressure_angle_deg=20.0,
        pinion_profile_shift=-0.9,
        wheel_profile_shift=-0.9,
        pinion_face_width_mm=40.0,
        wheel_face_width_mm=40.0,
    )
    with pytest.raises(ValidationError) as excinfo:
        working_pressure_angle_rad(too_negative)
    assert excinfo.value.field == "pinion_profile_shift"


# ---------------------------------------------------------------------------
# Pair geometry: standard and height-modified pairs
# ---------------------------------------------------------------------------


def test_standard_pair_reduces_to_textbook_formulas() -> None:
    geometry = gear_pair_geometry(EXAMPLE_PAIR)
    module = EXAMPLE_PAIR.module_mm

    assert geometry.working_pressure_angle_rad == pytest.approx(EXAMPLE_PAIR.pressure_angle_rad)
    assert geometry.center_distance_mm == pytest.approx(101.0)
    assert geometry.standard_center_distance_mm == pytest.approx(101.0)
    assert geometry.center_distance_change_factor == pytest.approx(0.0, abs=1.0e-12)
    assert geometry.addendum_reduction_factor == pytest.approx(0.0, abs=1.0e-12)
    assert geometry.transmission_ratio == pytest.approx(77.0 / 24.0)

    for gear, teeth in ((geometry.pinion, 24), (geometry.wheel, 77)):
        assert gear.reference_diameter_mm == pytest.approx(module * teeth)
        assert gear.base_diameter_mm == pytest.approx(module * teeth * math.cos(math.radians(20.0)))
        assert gear.addendum_mm == pytest.approx(module)
        assert gear.dedendum_mm == pytest.approx(1.25 * module)
        assert gear.tip_diameter_mm == pytest.approx(module * (teeth + 2))
        assert gear.root_diameter_mm == pytest.approx(module * (teeth - 2.5))
        assert gear.tooth_thickness_mm == pytest.approx(math.pi * module / 2.0)
        assert gear.working_pitch_diameter_mm == pytest.approx(gear.reference_diameter_mm)
        assert gear.working_tooth_thickness_mm == pytest.approx(gear.tooth_thickness_mm)
        assert gear.full_tooth_height_mm == pytest.approx(2.25 * module)
        assert gear.tip_diameter_over_module == pytest.approx(gear.tip_diameter_mm / module)

    assert geometry.radial_clearance_mm == pytest.approx(0.25 * module)
    assert geometry.working_circular_pitch_mm == pytest.approx(math.pi * module)


def test_standard_pair_matches_example_10_1_tip_angles_and_contact_ratio() -> None:
    geometry = gear_pair_geometry(EXAMPLE_PAIR)
    tip_angles_deg = (
        math.degrees(geometry.pinion.tip_pressure_angle_rad),
        math.degrees(geometry.wheel.tip_pressure_angle_rad),
    )

    assert tip_angles_deg == pytest.approx(EXAMPLE_TIP_PRESSURE_ANGLES_DEG, abs=1.0e-3)
    assert geometry.contact_ratio == pytest.approx(EXAMPLE_CONTACT_RATIO, abs=5.0e-4)


def test_height_modified_pair_keeps_standard_center_distance() -> None:
    pair = GearPairParameters(
        module_mm=2.0,
        pinion_teeth=20,
        wheel_teeth=40,
        pressure_angle_deg=20.0,
        pinion_profile_shift=0.3,
        wheel_profile_shift=-0.3,
        pinion_face_width_mm=40.0,
        wheel_face_width_mm=40.0,
    )
    geometry = gear_pair_geometry(pair)

    assert geometry.working_pressure_angle_rad == pytest.approx(pair.pressure_angle_rad, abs=1e-12)
    assert geometry.center_distance_mm == pytest.approx(60.0, abs=1.0e-12)
    assert geometry.center_distance_change_factor == pytest.approx(0.0, abs=1.0e-12)
    assert geometry.addendum_reduction_factor == pytest.approx(0.0, abs=1.0e-12)
    assert geometry.pinion.addendum_mm == pytest.approx(2.6)
    assert geometry.pinion.dedendum_mm == pytest.approx(1.9)
    assert geometry.wheel.addendum_mm == pytest.approx(1.4)
    assert geometry.wheel.dedendum_mm == pytest.approx(3.1)
    assert geometry.pinion.working_pitch_diameter_mm == pytest.approx(40.0)


# ---------------------------------------------------------------------------
# Pair geometry: assignment inputs (angular modification, x1 + x2 = 1.005)
# ---------------------------------------------------------------------------


def test_assignment_pair_matches_hand_calculation() -> None:
    geometry = gear_pair_geometry(DEFAULT_GEAR_PAIR)

    assert math.degrees(geometry.working_pressure_angle_rad) == pytest.approx(
        ASSIGNMENT["working_pressure_angle_deg"], rel=1.0e-9
    )
    assert geometry.standard_center_distance_mm == pytest.approx(143.0)
    assert geometry.center_distance_mm == pytest.approx(
        ASSIGNMENT["center_distance_mm"], rel=1.0e-9
    )
    assert geometry.center_distance_change_factor == pytest.approx(
        ASSIGNMENT["center_distance_change_factor"], rel=1.0e-9
    )
    assert geometry.addendum_reduction_factor == pytest.approx(
        ASSIGNMENT["addendum_reduction_factor"], rel=1.0e-9
    )
    assert geometry.contact_ratio == pytest.approx(ASSIGNMENT["contact_ratio"], rel=1.0e-9)

    expected_by_gear = ((geometry.pinion, "pinion"), (geometry.wheel, "wheel"))
    for gear, name in expected_by_gear:
        expected = ASSIGNMENT[name]
        assert gear.reference_diameter_mm == pytest.approx(expected["reference_diameter_mm"])
        assert gear.base_diameter_mm == pytest.approx(expected["base_diameter_mm"], rel=1.0e-9)
        assert gear.tip_diameter_mm == pytest.approx(expected["tip_diameter_mm"], rel=1.0e-9)
        assert gear.root_diameter_mm == pytest.approx(expected["root_diameter_mm"], rel=1.0e-9)
        assert gear.addendum_mm == pytest.approx(expected["addendum_mm"], rel=1.0e-9)
        assert gear.dedendum_mm == pytest.approx(expected["dedendum_mm"], rel=1.0e-9)
        assert gear.tooth_thickness_mm == pytest.approx(expected["tooth_thickness_mm"], rel=1.0e-9)
        assert gear.working_pitch_diameter_mm == pytest.approx(
            expected["working_pitch_diameter_mm"], rel=1.0e-9
        )
        assert gear.working_tooth_thickness_mm == pytest.approx(
            expected["working_tooth_thickness_mm"], rel=1.0e-9
        )
        assert math.degrees(gear.tip_pressure_angle_rad) == pytest.approx(
            expected["tip_pressure_angle_deg"], rel=1.0e-9
        )
        assert gear.tip_tooth_thickness_mm == pytest.approx(
            expected["tip_tooth_thickness_mm"], rel=1.0e-9
        )


def test_assignment_pair_teeth_fill_the_working_pitch_without_backlash() -> None:
    """The two working tooth thicknesses must add up to the working pitch."""
    geometry = gear_pair_geometry(DEFAULT_GEAR_PAIR)

    assert (
        geometry.pinion.working_tooth_thickness_mm + geometry.wheel.working_tooth_thickness_mm
    ) == pytest.approx(geometry.working_circular_pitch_mm, abs=1.0e-12)
    assert (
        geometry.pinion.working_pitch_diameter_mm + geometry.wheel.working_pitch_diameter_mm
    ) == pytest.approx(2.0 * geometry.center_distance_mm, abs=1.0e-12)
    assert geometry.radial_clearance_mm == pytest.approx(0.5, abs=1.0e-12)


def test_assignment_geometry_is_consistent_with_addendum_reduction() -> None:
    geometry = gear_pair_geometry(DEFAULT_GEAR_PAIR)
    pair = DEFAULT_GEAR_PAIR
    reduction = geometry.addendum_reduction_factor

    assert geometry.center_distance_mm > geometry.standard_center_distance_mm
    assert 0.0 < reduction < pair.pinion_profile_shift + pair.wheel_profile_shift
    shifted = (
        (geometry.pinion, pair.pinion_profile_shift),
        (geometry.wheel, pair.wheel_profile_shift),
    )
    for gear, shift in shifted:
        assert gear.addendum_mm == pytest.approx(
            pair.module_mm * (pair.addendum_coefficient + shift - reduction)
        )
        assert gear.dedendum_mm == pytest.approx(
            pair.module_mm * (pair.addendum_coefficient + pair.clearance_coefficient - shift)
        )
        assert gear.full_tooth_height_mm == pytest.approx(gear.addendum_mm + gear.dedendum_mm)


# ---------------------------------------------------------------------------
# Downstream integration and robustness
# ---------------------------------------------------------------------------


def test_tip_diameter_ratio_feeds_tooth_form_factors() -> None:
    geometry = gear_pair_geometry(DEFAULT_GEAR_PAIR)

    y_fa, y_sa = tooth_form_factors(
        geometry.pinion.teeth,
        geometry.pinion.profile_shift,
        tip_diameter_over_module=geometry.pinion.tip_diameter_over_module,
    )
    assert y_fa > 1.0
    assert y_sa > 1.0

    # Without the shortening the tip is larger, so the load arm is larger too.
    y_fa_default, _ = tooth_form_factors(geometry.pinion.teeth, geometry.pinion.profile_shift)
    assert y_fa < y_fa_default


def test_negative_angular_modification_shrinks_center_distance() -> None:
    pair = GearPairParameters(
        module_mm=2.0,
        pinion_teeth=20,
        wheel_teeth=40,
        pressure_angle_deg=20.0,
        pinion_profile_shift=-0.3,
        wheel_profile_shift=-0.3,
        pinion_face_width_mm=40.0,
        wheel_face_width_mm=40.0,
    )
    geometry = gear_pair_geometry(pair)

    assert geometry.working_pressure_angle_rad == pytest.approx(math.radians(16.0916187235813))
    assert geometry.center_distance_mm == pytest.approx(58.6806834597271)
    assert geometry.center_distance_change_factor == pytest.approx(-0.659658270136426)
    assert geometry.addendum_reduction_factor == pytest.approx(0.0596582701364255)


def test_pointed_tip_is_rejected() -> None:
    pair = GearPairParameters(
        module_mm=1.0,
        pinion_teeth=6,
        wheel_teeth=109,
        pressure_angle_deg=20.0,
        pinion_profile_shift=1.0,
        wheel_profile_shift=0.503,
        pinion_face_width_mm=10.0,
        wheel_face_width_mm=10.0,
    )
    with pytest.raises(ValidationError) as excinfo:
        gear_pair_geometry(pair)
    assert excinfo.value.field == "pinion_profile_shift"
    assert excinfo.value.code == "pointed_tip"


def test_tip_inside_base_circle_is_rejected() -> None:
    pair = GearPairParameters(
        module_mm=2.0,
        pinion_teeth=16,
        wheel_teeth=20,
        pressure_angle_deg=20.0,
        pinion_profile_shift=-1.0,
        wheel_profile_shift=1.0,
        pinion_face_width_mm=20.0,
        wheel_face_width_mm=20.0,
        addendum_coefficient=0.5,
    )
    with pytest.raises(ValidationError) as excinfo:
        gear_pair_geometry(pair)
    assert excinfo.value.field == "pinion_profile_shift"
    assert excinfo.value.code == "tip_inside_base"


def test_inverse_involute_reports_a_stalled_iteration(monkeypatch) -> None:
    monkeypatch.setattr("src.core.geometry.MAX_PRESSURE_ANGLE_ITERATIONS", 0)
    with pytest.raises(ValidationError) as excinfo:
        inverse_involute(0.1)
    assert excinfo.value.code == "inverse_involute_not_converged"


def test_geometry_rejects_non_pair_and_is_immutable() -> None:
    with pytest.raises(ValidationError):
        gear_pair_geometry(None)  # type: ignore[arg-type]

    geometry = gear_pair_geometry(DEFAULT_GEAR_PAIR)
    assert isinstance(geometry, GearPairGeometry)
    assert isinstance(geometry.pinion, GearGeometry)
    assert isinstance(geometry.wheel, GearGeometry)
    with pytest.raises(FrozenInstanceError):
        geometry.center_distance_mm = 0.0  # type: ignore[misc]
