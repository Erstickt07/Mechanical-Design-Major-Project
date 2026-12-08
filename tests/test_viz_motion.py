"""Unit tests for the meshing motion time model."""

from __future__ import annotations

import math

import numpy as np
import pytest

from src.core import gear_pair_geometry
from src.data import DEFAULT_GEAR_PAIR, ValidationError
from src.viz.motion import BASE_ANGULAR_SPEED_RAD_S, MeshingMotion
from src.viz.placement import meshing_layout

ASSIGNMENT_PAIR = gear_pair_geometry(DEFAULT_GEAR_PAIR)
RATIO = 109 / 34


@pytest.fixture(scope="module")
def layout():
    return meshing_layout(ASSIGNMENT_PAIR)


@pytest.fixture()
def motion(layout):
    return MeshingMotion(layout)


def test_starts_at_zero_with_the_layout_phase(motion, layout) -> None:
    assert motion.pinion_rotation_rad == 0.0
    assert motion.wheel_rotation_rad == pytest.approx(layout.wheel_phase_rad)
    assert motion.ratio == pytest.approx(RATIO)


def test_advance_uses_the_base_speed(motion) -> None:
    assert motion.advance(0.5) == pytest.approx(BASE_ANGULAR_SPEED_RAD_S * 0.5)
    assert motion.angular_speed_rad_s == pytest.approx(BASE_ANGULAR_SPEED_RAD_S)


def test_wheel_turns_opposite_to_the_pinion(motion) -> None:
    before = motion.wheel_rotation_rad
    motion.advance(1.0)
    after = motion.wheel_rotation_rad
    assert after < before
    assert before - after == pytest.approx(
        motion.pinion_rotation_rad * 34 / 109, rel=1e-12
    )


def test_meshing_phase_is_preserved(motion, layout) -> None:
    for _ in range(5):
        motion.advance(0.37)
        phase = motion.wheel_rotation_rad + motion.pinion_rotation_rad * 34 / 109
        assert phase == pytest.approx(layout.wheel_phase_rad, abs=1e-12)


def test_speed_multiplier_scales_the_angle(layout) -> None:
    slow = MeshingMotion(layout, speed=0.5)
    fast = MeshingMotion(layout, speed=2.0)
    slow.advance(1.0)
    fast.advance(1.0)
    assert fast.pinion_rotation_rad == pytest.approx(
        4.0 * slow.pinion_rotation_rad
    )


def test_speed_can_be_changed_while_running(motion) -> None:
    motion.advance(1.0)
    angle = motion.pinion_rotation_rad
    motion.speed = 2.0
    motion.advance(1.0)
    assert motion.pinion_rotation_rad - angle == pytest.approx(
        2.0 * BASE_ANGULAR_SPEED_RAD_S
    )


def test_advance_accumulates_and_zero_dt_does_nothing(motion) -> None:
    motion.advance(0.2)
    angle = motion.pinion_rotation_rad
    motion.advance(0.0)
    assert motion.pinion_rotation_rad == angle
    motion.advance(0.1)
    assert motion.pinion_rotation_rad == pytest.approx(
        angle + BASE_ANGULAR_SPEED_RAD_S * 0.1
    )


def test_reset_returns_to_the_initial_pose(motion) -> None:
    motion.advance(3.0)
    motion.reset()
    assert motion.pinion_rotation_rad == 0.0
    assert motion.wheel_rotation_rad == pytest.approx(
        motion.current_layout().wheel_phase_rad
    )


def test_display_angle_is_folded(motion) -> None:
    motion.advance(4.0)  # one pinion revolution
    assert motion.pinion_rotation_deg == pytest.approx(0.0, abs=1e-9)
    motion.advance(0.5)
    assert motion.pinion_rotation_deg == pytest.approx(45.0)


def test_current_layout_matches_the_motion(motion, layout) -> None:
    motion.advance(0.8)
    current = motion.current_layout()
    expected = meshing_layout(
        ASSIGNMENT_PAIR,
        profiles=(layout.pinion.profile, layout.wheel.profile),
        pinion_rotation_rad=motion.pinion_rotation_rad,
    )
    assert current.pinion_rotation_rad == pytest.approx(
        motion.pinion_rotation_rad
    )
    assert current.wheel.rotation_rad == pytest.approx(motion.wheel_rotation_rad)
    assert np.allclose(current.pinion.points_mm, expected.pinion.points_mm)
    assert np.allclose(current.wheel.points_mm, expected.wheel.points_mm)
    assert current.pitch_point_mm == layout.pitch_point_mm


def test_current_layout_is_a_rigid_rotation(layout) -> None:
    motion = MeshingMotion(layout)
    motion.advance(1.3)
    current = motion.current_layout()
    # Every point keeps its distance to the pinion centre.
    before = np.linalg.norm(layout.pinion.points_mm, axis=1)
    after = np.linalg.norm(current.pinion.points_mm, axis=1)
    assert np.allclose(np.sort(before), np.sort(after))
    # ... and the centre distance is unchanged.
    assert current.center_distance_mm == pytest.approx(layout.center_distance_mm)


def test_rejects_bad_inputs(layout) -> None:
    with pytest.raises(ValidationError, match="layout"):
        MeshingMotion(object())  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="speed"):
        MeshingMotion(layout, speed=0.0)
    with pytest.raises(ValidationError, match="speed"):
        MeshingMotion(layout, speed=-1.0)
    with pytest.raises(ValidationError, match="base_angular_speed_rad_s"):
        MeshingMotion(layout, base_angular_speed_rad_s=0.0)

    motion = MeshingMotion(layout)
    with pytest.raises(ValidationError, match="dt_s"):
        motion.advance(-0.1)
    with pytest.raises(ValidationError, match="dt_s"):
        motion.advance(math.inf)
    with pytest.raises(ValidationError, match="speed"):
        motion.speed = 0.0


def test_outlines_stay_clear_of_each_other_while_rotating() -> None:
    from matplotlib.path import Path

    from src.core import gear_profiles

    profiles = gear_profiles(ASSIGNMENT_PAIR, points_per_flank=4)
    for step in range(12):
        layout = meshing_layout(
            ASSIGNMENT_PAIR,
            profiles=profiles,
            pinion_rotation_rad=step * math.pi / 6,
        )
        pinion = Path(layout.pinion.points_mm)
        wheel = Path(layout.wheel.points_mm)
        assert not wheel.contains_points(layout.pinion.points_mm).any()
        assert not pinion.contains_points(layout.wheel.points_mm).any()
