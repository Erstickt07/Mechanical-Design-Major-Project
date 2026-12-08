"""Calculation modules built on the validated data model."""

from src.core.geometry import (
    GearGeometry,
    GearPairGeometry,
    gear_pair_geometry,
    inverse_involute,
    involute,
    working_pressure_angle_rad,
)
from src.core.profile import (
    GearProfile,
    gear_profile,
    gear_profiles,
    involute_point,
    rotate_points,
    tooth_half_angle_rad,
)

__all__ = [
    "GearGeometry",
    "GearPairGeometry",
    "GearProfile",
    "gear_pair_geometry",
    "gear_profile",
    "gear_profiles",
    "involute",
    "involute_point",
    "inverse_involute",
    "rotate_points",
    "tooth_half_angle_rad",
    "working_pressure_angle_rad",
]
