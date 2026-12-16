"""Closed 2D involute tooth profiles for the gears of a pair.

One flank is the involute of the base circle ``rb`` in its standard
parametric form,

    X(t) = rb (cos t + t sin t),   Y(t) = rb (sin t - t cos t),   t >= 0,

where a point at parameter ``t`` lies at radius ``rb sqrt(1 + t^2)`` and at
polar angle ``t - atan t = inv(alpha_t)``.  The flank is rotated so that the
tooth is centred on the positive x axis and its half angular thickness at
radius ``r`` is

    Theta(r) = s / d + inv(alpha) - inv(alpha_r),   alpha_r = acos(rb / r),

which equals ``s / d`` on the reference circle and ``sa / da`` on the
tip circle, so the profile is consistent with :mod:`src.core.geometry`.

Below the base circle the flank continues as a radial line down to the root
circle (only needed when ``df < db``).  The root of every tooth space is
rounded with a circular fillet tangent to the flank and to the root circle
(its centre lies in the tooth space); the fillet radius is reduced
automatically when the space is too narrow to accommodate it.  A fillet radius
of zero leaves the flank meeting the root circle in a corner.

Each tooth contributes one pitch segment, traversed counter-clockwise so the
material is on the left, from one tip centre to the next:

    tip arc | flank | fillet | root arc | fillet | flank (of the next tooth).

The segments are rotated by ``2 pi k / z`` and concatenated into one closed
polygon without a repeated end point.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import acos, atan2, ceil, cos, pi, radians, sin, sqrt, tan
from typing import Sequence

from src.core.geometry import GearGeometry, GearPairGeometry, involute
from src.data.errors import ValidationError
from src.data.tables import TOOTH_FORM_TOOL_TIP_RADIUS_COEFFICIENT
from src.data.validation import integer, non_negative, positive

Point = tuple[float, float]

#: Involute samples per flank (the dense search polyline uses more).
DEFAULT_POINTS_PER_FLANK = 20

#: Maximum angle subtended by one chord of the tip, root and fillet arcs.
DEFAULT_ARC_STEP_DEG = 2.0

#: Samples of the flank used when fitting the root fillet.
_FILLET_SEARCH_SAMPLES = 600

#: Bisection steps used to place the fillet centre.
_FILLET_BISECTION_STEPS = 80

#: A fillet below this fraction of the module is treated as no fillet.
_MIN_FILLET_RADIUS_OVER_MODULE = 1.0e-6

#: Radial-line samples between the root and base circles.
_RADIAL_LINE_SAMPLES = 4


@dataclass(frozen=True, slots=True)
class GearProfile:
    """Closed 2D outline of one gear in its own frame (gear centre at the origin).

    ``points`` is a closed polygon in counter-clockwise order without a
    repeated end point.  ``root_fillet_radius_mm`` is the fillet radius
    actually used (zero when no fillet could be fitted).
    """

    geometry: GearGeometry
    points: tuple[Point, ...]
    root_fillet_radius_mm: float

    @property
    def teeth(self) -> int:
        """Number of teeth, equal to the number of tip arcs."""
        return self.geometry.teeth

    @property
    def tip_radius_mm(self) -> float:
        return self.geometry.tip_diameter_mm / 2.0

    @property
    def root_radius_mm(self) -> float:
        return self.geometry.root_diameter_mm / 2.0

    @property
    def base_radius_mm(self) -> float:
        return self.geometry.base_diameter_mm / 2.0

    def to_array(self):  # noqa: ANN201 - numpy array, imported lazily
        """Return the points as a ``(n, 2)`` float array for NumPy/Matplotlib."""
        import numpy as np

        return np.asarray(self.points, dtype=float)


def involute_point(base_radius_mm: float, t: float) -> Point:
    """Return ``(X, Y)`` of the involute of a circle at parameter ``t``.

    ``X = rb (cos t + t sin t)``, ``Y = rb (sin t - t cos t)``; ``t = 0`` is
    the start on the base circle at ``(rb, 0)``.
    """
    base = positive("base_radius_mm", base_radius_mm)
    return (
        base * (cos(t) + t * sin(t)),
        base * (sin(t) - t * cos(t)),
    )


def tooth_half_angle_rad(geometry: GearGeometry, radius_mm: float) -> float:
    """Return the half angular thickness ``Theta(r)`` of a tooth at radius ``r``.

    Valid for ``r >= rb``; the tooth is centred on angle zero.
    """
    _require_gear(geometry)
    base = geometry.base_diameter_mm / 2.0
    radius = positive("radius_mm", radius_mm)
    if radius < base:
        raise ValidationError(
            "radius_mm", "radius_below_base", {"base": base, "radius": radius}
        )
    reference = geometry.reference_diameter_mm
    alpha = geometry.pressure_angle_rad
    alpha_r = acos(base / radius)
    return geometry.tooth_thickness_mm / reference + involute(alpha) - involute(alpha_r)


def rotate_points(points: Sequence[Point], angle_rad: float) -> tuple[Point, ...]:
    """Return *points* rotated by ``angle_rad`` about the origin."""
    cosine, sine = cos(angle_rad), sin(angle_rad)
    return tuple((x * cosine - y * sine, x * sine + y * cosine) for x, y in points)


def gear_profiles(
    pair: GearPairGeometry,
    *,
    root_fillet_radius_mm: float | None = None,
    points_per_flank: int = DEFAULT_POINTS_PER_FLANK,
    arc_step_deg: float = DEFAULT_ARC_STEP_DEG,
) -> tuple[GearProfile, GearProfile]:
    """Return ``(pinion, wheel)`` profiles built with the same settings."""
    settings = {
        "root_fillet_radius_mm": root_fillet_radius_mm,
        "points_per_flank": points_per_flank,
        "arc_step_deg": arc_step_deg,
    }
    return (
        gear_profile(pair.pinion, **settings),
        gear_profile(pair.wheel, **settings),
    )


def gear_profile(
    geometry: GearGeometry,
    *,
    root_fillet_radius_mm: float | None = None,
    points_per_flank: int = DEFAULT_POINTS_PER_FLANK,
    arc_step_deg: float = DEFAULT_ARC_STEP_DEG,
) -> GearProfile:
    """Return the closed 2D profile of one gear.

    ``root_fillet_radius_mm`` defaults to ``0.38 m``, the tip radius of the
    basic rack; it is not a trochoid, but an arc tangent to the flank and the
    root circle.  Pass ``0`` for a sharp root corner.
    """
    _require_gear(geometry)
    samples = integer("points_per_flank", points_per_flank, minimum=2)
    arc_step = radians(positive("arc_step_deg", arc_step_deg))
    module = geometry.module_mm
    if root_fillet_radius_mm is None:
        fillet_radius = TOOTH_FORM_TOOL_TIP_RADIUS_COEFFICIENT * module
    else:
        fillet_radius = non_negative("root_fillet_radius_mm", root_fillet_radius_mm)

    root = geometry.root_diameter_mm / 2.0
    half_pitch = pi / geometry.teeth

    dense_flank = _flank_points(geometry, _FILLET_SEARCH_SAMPLES, root)
    flank_start_angle = atan2(dense_flank[0][1], dense_flank[0][0])
    if flank_start_angle >= half_pitch:
        raise ValidationError(
            "profile_shift",
            "tooth_space_vanishes",
        )

    fillet = None
    if fillet_radius > _MIN_FILLET_RADIUS_OVER_MODULE * module:
        fillet = _fit_root_fillet(dense_flank, root, fillet_radius, half_pitch)
        # Shrink the fillet until it fits in the tooth space.
        while fillet is None and fillet_radius > _MIN_FILLET_RADIUS_OVER_MODULE * module:
            fillet_radius *= 0.5
            fillet = _fit_root_fillet(dense_flank, root, fillet_radius, half_pitch)
    if fillet is None:
        used_radius = 0.0
        flank = _flank_points(geometry, samples, root)
        root_angle = atan2(flank[0][1], flank[0][0])
    else:
        center, root_angle, tangent_radius = fillet
        used_radius = fillet_radius
        flank = _flank_points(geometry, samples, tangent_radius)

    fillet = _fit_root_fillet(dense_flank, root, fillet_radius, half_pitch)
    if fillet is None:
        used_radius = 0.0
        flank = _flank_points(geometry, samples, root)
        root_angle = atan2(flank[0][1], flank[0][0])
        center = None
    else:
        center, root_angle, tangent_radius = fillet
        used_radius = fillet_radius
        flank = _flank_points(geometry, samples, tangent_radius)

    half = _positive_half(geometry, flank, center, used_radius, root_angle, arc_step)
    # One pitch, traversed counter-clockwise from one tip centre to the next:
    # tip arc, right fillet + flank down to the root, root arc through the
    # tooth space, then the left fillet + flank of the following tooth.
    segment = (
        list(reversed(half))
        + _arc_points(root, root_angle, 2.0 * half_pitch - root_angle, arc_step)
        + list(rotate_points(_mirror(half)[1:-1], 2.0 * half_pitch))
    )
    points: list[Point] = []
    for k in range(geometry.teeth):
        points.extend(rotate_points(segment, 2.0 * pi * k / geometry.teeth))
    return GearProfile(geometry, tuple(points), used_radius)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _require_gear(geometry: object) -> None:
    if not isinstance(geometry, GearGeometry):
        raise ValidationError(
            "gear",
            "wrong_type",
            {"expected": "GearGeometry", "actual": type(geometry).__name__},
        )


def _flank_points(geometry: GearGeometry, samples: int, start_radius: float) -> tuple[Point, ...]:
    """Sample the right flank from ``start_radius`` up to the tip circle.

    Points below the base circle follow the radial line at the involute start
    angle; points above it follow the involute.  The tooth is centred on the
    positive x axis, so the flank angle is ``+Theta(r)``.
    """
    base = geometry.base_diameter_mm / 2.0
    tip = geometry.tip_diameter_mm / 2.0
    alpha = geometry.pressure_angle_rad
    start_angle = geometry.tooth_thickness_mm / geometry.reference_diameter_mm + involute(alpha)
    cosine, sine = cos(start_angle), sin(start_angle)
    points: list[Point] = []

    radial_top = min(base, tip)
    if start_radius < radial_top:
        for i in range(_RADIAL_LINE_SAMPLES + 1):
            radius = start_radius + (radial_top - start_radius) * i / _RADIAL_LINE_SAMPLES
            points.append((radius * cosine, radius * sine))
        involute_start = radial_top
        first = 1
    else:
        involute_start = start_radius
        first = 0

    t_start = 0.0 if involute_start <= base else tan(acos(base / involute_start))
    t_tip = tan(acos(base / tip))
    for i in range(first, samples + 1):
        t = t_start + (t_tip - t_start) * i / samples
        x, y = involute_point(base, t)
        # Mirror the raw involute (polar angle -inv(alpha_t)) and rotate it so
        # the flank passes through the reference-circle tooth thickness.
        points.append((x * cosine + y * sine, x * sine - y * cosine))
    return tuple(points)


def _mirror(points: Sequence[Point]) -> list[Point]:
    """Mirror points about the x axis, keeping their order."""
    return [(x, -y) for x, y in points]


def _arc_points(radius: float, start_angle: float, end_angle: float, step: float) -> list[Point]:
    """Points of a circular arc from ``start_angle`` to ``end_angle`` (exclusive, inclusive)."""
    sweep = end_angle - start_angle
    count = max(1, ceil(abs(sweep) / step))
    return [
        (
            radius * cos(start_angle + sweep * i / count),
            radius * sin(start_angle + sweep * i / count),
        )
        for i in range(1, count + 1)
    ]


def _positive_half(
    geometry: GearGeometry,
    flank: Sequence[Point],
    fillet_center: Point | None,
    fillet_radius: float,
    root_angle: float,
    arc_step: float,
) -> list[Point]:
    """Right half of one tooth, from the root circle to the tip centre."""
    root = geometry.root_diameter_mm / 2.0
    tip = geometry.tip_diameter_mm / 2.0
    half: list[Point] = []

    if fillet_center is not None:
        root_point = (root * cos(root_angle), root * sin(root_angle))
        start = atan2(root_point[1] - fillet_center[1], root_point[0] - fillet_center[0])
        end = atan2(flank[0][1] - fillet_center[1], flank[0][0] - fillet_center[0])
        sweep = (end - start + pi) % (2.0 * pi) - pi
        count = max(1, ceil(abs(sweep) / arc_step))
        for i in range(count):
            angle = start + sweep * i / count
            half.append(
                (
                    fillet_center[0] + fillet_radius * cos(angle),
                    fillet_center[1] + fillet_radius * sin(angle),
                )
            )
    half.extend(flank)
    half.extend(_arc_points(tip, atan2(flank[-1][1], flank[-1][0]), 0.0, arc_step))
    return half


def _polyline_distance(point: Point, polyline: Sequence[Point]) -> tuple[float, Point]:
    """Return the shortest distance from *point* to the polyline and the closest point."""
    best_distance = float("inf")
    best_point = polyline[0]
    for (ax, ay), (bx, by) in zip(polyline, polyline[1:], strict=False):
        dx, dy = bx - ax, by - ay
        length_squared = dx * dx + dy * dy
        if length_squared == 0.0:
            continue
        u = ((point[0] - ax) * dx + (point[1] - ay) * dy) / length_squared
        u = min(1.0, max(0.0, u))
        qx, qy = ax + u * dx, ay + u * dy
        distance = sqrt((point[0] - qx) ** 2 + (point[1] - qy) ** 2)
        if distance < best_distance:
            best_distance = distance
            best_point = (qx, qy)
    return best_distance, best_point


def _fit_root_fillet(
    flank: Sequence[Point],
    root_radius: float,
    fillet_radius: float,
    half_pitch: float,
) -> tuple[Point, float, float] | None:
    """Fit a fillet arc of radius *fillet_radius* between the flank and the root circle.

    The centre lies on the circle ``rf + rho`` in the tooth space; its angle
    ``psi`` is found by bisection so that the distance to the flank equals the
    radius.  Returns ``(centre, psi, radius of the tangent point)`` or ``None``
    when the requested radius does not fit in the tooth space.
    """
    centre_radius = root_radius + fillet_radius
    low = atan2(flank[0][1], flank[0][0])

    def residual(psi: float) -> tuple[float, float]:
        centre = (centre_radius * cos(psi), centre_radius * sin(psi))
        distance, closest = _polyline_distance(centre, flank)
        return distance - fillet_radius, sqrt(closest[0] ** 2 + closest[1] ** 2)

    if residual(half_pitch)[0] <= 0.0 or residual(low)[0] >= 0.0:
        return None
    for _ in range(_FILLET_BISECTION_STEPS):
        middle = 0.5 * (low + half_pitch)
        if residual(middle)[0] > 0.0:
            half_pitch = middle
        else:
            low = middle
    psi = 0.5 * (low + half_pitch)
    _, tangent_radius = residual(psi)
    return (centre_radius * cos(psi), centre_radius * sin(psi)), psi, tangent_radius
