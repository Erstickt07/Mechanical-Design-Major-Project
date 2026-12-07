"""Validated data model for the spur gear parametric design application."""

from __future__ import annotations

from .constants import MAX_PROFILE_SHIFT, MIN_PROFILE_SHIFT
from .defaults import (
    DEFAULT_GEAR_PAIR,
    DEFAULT_OPERATING_CONDITIONS,
    PINION_MATERIAL_40CR,
    WHEEL_MATERIAL_45,
    default_design_input,
)
from .errors import ValidationError
from .models import (
    GearDesignInput,
    GearMaterial,
    GearPairParameters,
    OperatingConditions,
)

__all__ = [
    "DEFAULT_GEAR_PAIR",
    "DEFAULT_OPERATING_CONDITIONS",
    "MAX_PROFILE_SHIFT",
    "MIN_PROFILE_SHIFT",
    "PINION_MATERIAL_40CR",
    "WHEEL_MATERIAL_45",
    "GearDesignInput",
    "GearMaterial",
    "GearPairParameters",
    "OperatingConditions",
    "ValidationError",
    "default_design_input",
]
