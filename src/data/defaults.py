"""Default inputs for the assignment (textbook example 10-1 / task 5).

Geometry and operating values come from ``docs/题目要求.md``.  The material
records carry a descriptive snapshot of the appendix A.7 MQ/ML values at the
stated hardness; the strength check reads A.7 itself, so these fields document
the default material but do not enter the calculation.
"""

from __future__ import annotations

from .models import (
    GearDesignInput,
    GearMaterial,
    GearPairParameters,
    OperatingConditions,
)

PINION_MATERIAL_40CR = GearMaterial(
    name="40Cr",
    heat_treatment="调质",
    hardness_hbs=280.0,
    contact_fatigue_limit_mpa=648.14,
    bending_fatigue_limit_mpa=528.44,
    tensile_strength_mpa=700.0,
    yield_strength_mpa=500.0,
)

WHEEL_MATERIAL_45 = GearMaterial(
    name="45",
    heat_treatment="调质",
    hardness_hbs=240.0,
    contact_fatigue_limit_mpa=548.06,
    bending_fatigue_limit_mpa=388.60,
    tensile_strength_mpa=650.0,
    yield_strength_mpa=360.0,
)

DEFAULT_GEAR_PAIR = GearPairParameters(
    module_mm=2.0,
    pinion_teeth=34,
    wheel_teeth=109,
    pressure_angle_deg=20.0,
    pinion_profile_shift=0.502,
    wheel_profile_shift=0.503,
    pinion_face_width_mm=75.0,
    wheel_face_width_mm=68.0,
)

DEFAULT_OPERATING_CONDITIONS = OperatingConditions(
    power_kw=10.0,
    pinion_speed_rpm=960.0,
)


def default_design_input() -> GearDesignInput:
    """Return a design input populated with the assignment values."""
    return GearDesignInput(
        gear_pair=DEFAULT_GEAR_PAIR,
        pinion_material=PINION_MATERIAL_40CR,
        wheel_material=WHEEL_MATERIAL_45,
        operating_conditions=DEFAULT_OPERATING_CONDITIONS,
    )
