"""Placement of a meshing spur gear pair in a common drawing frame.

The geometry and profile modules describe each gear on its own: the centre is
the origin and a tooth is centred on the positive x axis.  A drawing, a DXF
export and the meshing animation all need the two outlines in one frame:

    pinion centre at the origin,  wheel centre at ``(a', 0)``,

where ``a'`` is the working centre distance of the pair.  The wheel is also
rotated so that one of its tooth spaces faces the pinion.  Together with the
backlash-free condition ``s1' + s2' = p'`` already enforced by
:mod:`src.core.geometry`, that centres the pinion tooth in the wheel space.

The wheel phase follows from the profile construction.  A tooth is centred on
angle zero, so the nearest tooth space is centred on ``pi / z2``; rotating that
space onto the line of centres (angle ``pi``) gives

    phi = pi - pi / z2.

A pinion rotation ``theta1`` (counter-clockwise) turns the wheel by
``-theta1 z1 / z2`` (clockwise), the pure-rolling relation of the two working
pitch circles.  The drawing uses ``theta1 = 0``; the animation advances it and
keeps the mesh because the relation holds for every angle.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, pi, sin
from typing import Sequence

import numpy as np

from src.core.geometry import GearGeometry, GearPairGeometry
from src.core.profile import GearProfile, gear_profiles
from src.data.constants import MIN_TEETH
from src.data.errors import ValidationError
from src.data.validation import finite_number, integer

#: A point in the drawing plane, in millimetres.
Point = tuple[float, float]


@dataclass(frozen=True, slots=True)
class GearPlacement:
    """One gear outline placed in the common drawing frame."""

    geometry: GearGeometry
    profile: GearProfile
    center_mm: Point
    rotation_rad: float
    points_mm: np.ndarray

    @property
    def pitch_radius_mm(self) -> float:
        """Radius of the working pitch circle this gear rolls on."""
        return self.geometry.working_pitch_diameter_mm / 2.0

    @property
    def tip_radius_mm(self) -> float:
        """Radius of the tip circle used for the view extents."""
        return self.geometry.tip_diameter_mm / 2.0


@dataclass(frozen=True, slots=True)
class MeshingLayout:
    """Both gears of a pair in one frame, tangent at the pitch point."""

    pair: GearPairGeometry
    pinion: GearPlacement
    wheel: GearPlacement
    pitch_point_mm: Point
    wheel_phase_rad: float

    @property
    def center_distance_mm(self) -> float:
        """Working centre distance ``a'`` between the two gear centres."""
        return self.pair.center_distance_mm

    @property
    def pinion_rotation_rad(self) -> float:
        """Rotation of the pinion about its own centre."""
        return self.pinion.rotation_rad


def meshing_phase_rad(wheel_teeth: int) -> float:
    """Return the wheel rotation that puts a tooth space on the line of centres.

    The profile has a tooth centred on angle zero, so a tooth space is centred
    on ``pi / z``; the wheel centre lies at angle ``pi`` seen from its own
    centre, hence the offset ``pi - pi / z``.
    """
    teeth = integer("wheel_teeth", wheel_teeth, minimum=MIN_TEETH)
    return pi - pi / teeth


def meshing_layout(
    pair: GearPairGeometry,
    profiles: tuple[GearProfile, GearProfile] | None = None,
    *,
    pinion_rotation_rad: float = 0.0,
) -> MeshingLayout:
    """Return both gear outlines placed at the working centre distance.

    *profiles* defaults to :func:`src.core.profile.gear_profiles`; pass a pair
    generated with a coarser sampling to trade drawing detail for speed.  The
    outlines must belong to *pair*, otherwise the phase and the centre distance
    would describe a different gear set.  ``pinion_rotation_rad`` rotates the
    pinion counter-clockwise and drives the wheel by ``-z1 / z2`` of that
    angle, retaining the mesh.
    """
    _require_pair(pair)
    pinion_profile, wheel_profile = (
        gear_profiles(pair) if profiles is None else _require_profiles(pair, profiles)
    )
    pinion_rotation = finite_number("pinion_rotation_rad", pinion_rotation_rad)

    phase = meshing_phase_rad(pair.wheel.teeth)
    wheel_rotation = phase - pinion_rotation * pair.pinion.teeth / pair.wheel.teeth
    wheel_center = (pair.center_distance_mm, 0.0)

    pinion = GearPlacement(
        geometry=pair.pinion,
        profile=pinion_profile,
        center_mm=(0.0, 0.0),
        rotation_rad=pinion_rotation,
        points_mm=_placed_points(pinion_profile.points, (0.0, 0.0), pinion_rotation),
    )
    wheel = GearPlacement(
        geometry=pair.wheel,
        profile=wheel_profile,
        center_mm=wheel_center,
        rotation_rad=wheel_rotation,
        points_mm=_placed_points(wheel_profile.points, wheel_center, wheel_rotation),
    )
    pitch_point = (pinion.pitch_radius_mm, 0.0)
    return MeshingLayout(
        pair=pair,
        pinion=pinion,
        wheel=wheel,
        pitch_point_mm=pitch_point,
        wheel_phase_rad=phase,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _require_pair(pair: object) -> None:
    if not isinstance(pair, GearPairGeometry):
        raise ValidationError(
            "gear_pair",
            f"must be a GearPairGeometry; got {type(pair).__name__}",
        )


def _require_profiles(
    pair: GearPairGeometry,
    profiles: object,
) -> tuple[GearProfile, GearProfile]:
    if not isinstance(profiles, Sequence) or len(profiles) != 2:
        raise ValidationError("profiles", "must be a (pinion, wheel) pair of GearProfile")
    pinion, wheel = profiles
    if not isinstance(pinion, GearProfile) or not isinstance(wheel, GearProfile):
        raise ValidationError("profiles", "must contain GearProfile objects")
    if pinion.geometry != pair.pinion or wheel.geometry != pair.wheel:
        raise ValidationError(
            "profiles",
            "the profiles belong to a different gear pair than the one being placed",
        )
    return pinion, wheel


def _placed_points(
    points: Sequence[Point],
    center_mm: Point,
    rotation_rad: float,
) -> np.ndarray:
    """Rotate the profile by *rotation_rad* and translate it to *center_mm*."""
    profile = np.asarray(points, dtype=float)
    if profile.ndim != 2 or profile.shape[1] != 2:
        raise ValidationError("points", f"must be an (n, 2) array; got {profile.shape}")
    cosine, sine = cos(rotation_rad), sin(rotation_rad)
    placed = np.empty_like(profile)
    placed[:, 0] = profile[:, 0] * cosine - profile[:, 1] * sine + center_mm[0]
    placed[:, 1] = profile[:, 0] * sine + profile[:, 1] * cosine + center_mm[1]
    # The layout is frozen, so make the shared array read-only as well.
    placed.flags.writeable = False
    return placed
