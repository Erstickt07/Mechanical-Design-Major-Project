"""Geometry of an external spur gear pair with angular profile shift.

For a profile-shifted pair the sum of the shift coefficients is normally
different from zero, so the gears cannot mesh backlash-free at the standard
center distance.  The working pressure angle ``alpha'`` is therefore obtained
from the backlash-free meshing equation

    inv(alpha') = 2 (x1 + x2) tan(alpha) / (z1 + z2) + inv(alpha),
    inv(a)      = tan(a) - a,

and every dependent quantity follows from it:

    a   = m (z1 + z2) / 2                  standard center distance
    a'  = a cos(alpha) / cos(alpha')       working (actual) center distance
    y   = (a' - a) / m                     center distance change factor
    dy  = x1 + x2 - y                      addendum reduction factor (Delta y)
    ha  = m (ha* + x - dy)                 addendum
    hf  = m (ha* + c* - x)                 dedendum
    d   = m z,  db = d cos(alpha)          reference and base diameters
    da  = d + 2 ha,  df = d - 2 hf         tip and root diameters
    s   = m (pi / 2 + 2 x tan(alpha))      tooth thickness on the reference circle
    d'  = d cos(alpha) / cos(alpha')       working pitch diameter
    s'  = d' (s / d + inv(alpha) - inv(alpha'))   tooth thickness on d'

The same equations reduce to the standard gear for ``x1 = x2 = 0`` and to the
height-modified (equal-shift) pair for ``x1 + x2 = 0``, both with ``a' = a``.
The contact ratio

    eps_alpha = [z1 (tan(alpha_a1) - tan(alpha'))
                  + z2 (tan(alpha_a2) - tan(alpha'))] / (2 pi)

is needed by the strength module (``Zepsilon``, ``Yepsilon``), so it is part
of the pair geometry.

All angles are in radians, all lengths in millimetres.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import acos, cos, isfinite, pi, tan

from src.data.errors import ValidationError
from src.data.models import GearPairParameters

#: Upper end of the pressure-angle bracket; ``inv`` is infinite at ``pi / 2``.
_MAX_PRESSURE_ANGLE_RAD = pi / 2.0 - 1.0e-9

#: Convergence tolerance of the inverse involute solver in radians.
PRESSURE_ANGLE_TOLERANCE_RAD = 1.0e-15

#: Iteration cap of the inverse involute solver.
MAX_PRESSURE_ANGLE_ITERATIONS = 100


@dataclass(frozen=True, slots=True)
class GearGeometry:
    """Geometry of one gear of a meshing pair.

    Reference, base, tip and root diameters and the tooth thickness are
    properties of the gear alone.  The working pitch diameter and working
    tooth thickness are measured on the circle the gear rolls on in the
    actual mesh, so they depend on the working pressure angle of the pair.
    """

    teeth: int
    profile_shift: float
    module_mm: float
    pressure_angle_rad: float
    reference_diameter_mm: float
    base_diameter_mm: float
    tip_diameter_mm: float
    root_diameter_mm: float
    addendum_mm: float
    dedendum_mm: float
    tooth_thickness_mm: float
    working_pitch_diameter_mm: float
    working_tooth_thickness_mm: float
    tip_pressure_angle_rad: float
    tip_tooth_thickness_mm: float

    @property
    def tip_diameter_over_module(self) -> float:
        """``da / m``; pass it to ``tooth_form_factors`` when ``Delta y`` is not zero."""
        return self.tip_diameter_mm / self.module_mm

    @property
    def full_tooth_height_mm(self) -> float:
        """Actual tooth height ``(da - df) / 2``; the ``h`` used for ``KFbeta``."""
        return (self.tip_diameter_mm - self.root_diameter_mm) / 2.0


@dataclass(frozen=True, slots=True)
class GearPairGeometry:
    """Complete geometry of a backlash-free external spur gear pair."""

    parameters: GearPairParameters
    pinion: GearGeometry
    wheel: GearGeometry
    working_pressure_angle_rad: float
    center_distance_mm: float
    center_distance_change_factor: float
    addendum_reduction_factor: float
    contact_ratio: float

    @property
    def standard_center_distance_mm(self) -> float:
        """Center distance of the unmodified pair ``a = m (z1 + z2) / 2``."""
        return self.parameters.standard_center_distance_mm

    @property
    def transmission_ratio(self) -> float:
        """Gear ratio ``u = z2 / z1``."""
        return self.parameters.transmission_ratio

    @property
    def working_circular_pitch_mm(self) -> float:
        """Circular pitch on the working pitch circle ``p' = pi m cos(alpha) / cos(alpha')``."""
        alpha = self.parameters.pressure_angle_rad
        return pi * self.parameters.module_mm * cos(alpha) / cos(self.working_pressure_angle_rad)

    @property
    def radial_clearance_mm(self) -> float:
        """Clearance ``c = a' - ra1 - rf2``; equals ``c* m`` for a backlash-free pair."""
        return (
            self.center_distance_mm
            - self.pinion.tip_diameter_mm / 2.0
            - self.wheel.root_diameter_mm / 2.0
        )


def involute(angle_rad: float) -> float:
    """Return the involute function ``inv(a) = tan(a) - a``."""
    return tan(angle_rad) - angle_rad


def inverse_involute(value: float) -> float:
    """Return the angle ``a`` in ``[0, pi/2)`` with ``inv(a) = value``.

    ``inv`` is strictly increasing on ``[0, pi/2)``, so the solution is
    unique.  A Newton iteration (``d(inv)/da = tan^2 a``) is safeguarded by
    the bisection bracket so the solver cannot diverge.
    """
    if not isfinite(value) or value < 0.0:
        raise ValidationError(
            "involute",
            f"the involute value must be a finite non-negative number; got {value!r}",
        )
    if value == 0.0:
        return 0.0

    low = 0.0
    high = _MAX_PRESSURE_ANGLE_RAD
    if involute(high) <= value:
        raise ValidationError("involute", f"no pressure angle solves inv(a) = {value!r}")

    # inv(a) ~ a^3 / 3 near zero; this start is exact for tiny values and
    # harmless elsewhere because the bracket protects the iteration.
    angle = min(max((3.0 * value) ** (1.0 / 3.0), low), high)
    for _ in range(MAX_PRESSURE_ANGLE_ITERATIONS):
        residual = involute(angle) - value
        if residual > 0.0:
            high = angle
        else:
            low = angle
        derivative = tan(angle) ** 2
        candidate = angle - residual / derivative if derivative > 0.0 else -1.0
        if not (low < candidate < high):
            candidate = 0.5 * (low + high)
        if abs(candidate - angle) <= PRESSURE_ANGLE_TOLERANCE_RAD:
            return candidate
        angle = candidate
    raise ValidationError(
        "involute",
        f"the inverse involute solver did not converge for inv(a) = {value!r}",
    )


def _require_pair(params: object) -> None:
    if not isinstance(params, GearPairParameters):
        raise ValidationError(
            "gear_pair",
            f"must be a GearPairParameters; got {type(params).__name__}",
        )


def working_pressure_angle_rad(params: GearPairParameters) -> float:
    """Return the working pressure angle ``alpha'`` of a backlash-free pair.

    Solves ``inv(alpha') = 2 (x1 + x2) tan(alpha) / (z1 + z2) + inv(alpha)``.
    A negative right-hand side means the shift sum is too negative for the
    pair to mesh without backlash; a validation error is raised instead of an
    extrapolated value.
    """
    _require_pair(params)
    alpha = params.pressure_angle_rad
    total_shift = params.pinion_profile_shift + params.wheel_profile_shift
    tooth_sum = params.pinion_teeth + params.wheel_teeth
    target = 2.0 * total_shift * tan(alpha) / tooth_sum + involute(alpha)
    if target < 0.0:
        raise ValidationError(
            "pinion_profile_shift",
            "the profile shift sum x1 + x2 is too negative for backlash-free meshing",
        )
    return inverse_involute(target)


def _gear_geometry(
    params: GearPairParameters,
    *,
    teeth: int,
    shift: float,
    shift_field: str,
    working_alpha: float,
    addendum_reduction: float,
) -> GearGeometry:
    """Build the geometry of one gear from the pair parameters and ``alpha'``."""
    module = params.module_mm
    alpha = params.pressure_angle_rad
    reference = module * teeth
    base = reference * cos(alpha)
    addendum = module * (params.addendum_coefficient + shift - addendum_reduction)
    dedendum = module * (params.addendum_coefficient + params.clearance_coefficient - shift)
    tip = reference + 2.0 * addendum
    root = reference - 2.0 * dedendum
    thickness = module * (pi / 2.0 + 2.0 * shift * tan(alpha))

    if tip <= base:
        raise ValidationError(
            shift_field, "the tip circle must lie outside the base circle for this tooth count"
        )
    tip_alpha = acos(base / tip)
    tip_thickness = tip * (thickness / reference + involute(alpha) - involute(tip_alpha))
    if tip_thickness <= 0.0:
        raise ValidationError(
            shift_field,
            "the tooth tip would be pointed; reduce the profile shift or add teeth",
        )

    ratio = cos(alpha) / cos(working_alpha)
    working_pitch = reference * ratio
    working_thickness = working_pitch * (
        thickness / reference + involute(alpha) - involute(working_alpha)
    )
    return GearGeometry(
        teeth=teeth,
        profile_shift=shift,
        module_mm=module,
        pressure_angle_rad=alpha,
        reference_diameter_mm=reference,
        base_diameter_mm=base,
        tip_diameter_mm=tip,
        root_diameter_mm=root,
        addendum_mm=addendum,
        dedendum_mm=dedendum,
        tooth_thickness_mm=thickness,
        working_pitch_diameter_mm=working_pitch,
        working_tooth_thickness_mm=working_thickness,
        tip_pressure_angle_rad=tip_alpha,
        tip_tooth_thickness_mm=tip_thickness,
    )


def gear_pair_geometry(params: GearPairParameters) -> GearPairGeometry:
    """Return the complete backlash-free geometry of the spur gear pair *params*.

    The working pressure angle is solved first; center distance, ``y`` and
    ``Delta y`` follow from it and are applied to both gears.  Invalid
    geometry (tip inside the base circle or a pointed tip) raises
    :class:`~src.data.errors.ValidationError`.
    """
    _require_pair(params)
    alpha = params.pressure_angle_rad
    working_alpha = working_pressure_angle_rad(params)
    ratio = cos(alpha) / cos(working_alpha)

    standard = params.standard_center_distance_mm
    center = standard * ratio
    change_factor = (center - standard) / params.module_mm
    total_shift = params.pinion_profile_shift + params.wheel_profile_shift
    addendum_reduction = total_shift - change_factor

    pinion = _gear_geometry(
        params,
        teeth=params.pinion_teeth,
        shift=params.pinion_profile_shift,
        shift_field="pinion_profile_shift",
        working_alpha=working_alpha,
        addendum_reduction=addendum_reduction,
    )
    wheel = _gear_geometry(
        params,
        teeth=params.wheel_teeth,
        shift=params.wheel_profile_shift,
        shift_field="wheel_profile_shift",
        working_alpha=working_alpha,
        addendum_reduction=addendum_reduction,
    )
    contact_ratio = (
        params.pinion_teeth * (tan(pinion.tip_pressure_angle_rad) - tan(working_alpha))
        + params.wheel_teeth * (tan(wheel.tip_pressure_angle_rad) - tan(working_alpha))
    ) / (2.0 * pi)

    return GearPairGeometry(
        parameters=params,
        pinion=pinion,
        wheel=wheel,
        working_pressure_angle_rad=working_alpha,
        center_distance_mm=center,
        center_distance_change_factor=change_factor,
        addendum_reduction_factor=addendum_reduction,
        contact_ratio=contact_ratio,
    )
