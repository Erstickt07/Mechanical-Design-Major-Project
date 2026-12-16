"""Validated data model for the spur gear design application.

The objects in this module are immutable.  All values are checked in
``__post_init__`` so that a successfully constructed object is guaranteed to be
safe to pass to the geometry, force and strength modules.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import radians

from .constants import (
    MAX_DAYS_PER_YEAR,
    MAX_HOURS_PER_DAY,
    MAX_PRESSURE_ANGLE_DEG,
    MAX_PROFILE_SHIFT,
    MIN_PRESSURE_ANGLE_DEG,
    MIN_PROFILE_SHIFT,
    MIN_TEETH,
    TORQUE_FACTOR_NMM_PER_KW_RPM,
)
from .errors import ValidationError
from .validation import (
    in_range,
    integer,
    non_negative,
    optional_positive,
    positive,
    required_text,
)


@dataclass(frozen=True, slots=True)
class GearMaterial:
    """Material properties of one gear.

    ``contact_fatigue_limit_mpa`` and ``bending_fatigue_limit_mpa`` are a
    descriptive snapshot of the appendix A.7 MQ/ML mid values at
    ``hardness_hbs``.  They are kept with the material record for display and
    export, but :func:`src.core.strength.strength_check` reads the limits from
    the A.7 database itself (or from an explicit ``StrengthOptions`` override).
    Changing these two fields therefore does not change the check; use
    :func:`src.data.tables.fatigue_limits` when the current database value is
    needed.  The GUI form does not edit them either.
    """

    name: str
    heat_treatment: str
    hardness_hbs: float
    contact_fatigue_limit_mpa: float
    bending_fatigue_limit_mpa: float
    tensile_strength_mpa: float | None = None
    yield_strength_mpa: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", required_text("name", self.name))
        object.__setattr__(
            self,
            "heat_treatment",
            required_text("heat_treatment", self.heat_treatment),
        )
        object.__setattr__(
            self,
            "hardness_hbs",
            positive("hardness_hbs", self.hardness_hbs),
        )
        object.__setattr__(
            self,
            "contact_fatigue_limit_mpa",
            positive("contact_fatigue_limit_mpa", self.contact_fatigue_limit_mpa),
        )
        object.__setattr__(
            self,
            "bending_fatigue_limit_mpa",
            positive("bending_fatigue_limit_mpa", self.bending_fatigue_limit_mpa),
        )
        object.__setattr__(
            self,
            "tensile_strength_mpa",
            optional_positive("tensile_strength_mpa", self.tensile_strength_mpa),
        )
        object.__setattr__(
            self,
            "yield_strength_mpa",
            optional_positive("yield_strength_mpa", self.yield_strength_mpa),
        )
        if (
            self.tensile_strength_mpa is not None
            and self.yield_strength_mpa is not None
            and self.yield_strength_mpa > self.tensile_strength_mpa
        ):
            raise ValidationError(
                "yield_strength_mpa",
                "yield_above_tensile",
            )


@dataclass(frozen=True, slots=True)
class GearPairParameters:
    """Geometry inputs for an external spur gear pair.

    Units: module and face widths in mm, pressure angle in degrees, profile
    shift coefficients dimensionless.  ``pinion_face_width_mm`` is normally
    slightly larger than the wheel face width so the full wheel tooth is
    covered.
    """

    module_mm: float
    pinion_teeth: int
    wheel_teeth: int
    pressure_angle_deg: float
    pinion_profile_shift: float
    wheel_profile_shift: float
    pinion_face_width_mm: float
    wheel_face_width_mm: float
    addendum_coefficient: float = 1.0
    clearance_coefficient: float = 0.25

    def __post_init__(self) -> None:
        object.__setattr__(self, "module_mm", positive("module_mm", self.module_mm))
        object.__setattr__(
            self,
            "pinion_teeth",
            integer("pinion_teeth", self.pinion_teeth, minimum=MIN_TEETH),
        )
        object.__setattr__(
            self,
            "wheel_teeth",
            integer("wheel_teeth", self.wheel_teeth, minimum=MIN_TEETH),
        )
        object.__setattr__(
            self,
            "pressure_angle_deg",
            in_range(
                "pressure_angle_deg",
                self.pressure_angle_deg,
                MIN_PRESSURE_ANGLE_DEG,
                MAX_PRESSURE_ANGLE_DEG,
                include_minimum=False,
                include_maximum=False,
            ),
        )
        object.__setattr__(
            self,
            "pinion_profile_shift",
            in_range(
                "pinion_profile_shift",
                self.pinion_profile_shift,
                MIN_PROFILE_SHIFT,
                MAX_PROFILE_SHIFT,
            ),
        )
        object.__setattr__(
            self,
            "wheel_profile_shift",
            in_range(
                "wheel_profile_shift",
                self.wheel_profile_shift,
                MIN_PROFILE_SHIFT,
                MAX_PROFILE_SHIFT,
            ),
        )
        object.__setattr__(
            self,
            "pinion_face_width_mm",
            positive("pinion_face_width_mm", self.pinion_face_width_mm),
        )
        object.__setattr__(
            self,
            "wheel_face_width_mm",
            positive("wheel_face_width_mm", self.wheel_face_width_mm),
        )
        object.__setattr__(
            self,
            "addendum_coefficient",
            positive("addendum_coefficient", self.addendum_coefficient),
        )
        object.__setattr__(
            self,
            "clearance_coefficient",
            non_negative("clearance_coefficient", self.clearance_coefficient),
        )

    @property
    def pressure_angle_rad(self) -> float:
        """Pressure angle in radians for trigonometry in downstream modules."""
        return radians(self.pressure_angle_deg)

    @property
    def transmission_ratio(self) -> float:
        """Gear ratio ``u = z2 / z1``."""
        return self.wheel_teeth / self.pinion_teeth

    @property
    def standard_center_distance_mm(self) -> float:
        """Center distance for an unmodified pair: ``a = m(z1 + z2) / 2``."""
        return self.module_mm * (self.pinion_teeth + self.wheel_teeth) / 2.0

    @property
    def pinion_pitch_diameter_mm(self) -> float:
        """Reference (pitch) diameter of the pinion: ``d1 = m z1``."""
        return self.module_mm * self.pinion_teeth

    @property
    def wheel_pitch_diameter_mm(self) -> float:
        """Reference (pitch) diameter of the wheel: ``d2 = m z2``."""
        return self.module_mm * self.wheel_teeth


@dataclass(frozen=True, slots=True)
class OperatingConditions:
    """Power, speed and service-life inputs.

    The assignment runs two 8-hour shifts for 15 years with 300 working days
    per year, hence the default ``16 h/day`` (``72000 h`` total).  The life
    fields are exposed separately so the GUI can let the user adjust them.
    """

    power_kw: float
    pinion_speed_rpm: float
    life_years: float = 15.0
    working_days_per_year: int = 300
    hours_per_day: float = 16.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "power_kw", positive("power_kw", self.power_kw))
        object.__setattr__(
            self,
            "pinion_speed_rpm",
            positive("pinion_speed_rpm", self.pinion_speed_rpm),
        )
        object.__setattr__(
            self,
            "life_years",
            positive("life_years", self.life_years),
        )
        object.__setattr__(
            self,
            "working_days_per_year",
            integer(
                "working_days_per_year",
                self.working_days_per_year,
                minimum=1,
                maximum=MAX_DAYS_PER_YEAR,
            ),
        )
        object.__setattr__(
            self,
            "hours_per_day",
            in_range(
                "hours_per_day",
                self.hours_per_day,
                0.0,
                MAX_HOURS_PER_DAY,
                include_minimum=False,
            ),
        )

    @property
    def life_hours(self) -> float:
        """Design life ``Lh`` in hours."""
        return self.life_years * self.working_days_per_year * self.hours_per_day

    @property
    def nominal_torque_nmm(self) -> float:
        """Nominal pinion torque ``T1 = 9.55e6 P / n1`` in N*mm."""
        return TORQUE_FACTOR_NMM_PER_KW_RPM * self.power_kw / self.pinion_speed_rpm


@dataclass(frozen=True, slots=True)
class GearDesignInput:
    """Aggregate input passed to every downstream calculation module."""

    gear_pair: GearPairParameters
    pinion_material: GearMaterial
    wheel_material: GearMaterial
    operating_conditions: OperatingConditions

    def __post_init__(self) -> None:
        expected_types = (
            ("gear_pair", GearPairParameters),
            ("pinion_material", GearMaterial),
            ("wheel_material", GearMaterial),
            ("operating_conditions", OperatingConditions),
        )
        for field, expected in expected_types:
            value = getattr(self, field)
            if not isinstance(value, expected):
                raise ValidationError(
                    field,
                    "wrong_type",
                    {"expected": expected.__name__, "actual": type(value).__name__},
                )

    @property
    def life_hours(self) -> float:
        """Convenience accessor for the design life in hours."""
        return self.operating_conditions.life_hours
