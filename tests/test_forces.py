"""Unit tests for the nominal tooth forces of a spur gear pair."""

from __future__ import annotations

import math
from dataclasses import FrozenInstanceError

import pytest

from src.core import (
    GearPairGeometry,
    gear_pair_geometry,
    mesh_forces,
    normal_force,
    radial_force,
    tangential_force,
)
from src.data import (
    DEFAULT_GEAR_PAIR,
    GearPairParameters,
    OperatingConditions,
    ValidationError,
)

# ---------------------------------------------------------------------------
# Reference values
# ---------------------------------------------------------------------------

#: Textbook example 10-1: standard gears, ``P = 11 kW``, ``n1 = 970 r/min``.
EXAMPLE_PAIR = gear_pair_geometry(
    GearPairParameters(
        module_mm=2.0,
        pinion_teeth=24,
        wheel_teeth=77,
        pressure_angle_deg=20.0,
        pinion_profile_shift=0.0,
        wheel_profile_shift=0.0,
        pinion_face_width_mm=20.0,
        wheel_face_width_mm=20.0,
    )
)
EXAMPLE_OPERATING = OperatingConditions(power_kw=11.0, pinion_speed_rpm=970.0)

#: Textbook read-offs: ``T1 = 1.083e5 N*mm``, ``Ft = 3.428e3 N`` on ``d1t = 63.177 mm``.
EXAMPLE_T1_NMM = 1.083e5
EXAMPLE_TRIAL_DIAMETER_MM = 63.177
EXAMPLE_FT_N = 3.428e3

#: Assignment pair with ``P = 10 kW``, ``n1 = 960 r/min`` (``alpha' = 21.988 deg``).
ASSIGNMENT_OPERATING = OperatingConditions(power_kw=10.0, pinion_speed_rpm=960.0)


def _assignment_forces(**kwargs: object) -> object:
    return mesh_forces(DEFAULT_GEAR_PAIR, ASSIGNMENT_OPERATING, **kwargs)


def _cross_z(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


# ---------------------------------------------------------------------------
# Scalar formulas
# ---------------------------------------------------------------------------


class TestScalarFormulas:
    def test_torque_follows_textbook_9_55e6(self) -> None:
        assert EXAMPLE_OPERATING.nominal_torque_nmm == pytest.approx(108298.97, rel=1e-5)
        assert EXAMPLE_OPERATING.nominal_torque_nmm == pytest.approx(EXAMPLE_T1_NMM, rel=1e-3)

    def test_tangential_force_matches_example_10_1(self) -> None:
        ft = tangential_force(108298.97, EXAMPLE_TRIAL_DIAMETER_MM)
        assert ft == pytest.approx(EXAMPLE_FT_N, rel=1e-3)

    def test_radial_and_normal_force_from_pressure_angle(self) -> None:
        alpha = math.radians(20.0)
        ft = 3428.0
        assert radial_force(ft, alpha) == pytest.approx(ft * math.tan(alpha))
        assert normal_force(ft, alpha) == pytest.approx(ft / math.cos(alpha))

    def test_resultant_of_components_is_normal_force(self) -> None:
        alpha = math.radians(21.988)
        ft = 2887.15
        assert math.hypot(ft, radial_force(ft, alpha)) == pytest.approx(normal_force(ft, alpha))


# ---------------------------------------------------------------------------
# Magnitudes
# ---------------------------------------------------------------------------


class TestMagnitudes:
    def test_standard_pair_reduces_to_textbook_form(self) -> None:
        forces = mesh_forces(EXAMPLE_PAIR, EXAMPLE_OPERATING)
        assert forces.tangential_n == pytest.approx(2 * 108298.97 / 48.0)
        assert forces.radial_n == pytest.approx(forces.tangential_n * math.tan(math.radians(20.0)))
        assert forces.normal_n == pytest.approx(forces.tangential_n / math.cos(math.radians(20.0)))

    def test_standard_pair_working_equals_reference_circle(self) -> None:
        forces = mesh_forces(EXAMPLE_PAIR, EXAMPLE_OPERATING)
        for field in (
            "pitch_diameter_mm",
            "pressure_angle_rad",
            "tangential_n",
            "radial_n",
            "normal_n",
        ):
            assert getattr(forces.working, field) == pytest.approx(getattr(forces.reference, field))

    def test_assignment_pair_textbook_values(self) -> None:
        forces = _assignment_forces()
        reference = forces.reference
        assert forces.pinion_torque_nmm == pytest.approx(99479.17, rel=1e-6)
        assert reference.pitch_diameter_mm == pytest.approx(68.0)
        assert reference.pressure_angle_rad == pytest.approx(math.radians(20.0))
        assert reference.tangential_n == pytest.approx(2925.86, rel=1e-5)
        assert reference.radial_n == pytest.approx(1064.93, rel=1e-5)
        assert reference.normal_n == pytest.approx(3113.63, rel=1e-5)
        # These are the flat convenience accessors.
        assert forces.tangential_n == reference.tangential_n
        assert forces.radial_n == reference.radial_n
        assert forces.normal_n == reference.normal_n

    def test_assignment_pair_working_values(self) -> None:
        working = _assignment_forces().working
        assert working.pressure_angle_rad == pytest.approx(math.radians(21.98825), rel=1e-5)
        assert working.pitch_diameter_mm == pytest.approx(68.91169, rel=1e-6)
        assert working.tangential_n == pytest.approx(2887.15, rel=1e-5)
        assert working.radial_n == pytest.approx(1165.80, rel=1e-5)
        assert working.normal_n == pytest.approx(3113.63, rel=1e-5)

    def test_normal_force_is_the_same_on_both_circles(self) -> None:
        forces = _assignment_forces()
        assert forces.working.normal_n == pytest.approx(forces.reference.normal_n)
        # ``Fn = 2 T1 / db1``: fixed by the base circle, independent of the shift.
        base_diameter = gear_pair_geometry(DEFAULT_GEAR_PAIR).pinion.base_diameter_mm
        assert forces.normal_n == pytest.approx(2 * forces.pinion_torque_nmm / base_diameter)

    def test_working_components_are_smaller_tangential_and_larger_radial(self) -> None:
        forces = _assignment_forces()
        assert forces.working.tangential_n < forces.reference.tangential_n
        assert forces.working.radial_n > forces.reference.radial_n
        # About 1.3 % and 9 % for the assignment pair.
        assert forces.working.tangential_n / forces.reference.tangential_n == pytest.approx(
            0.9868, abs=2e-4
        )
        assert forces.working.radial_n / forces.reference.radial_n == pytest.approx(
            1.0937, abs=2e-3
        )

    def test_forces_scale_with_power(self) -> None:
        double = mesh_forces(
            DEFAULT_GEAR_PAIR, OperatingConditions(power_kw=20.0, pinion_speed_rpm=960.0)
        )
        single = _assignment_forces()
        assert double.tangential_n == pytest.approx(2 * single.tangential_n)
        assert double.working.normal_n == pytest.approx(2 * single.working.normal_n)

    def test_wheel_torque_and_speed(self) -> None:
        forces = _assignment_forces()
        geometry = gear_pair_geometry(DEFAULT_GEAR_PAIR)
        assert forces.transmission_ratio == pytest.approx(geometry.transmission_ratio)
        assert forces.wheel_torque_nmm == pytest.approx(
            forces.pinion_torque_nmm * geometry.transmission_ratio
        )
        assert forces.wheel_speed_rpm == pytest.approx(960.0 / geometry.transmission_ratio)

    def test_geometry_object_and_parameters_agree(self) -> None:
        geometry = gear_pair_geometry(DEFAULT_GEAR_PAIR)
        assert isinstance(geometry, GearPairGeometry)
        assert mesh_forces(geometry, ASSIGNMENT_OPERATING) == _assignment_forces()


# ---------------------------------------------------------------------------
# Directions (checked on both component sets)
# ---------------------------------------------------------------------------


@pytest.fixture(params=["reference", "working"])
def components(request: pytest.FixtureRequest) -> object:
    return getattr(_assignment_forces(), request.param)


class TestDirections:
    def test_clockwise_pinion_load_opposes_rotation(self, components: object) -> None:
        forces = _assignment_forces(pinion_clockwise=True)
        assert forces.pinion_rotation_vector == (0.0, 0.0, -1.0)
        assert components.tangential_on_pinion == (0.0, 1.0)
        torque_z = _cross_z(
            *components.pitch_point_mm,
            components.tangential_n * components.tangential_on_pinion[0],
            components.tangential_n * components.tangential_on_pinion[1],
        )
        assert torque_z > 0  # opposite to the clockwise (-z) rotation

    def test_counter_clockwise_pinion_flips_tangential_direction(self) -> None:
        forces = _assignment_forces(pinion_clockwise=False)
        assert forces.pinion_rotation_vector == (0.0, 0.0, 1.0)
        assert forces.wheel_rotation_vector == (0.0, 0.0, -1.0)
        for components in (forces.reference, forces.working):
            assert components.tangential_on_pinion == (0.0, -1.0)

    def test_rotation_sense_does_not_change_magnitudes(self) -> None:
        cw = _assignment_forces(pinion_clockwise=True)
        ccw = _assignment_forces(pinion_clockwise=False)
        for field in ("tangential_n", "radial_n", "normal_n", "pinion_torque_nmm"):
            assert getattr(cw, field) == getattr(ccw, field)

    def test_radial_force_points_to_each_gear_centre(self, components: object) -> None:
        assert components.radial_on_pinion == (-1.0, 0.0)
        assert components.radial_on_wheel == (1.0, 0.0)

    def test_wheel_forces_are_the_reaction(self, components: object) -> None:
        for kind in ("tangential", "radial", "normal"):
            on_pinion = getattr(components, f"{kind}_on_pinion")
            on_wheel = getattr(components, f"{kind}_on_wheel")
            assert on_wheel == pytest.approx((-on_pinion[0], -on_pinion[1]))
            # A negated zero must not leak into the GUI as "-0.0".
            assert all(not (c == 0.0 and math.copysign(1.0, c) < 0.0) for c in on_wheel)

    def test_normal_force_is_unit_vector_and_resultant(self, components: object) -> None:
        nx, ny = components.normal_on_pinion
        assert math.hypot(nx, ny) == pytest.approx(1.0)
        rx, ry = components.radial_on_pinion
        tx, ty = components.tangential_on_pinion
        expected = (
            components.radial_n * rx + components.tangential_n * tx,
            components.radial_n * ry + components.tangential_n * ty,
        )
        assert (components.normal_n * nx, components.normal_n * ny) == pytest.approx(expected)

    def test_normal_force_makes_pressure_angle_with_tangent(self, components: object) -> None:
        _, ny = components.normal_on_pinion
        # Angle between the normal force and the common tangent (y axis).
        assert math.degrees(math.acos(abs(ny))) == pytest.approx(
            math.degrees(components.pressure_angle_rad)
        )
        assert components.line_of_action_angle_deg == pytest.approx(
            90.0 + math.degrees(components.pressure_angle_rad)
        )

    def test_working_line_of_action_is_tangent_to_both_base_circles(self) -> None:
        forces = _assignment_forces()
        geometry = gear_pair_geometry(DEFAULT_GEAR_PAIR)
        px, py = forces.working.pitch_point_mm
        nx, ny = forces.working.normal_on_pinion
        # Distance from a centre (cx, 0) to the line through P with direction n.
        wheel_centre = geometry.center_distance_mm
        pinion_distance = abs(_cross_z(px, py, nx, ny))
        wheel_distance = abs(_cross_z(px - wheel_centre, py, nx, ny))
        assert pinion_distance == pytest.approx(geometry.pinion.base_diameter_mm / 2.0)
        assert wheel_distance == pytest.approx(geometry.wheel.base_diameter_mm / 2.0)

    def test_pitch_point_lies_on_working_pitch_circle(self, components: object) -> None:
        geometry = gear_pair_geometry(DEFAULT_GEAR_PAIR)
        assert components.pitch_point_mm == pytest.approx(
            (geometry.pinion.working_pitch_diameter_mm / 2.0, 0.0)
        )


# ---------------------------------------------------------------------------
# Data surface
# ---------------------------------------------------------------------------


class TestDataSurface:
    def test_is_frozen(self) -> None:
        forces = _assignment_forces()
        with pytest.raises(FrozenInstanceError):
            forces.pinion_torque_nmm = 0.0  # type: ignore[misc]
        with pytest.raises(FrozenInstanceError):
            forces.reference.tangential_n = 0.0  # type: ignore[misc]

    def test_components_selects_a_circle(self) -> None:
        forces = _assignment_forces()
        assert forces.components("reference") is forces.reference
        assert forces.components("working") is forces.working
        with pytest.raises(ValidationError):
            forces.components("pitch")

    def test_as_dict_exposes_everything_the_gui_needs(self) -> None:
        data = _assignment_forces().as_dict()
        for key in (
            "pinion_torque_nmm",
            "tangential_n",
            "radial_n",
            "normal_n",
            "reference",
            "working",
        ):
            assert key in data
        assert data["tangential_n"] == data["reference"]["tangential_n"]
        assert data["reference"]["pressure_angle_deg"] == pytest.approx(20.0)
        assert data["working"]["pressure_angle_deg"] == pytest.approx(21.98825, rel=1e-5)
        assert isinstance(data["working"]["pitch_point_mm"], tuple)

    def test_rejects_wrong_types(self) -> None:
        with pytest.raises(ValidationError):
            mesh_forces("24/109", ASSIGNMENT_OPERATING)
        with pytest.raises(ValidationError):
            mesh_forces(DEFAULT_GEAR_PAIR, {"power_kw": 10.0})
