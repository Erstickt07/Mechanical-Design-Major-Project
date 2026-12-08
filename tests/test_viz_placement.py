"""Unit tests for placing a meshing gear pair at the working centre distance."""

from __future__ import annotations

import math
from dataclasses import FrozenInstanceError

import numpy as np
import pytest

from src.core import GearPairGeometry, gear_pair_geometry, gear_profiles
from src.data import DEFAULT_GEAR_PAIR, GearPairParameters, ValidationError
from src.viz.placement import (
    GearPlacement,
    MeshingLayout,
    meshing_layout,
    meshing_phase_rad,
)

# ---------------------------------------------------------------------------
# Reference values
# ---------------------------------------------------------------------------

#: Textbook example 10-1 (standard gears).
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

ASSIGNMENT_PAIR = gear_pair_geometry(DEFAULT_GEAR_PAIR)
EXAMPLE_GEOMETRY = gear_pair_geometry(EXAMPLE_PAIR)

GEOMETRIES = [
    pytest.param(EXAMPLE_GEOMETRY, id="example"),
    pytest.param(ASSIGNMENT_PAIR, id="assignment"),
]


def _crossings(points: np.ndarray, center: tuple[float, float], radius: float) -> np.ndarray:
    """Angles where the closed polygon crosses the circle of *radius*."""
    local = points - np.asarray(center, dtype=float)
    starts = local
    ends = np.roll(local, -1, axis=0)
    start_radius = np.hypot(starts[:, 0], starts[:, 1])
    end_radius = np.hypot(ends[:, 0], ends[:, 1])
    mask = (start_radius - radius) * (end_radius - radius) < 0.0
    ratio = (radius - start_radius[mask]) / (end_radius[mask] - start_radius[mask])
    segments = starts[mask] + ratio[:, None] * (ends[mask] - starts[mask])
    return np.arctan2(segments[:, 1], segments[:, 0])


def _contains(points: np.ndarray, point: tuple[float, float]) -> bool:
    """Even-odd point-in-polygon test for a closed polygon."""
    px, py = point
    inside = False
    previous_x, previous_y = points[-1]
    for x, y in points:
        if (y > py) != (previous_y > py):
            crossing_x = (previous_x - x) * (py - y) / (previous_y - y) + x
            if px < crossing_x:
                inside = not inside
        previous_x, previous_y = x, y
    return inside


def _bracket(angles: np.ndarray, target: float) -> tuple[float, float]:
    """Crossings immediately below and above *target* around the circle."""
    two_pi = 2.0 * math.pi
    ordered = sorted(float(angle) % two_pi for angle in angles)
    below = max((angle for angle in ordered if angle < target), default=ordered[-1] - two_pi)
    above = min((angle for angle in ordered if angle > target), default=ordered[0] + two_pi)
    return below, above


# ---------------------------------------------------------------------------
# Phase
# ---------------------------------------------------------------------------


class TestMeshingPhase:
    def test_wheel_space_faces_the_pinion(self) -> None:
        # A tooth space is centred on pi/z2 before rotation; rotating the wheel
        # by pi - pi/z2 puts that space on the line of centres (angle pi).
        assert meshing_phase_rad(109) == pytest.approx(math.pi - math.pi / 109, abs=1e-15)
        assert meshing_phase_rad(24) == pytest.approx(math.pi - math.pi / 24, abs=1e-15)

    @pytest.mark.parametrize("teeth", [0, -3, 2.5, True])
    def test_rejects_invalid_tooth_count(self, teeth: object) -> None:
        with pytest.raises(ValidationError, match="wheel_teeth"):
            meshing_phase_rad(teeth)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------


class TestMeshingLayout:
    @pytest.mark.parametrize("pair", GEOMETRIES)
    def test_centres_sit_at_the_working_centre_distance(self, pair: GearPairGeometry) -> None:
        layout = meshing_layout(pair)
        assert layout.pinion.center_mm == (0.0, 0.0)
        assert layout.wheel.center_mm == (pair.center_distance_mm, 0.0)
        assert math.dist(layout.pinion.center_mm, layout.wheel.center_mm) == pytest.approx(
            pair.center_distance_mm
        )

    @pytest.mark.parametrize("pair", GEOMETRIES)
    def test_pinion_points_are_the_profile_points(self, pair: GearPairGeometry) -> None:
        layout = meshing_layout(pair)
        assert np.array_equal(layout.pinion.points_mm, layout.pinion.profile.to_array())

    @pytest.mark.parametrize("pair", GEOMETRIES)
    def test_wheel_points_are_the_rotated_profile(self, pair: GearPairGeometry) -> None:
        layout = meshing_layout(pair)
        source = layout.wheel.profile.to_array()
        cosine = math.cos(layout.wheel.rotation_rad)
        sine = math.sin(layout.wheel.rotation_rad)
        expected = np.column_stack(
            (
                source[:, 0] * cosine - source[:, 1] * sine + layout.wheel.center_mm[0],
                source[:, 0] * sine + source[:, 1] * cosine + layout.wheel.center_mm[1],
            )
        )
        assert np.allclose(layout.wheel.points_mm, expected, atol=1e-12)

    @pytest.mark.parametrize("pair", GEOMETRIES)
    def test_pitch_circles_are_tangent_at_the_pitch_point(
        self, pair: GearPairGeometry
    ) -> None:
        layout = meshing_layout(pair)
        pinion_distance = math.dist(layout.pitch_point_mm, layout.pinion.center_mm)
        wheel_distance = math.dist(layout.pitch_point_mm, layout.wheel.center_mm)
        assert pinion_distance == pytest.approx(pair.pinion.working_pitch_diameter_mm / 2.0)
        assert wheel_distance == pytest.approx(pair.wheel.working_pitch_diameter_mm / 2.0)
        assert pinion_distance + wheel_distance == pytest.approx(pair.center_distance_mm, abs=1e-12)
        assert layout.pitch_point_mm[1] == pytest.approx(0.0, abs=1e-15)

    @pytest.mark.parametrize("pair", GEOMETRIES)
    def test_pinion_tooth_covers_the_pitch_point(self, pair: GearPairGeometry) -> None:
        layout = meshing_layout(pair)
        assert _contains(layout.pinion.points_mm, layout.pitch_point_mm)

    @pytest.mark.parametrize("pair", GEOMETRIES)
    def test_wheel_space_does_not_cover_the_pitch_point(self, pair: GearPairGeometry) -> None:
        layout = meshing_layout(pair)
        assert not _contains(layout.wheel.points_mm, layout.pitch_point_mm)

    @pytest.mark.parametrize("pair", GEOMETRIES)
    def test_pitch_crossings_are_symmetric_about_the_line_of_centres(
        self, pair: GearPairGeometry
    ) -> None:
        layout = meshing_layout(pair)
        pinion_radius = pair.pinion.working_pitch_diameter_mm / 2.0
        wheel_radius = pair.wheel.working_pitch_diameter_mm / 2.0

        pinion_crossings = _crossings(
            layout.pinion.points_mm, layout.pinion.center_mm, pinion_radius
        )
        wheel_crossings = _crossings(layout.wheel.points_mm, layout.wheel.center_mm, wheel_radius)
        assert len(pinion_crossings) == 2 * pair.pinion.teeth
        assert len(wheel_crossings) == 2 * pair.wheel.teeth

        pinion_below, pinion_above = _bracket(pinion_crossings, 0.0)
        assert (pinion_below + pinion_above) / 2.0 == pytest.approx(0.0, abs=1e-12)

        wheel_below, wheel_above = _bracket(wheel_crossings, math.pi)
        assert (wheel_below + wheel_above) / 2.0 == pytest.approx(math.pi, abs=1e-12)

    @pytest.mark.parametrize("pair", GEOMETRIES)
    def test_all_points_lie_between_root_and_tip(self, pair: GearPairGeometry) -> None:
        layout = meshing_layout(pair)
        for placement in (layout.pinion, layout.wheel):
            local = placement.points_mm - np.asarray(placement.center_mm)
            radii = np.hypot(local[:, 0], local[:, 1])
            assert radii.min() == pytest.approx(
                placement.geometry.root_diameter_mm / 2.0, abs=1e-9
            )
            assert radii.max() == pytest.approx(
                placement.geometry.tip_diameter_mm / 2.0, abs=1e-9
            )

    @pytest.mark.parametrize("pair", GEOMETRIES)
    def test_pinion_rotation_drives_the_wheel(self, pair: GearPairGeometry) -> None:
        base = meshing_layout(pair)
        driven = meshing_layout(pair, pinion_rotation_rad=0.37)
        expected = base.wheel_phase_rad - 0.37 * pair.pinion.teeth / pair.wheel.teeth
        assert driven.pinion.rotation_rad == pytest.approx(0.37)
        assert driven.wheel.rotation_rad == pytest.approx(expected, abs=1e-15)

    @pytest.mark.parametrize("pair", GEOMETRIES)
    def test_points_are_read_only(self, pair: GearPairGeometry) -> None:
        layout = meshing_layout(pair)
        with pytest.raises(ValueError):
            layout.pinion.points_mm[0, 0] = 0.0


def test_layout_is_frozen() -> None:
    layout = meshing_layout(ASSIGNMENT_PAIR)
    with pytest.raises(FrozenInstanceError):
        layout.pitch_point_mm = (0.0, 0.0)  # type: ignore[misc]
    assert isinstance(layout.pinion, GearPlacement)
    assert isinstance(layout, MeshingLayout)


def test_accepts_presampled_profiles() -> None:
    profiles = gear_profiles(ASSIGNMENT_PAIR, points_per_flank=4, arc_step_deg=10.0)
    layout = meshing_layout(ASSIGNMENT_PAIR, profiles)
    assert len(layout.pinion.points_mm) == len(profiles[0].points)
    assert np.array_equal(
        layout.pinion.points_mm, np.asarray(profiles[0].points, dtype=float)
    )


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def test_rejects_non_pair() -> None:
    with pytest.raises(ValidationError, match="gear_pair"):
        meshing_layout(DEFAULT_GEAR_PAIR)  # type: ignore[arg-type]


def test_rejects_profiles_of_another_pair() -> None:
    profiles = gear_profiles(EXAMPLE_GEOMETRY)
    with pytest.raises(ValidationError, match="profiles"):
        meshing_layout(ASSIGNMENT_PAIR, profiles)


def test_rejects_bad_profiles_argument() -> None:
    with pytest.raises(ValidationError, match="profiles"):
        meshing_layout(ASSIGNMENT_PAIR, ())  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="profiles"):
        meshing_layout(ASSIGNMENT_PAIR, (object(), object()))  # type: ignore[arg-type]


def test_rejects_non_finite_rotation() -> None:
    with pytest.raises(ValidationError, match="pinion_rotation_rad"):
        meshing_layout(ASSIGNMENT_PAIR, pinion_rotation_rad=float("nan"))
