"""Unit tests for the closed 2D involute gear profile."""

from __future__ import annotations

import math
from dataclasses import FrozenInstanceError

import pytest

from src.core import (
    GearProfile,
    gear_pair_geometry,
    gear_profile,
    gear_profiles,
    involute_point,
    rotate_points,
    tooth_half_angle_rad,
)
from src.data import DEFAULT_GEAR_PAIR, GearPairParameters, ValidationError

# ---------------------------------------------------------------------------
# Reference values
# ---------------------------------------------------------------------------

#: Textbook example 10-1 (standard gears, ``x = 0``), root below the base circle.
EXAMPLE_PAIR = GearPairParameters(
    module_mm=2.0,
    pinion_teeth=24,
    wheel_teeth=77,
    pressure_angle_deg=20.0,
    pinion_profile_shift=0.0,
    wheel_profile_shift=0.0,
    pinion_face_width_mm=20.0,
    wheel_face_width_mm=20.0,
)

ASSIGNMENT_GEOMETRY = gear_pair_geometry(DEFAULT_GEAR_PAIR)
EXAMPLE_GEOMETRY = gear_pair_geometry(EXAMPLE_PAIR)


def _radius(point: tuple[float, float]) -> float:
    return math.hypot(*point)


def _signed_area(points: list[tuple[float, float]]) -> float:
    total = 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1], strict=True):
        total += x0 * y1 - x1 * y0
    return total / 2.0


def _angle_from_tooth_centre(angle: float, pitch: float) -> float:
    """Signed angle of *angle* relative to the nearest tooth centre (multiples of the pitch)."""
    return (angle + pitch / 2.0) % pitch - pitch / 2.0


def _tip_clusters(points: list[tuple[float, float]], tip_radius: float) -> int:
    """Number of separate runs of points on the tip circle (one per tooth)."""
    on_tip = [math.isclose(_radius(p), tip_radius, abs_tol=1e-9) for p in points]
    runs = sum(1 for a, b in zip(on_tip[1:] + on_tip[:1], on_tip, strict=True) if b and not a)
    return runs


# ---------------------------------------------------------------------------
# Involute basics
# ---------------------------------------------------------------------------


class TestInvolutePoint:
    def test_start_is_on_base_circle(self) -> None:
        assert involute_point(10.0, 0.0) == pytest.approx((10.0, 0.0))

    def test_point_radius_and_angle(self) -> None:
        # r = rb sqrt(1 + t^2), polar angle = t - atan(t)
        base, t = 31.95, 0.4
        x, y = involute_point(base, t)
        assert math.hypot(x, y) == pytest.approx(base * math.sqrt(1.0 + t * t))
        assert math.atan2(y, x) == pytest.approx(t - math.atan(t))

    def test_rejects_non_positive_radius(self) -> None:
        with pytest.raises(ValidationError):
            involute_point(0.0, 0.1)


class TestToothHalfAngle:
    @pytest.mark.parametrize(
        ("geometry", "radius_of", "expected_of"),
        [
            ("pinion", "reference_diameter_mm", "tooth_thickness_mm"),
            ("wheel", "reference_diameter_mm", "tooth_thickness_mm"),
        ],
    )
    def test_reference_circle(self, geometry: str, radius_of: str, expected_of: str) -> None:
        gear = getattr(ASSIGNMENT_GEOMETRY, geometry)
        half_angle = tooth_half_angle_rad(gear, gear.reference_diameter_mm / 2.0)
        assert 2.0 * half_angle * gear.reference_diameter_mm / 2.0 == pytest.approx(
            getattr(gear, expected_of)
        )

    @pytest.mark.parametrize("geometry", ["pinion", "wheel"])
    def test_tip_circle(self, geometry: str) -> None:
        gear = getattr(ASSIGNMENT_GEOMETRY, geometry)
        half_angle = tooth_half_angle_rad(gear, gear.tip_diameter_mm / 2.0)
        assert 2.0 * half_angle * gear.tip_diameter_mm / 2.0 == pytest.approx(
            gear.tip_tooth_thickness_mm
        )

    def test_rejects_radius_below_base_circle(self) -> None:
        gear = ASSIGNMENT_GEOMETRY.pinion
        with pytest.raises(ValidationError, match="radius_mm"):
            tooth_half_angle_rad(gear, gear.base_diameter_mm / 2.0 - 0.1)


class TestRotatePoints:
    def test_quarter_turn(self) -> None:
        rotated = rotate_points([(1.0, 0.0), (0.0, 1.0)], math.pi / 2.0)
        assert rotated[0] == pytest.approx((0.0, 1.0))
        assert rotated[1] == pytest.approx((-1.0, 0.0))


# ---------------------------------------------------------------------------
# Profile structure
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("geometry", [ASSIGNMENT_GEOMETRY, EXAMPLE_GEOMETRY])
@pytest.mark.parametrize("side", ["pinion", "wheel"])
def test_profile_is_closed_and_counter_clockwise(geometry, side: str) -> None:
    gear = getattr(geometry, side)
    profile = gear_profile(gear)
    points = list(profile.points)

    assert isinstance(profile, GearProfile)
    assert profile.geometry is gear
    assert profile.teeth == gear.teeth
    # No repeated closing point, no duplicate consecutive points.
    for a, b in zip(points, points[1:] + points[:1], strict=True):
        assert math.dist(a, b) > 1e-6
    # Exactly one tip run per tooth.
    assert _tip_clusters(points, profile.tip_radius_mm) == gear.teeth
    # Counter-clockwise: positive area, smaller than the tip disc.
    area = _signed_area(points)
    assert area > 0.0
    assert area < math.pi * profile.tip_radius_mm**2
    # Radii stay between the root and tip circles.
    radii = [_radius(p) for p in points]
    assert min(radii) == pytest.approx(profile.root_radius_mm, abs=1e-9)
    assert max(radii) == pytest.approx(profile.tip_radius_mm, abs=1e-9)


def test_teeth_are_rotated_copies() -> None:
    profile = gear_profile(ASSIGNMENT_GEOMETRY.pinion)
    points = list(profile.points)
    per_tooth = len(points) // profile.teeth
    assert len(points) == per_tooth * profile.teeth
    pitch = 2.0 * math.pi / profile.teeth
    for k in range(1, profile.teeth):
        rotated = rotate_points(points[:per_tooth], k * pitch)
        for a, b in zip(rotated, points[k * per_tooth : (k + 1) * per_tooth], strict=True):
            assert math.dist(a, b) < 1e-9


def test_profile_matches_tooth_thickness_on_reference_and_tip_circle() -> None:
    gear = ASSIGNMENT_GEOMETRY.pinion
    profile = gear_profile(gear, points_per_flank=200)
    radii = [_radius(p) for p in profile.points]
    angles = [math.atan2(p[1], p[0]) for p in profile.points]
    for radius, expected in (
        (gear.reference_diameter_mm / 2.0, gear.tooth_thickness_mm),
        (gear.tip_diameter_mm / 2.0, gear.tip_tooth_thickness_mm),
    ):
        # Right flank of the tooth on the +x axis: the sample whose angle is
        # closest to Theta(radius); the flank angle is linear in radius locally.
        flank_angle = tooth_half_angle_rad(gear, radius)
        samples = [
            (r, a)
            for r, a in zip(radii, angles, strict=True)
            if abs(r - radius) < 0.5 and abs(a - flank_angle) < 0.02
        ]
        below = max(s for s in samples if s[0] <= radius)
        above = min(s for s in samples if s[0] >= radius)
        if below[0] == above[0]:
            angle = below[1]
        else:
            (r0, a0), (r1, a1) = below, above
            angle = a0 + (a1 - a0) * (radius - r0) / (r1 - r0)
        assert 2.0 * angle * radius == pytest.approx(expected, rel=1e-4)


def test_root_below_base_circle_uses_radial_line() -> None:
    gear = EXAMPLE_GEOMETRY.pinion
    assert gear.root_diameter_mm < gear.base_diameter_mm
    profile = gear_profile(gear, root_fillet_radius_mm=0.0)
    # Below the base circle the flank is a radial line at the constant angle
    # +/-Theta(rb); every point below the base circle must sit on one of them.
    base = gear.base_diameter_mm / 2.0
    half_angle = tooth_half_angle_rad(gear, base)
    pitch = 2.0 * math.pi / gear.teeth
    root = profile.root_radius_mm
    below = [p for p in profile.points if root + 1e-9 < _radius(p) < base - 1e-9]
    assert below
    for p in below:
        relative = _angle_from_tooth_centre(math.atan2(p[1], p[0]), pitch)
        assert math.isclose(abs(relative), half_angle, abs_tol=1e-9)


def test_gear_profiles_builds_both_gears() -> None:
    pinion, wheel = gear_profiles(ASSIGNMENT_GEOMETRY, points_per_flank=6, arc_step_deg=5.0)
    assert pinion.geometry is ASSIGNMENT_GEOMETRY.pinion
    assert wheel.geometry is ASSIGNMENT_GEOMETRY.wheel
    assert len(pinion.points) < len(gear_profile(ASSIGNMENT_GEOMETRY.pinion).points)


# ---------------------------------------------------------------------------
# Root fillet
# ---------------------------------------------------------------------------


def test_default_fillet_radius() -> None:
    profile = gear_profile(ASSIGNMENT_GEOMETRY.pinion)
    assert profile.root_fillet_radius_mm == pytest.approx(
        0.38 * ASSIGNMENT_GEOMETRY.pinion.module_mm
    )


def test_zero_fillet_leaves_a_sharp_root() -> None:
    gear = ASSIGNMENT_GEOMETRY.pinion
    profile = gear_profile(gear, root_fillet_radius_mm=0.0)
    assert profile.root_fillet_radius_mm == 0.0
    # Every point off the root circle lies on an involute flank: its polar
    # angle is +/-Theta(r) (modulo the pitch) around the nearest tooth centre.
    root = profile.root_radius_mm
    pitch = 2.0 * math.pi / gear.teeth
    flank_points = [
        p for p in profile.points if root + 1e-9 < _radius(p) < profile.tip_radius_mm - 1e-9
    ]
    assert flank_points
    for p in flank_points:
        half_angle = tooth_half_angle_rad(gear, _radius(p))
        relative = _angle_from_tooth_centre(math.atan2(p[1], p[0]), pitch)
        assert math.isclose(abs(relative), half_angle, abs_tol=1e-9)


def test_fillet_is_tangent_to_root_circle_and_flank() -> None:
    gear = ASSIGNMENT_GEOMETRY.pinion
    radius = 0.6
    profile = gear_profile(gear, root_fillet_radius_mm=radius, arc_step_deg=0.5)
    assert profile.root_fillet_radius_mm == radius
    points = list(profile.points)
    root = profile.root_radius_mm
    checked = 0
    for i, p in enumerate(points):
        # A root-circle point followed by a point above the root circle is the
        # tangent point of a fillet; the fillet centre lies on the same ray at
        # distance rf + radius.
        if not (
            math.isclose(_radius(p), root, abs_tol=1e-9) and _radius(points[i + 1]) > root + 1e-9
        ):
            continue
        scale = (root + radius) / root
        centre = (p[0] * scale, p[1] * scale)
        run = 0
        for q in points[i + 1 :]:
            if not math.isclose(math.dist(q, centre), radius, abs_tol=1e-9):
                break
            run += 1
        assert run >= 2
        checked += 1
    assert checked == gear.teeth


def test_fillet_is_reduced_when_the_space_is_too_narrow() -> None:
    gear = ASSIGNMENT_GEOMETRY.pinion
    wide = gear_profile(gear, root_fillet_radius_mm=0.76)
    cramped = gear_profile(gear, root_fillet_radius_mm=5.0)
    assert wide.root_fillet_radius_mm == 0.76
    assert 0.0 < cramped.root_fillet_radius_mm < 5.0


# ---------------------------------------------------------------------------
# Validation and immutability
# ---------------------------------------------------------------------------


def test_profile_is_frozen() -> None:
    profile = gear_profile(ASSIGNMENT_GEOMETRY.pinion)
    with pytest.raises(FrozenInstanceError):
        profile.points = ()  # type: ignore[misc]


@pytest.mark.parametrize(
    ("kwargs", "field"),
    [
        ({"points_per_flank": 1}, "points_per_flank"),
        ({"points_per_flank": 2.5}, "points_per_flank"),
        ({"arc_step_deg": 0.0}, "arc_step_deg"),
        ({"root_fillet_radius_mm": -0.1}, "root_fillet_radius_mm"),
    ],
)
def test_invalid_settings(kwargs: dict, field: str) -> None:
    with pytest.raises(ValidationError, match=field):
        gear_profile(ASSIGNMENT_GEOMETRY.pinion, **kwargs)


def test_rejects_non_geometry() -> None:
    with pytest.raises(ValidationError, match="gear"):
        gear_profile(DEFAULT_GEAR_PAIR)  # type: ignore[arg-type]


def test_to_array_shape() -> None:
    profile = gear_profile(ASSIGNMENT_GEOMETRY.pinion, points_per_flank=4, arc_step_deg=10.0)
    array = profile.to_array()
    assert array.shape == (len(profile.points), 2)
    assert array.dtype.kind == "f"
