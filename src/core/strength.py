"""Tooth-root bending and tooth-flank contact fatigue checks (textbook 10-5).

Both checks follow the course notes (``docs/reference/04`` and ``05``):

    sigma_F = K_F F_t Y_Fa Y_Sa Y_eps / (b m)        <= [sigma_F]
    sigma_H = Z_H Z_E Z_eps sqrt(K_H F_t (u + 1) / (b d1 u))   <= [sigma_H]

    K_H = K_A K_V K_Halpha K_Hbeta,   K_F = K_A K_V K_Falpha K_Fbeta
    Y_eps = 0.25 + 0.75 / eps_alpha,  Z_eps = sqrt((4 - eps_alpha) / 3)
    [sigma] = K_N sigma_lim / S       with N = 60 n j L_h, j = 1

All quantities are taken on the **reference** circle: ``F_t = 2 T1 / d1``,
``phi_d = b / d1``, ``v = pi d1 n1 / 60000``.  The strength coefficients of
the textbook and GB/T 3480 are derived on that basis, so the reference-circle
forces of :mod:`src.core.forces` are used here, never the working-circle ones.

Zone factor ``Z_H``
-------------------
With the reference-circle tangential force the Hertzian stress at the pitch
point of a profile-shifted pair gives

    Z_H = sqrt(2 cos(alpha') / (cos(alpha)^2 sin(alpha'))),

because the radii of curvature are ``rho = d1 cos(alpha) sin(alpha') /
(2 cos(alpha'))`` while ``F_n = F_t / cos(alpha)``.  For standard gears
``alpha' = alpha`` and this reduces to the textbook ``Z_H =
sqrt(2 / (cos(alpha) sin(alpha)))`` (2.494 for ``alpha = 20 deg``).

Bending is checked for each gear separately with its own ``Y_Fa Y_Sa`` and
allowable stress; contact stress is the same on both flanks, so it is checked
against the smaller of the two allowable contact stresses.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, pi, sin, sqrt
from typing import Mapping

from src.data.errors import ValidationError
from src.data.messages import format_message
from src.data.models import GearDesignInput, GearMaterial
from src.data.tables import (
    MAX_PRECISION_GRADE,
    MIN_PRECISION_GRADE,
    LoadFactors,
    allowable_bending_stress,
    allowable_contact_stress,
    application_factor,
    bending_life_factor,
    bending_tooth_width_distribution_factor,
    canonical_support,
    contact_life_factor,
    dynamic_factor,
    fatigue_limits,
    tooth_form_factors,
    tooth_load_distribution_factor,
    tooth_width_distribution_factor,
)
from src.data.validation import integer, positive

from .forces import ForceComponents, MeshForces, mesh_forces
from .geometry import GearPairGeometry, gear_pair_geometry

__all__ = [
    "ELASTIC_COEFFICIENTS",
    "StrengthOptions",
    "BendingResult",
    "ContactResult",
    "StrengthReport",
    "contact_ratio_factors",
    "zone_factor",
    "bending_stress",
    "contact_stress",
    "stress_cycles",
    "validate_strength_options",
    "strength_check",
]

#: Elastic coefficient ``Z_E`` in ``MPa^0.5`` (table 10-6), keyed by the
#: unordered material pair.
ELASTIC_COEFFICIENTS: Mapping[frozenset[str], float] = {
    frozenset({"forged_steel", "forged_steel"}): 189.8,
    frozenset({"forged_steel", "ductile_iron"}): 181.4,
    frozenset({"forged_steel", "cast_iron"}): 162.0,
    frozenset({"ductile_iron", "ductile_iron"}): 173.9,
    frozenset({"ductile_iron", "cast_iron"}): 156.7,
    frozenset({"cast_iron", "cast_iron"}): 143.7,
    frozenset({"forged_steel", "fabric_bakelite"}): 56.4,
}

#: Hardness above which a tooth flank counts as hard-faced (table 10-4 heading).
HARD_FACE_HARDNESS_HBS = 350.0


# ---------------------------------------------------------------------------
# Scalar factors
# ---------------------------------------------------------------------------


def contact_ratio_factors(contact_ratio: float) -> tuple[float, float]:
    """Return ``(Y_eps, Z_eps)`` for the transverse contact ratio ``eps_alpha``.

    ``Y_eps = 0.25 + 0.75 / eps_alpha`` (eq. 10-5) and
    ``Z_eps = sqrt((4 - eps_alpha) / 3)`` (eq. 10-9).
    """
    if contact_ratio < 1.0:
        raise ValidationError(
            "contact_ratio", "contact_ratio_below_one", {"contact_ratio": contact_ratio}
        )
    return 0.25 + 0.75 / contact_ratio, sqrt((4.0 - contact_ratio) / 3.0)


def zone_factor(pressure_angle_rad: float, working_pressure_angle_rad: float) -> float:
    """``Z_H = sqrt(2 cos(alpha') / (cos(alpha)^2 sin(alpha')))``.

    With the reference-circle force this is the exact Hertzian result for a
    profile-shifted pair; it reduces to ``sqrt(2 / (cos(alpha) sin(alpha)))``
    for standard gears.
    """
    return sqrt(
        2.0
        * cos(working_pressure_angle_rad)
        / (cos(pressure_angle_rad) ** 2 * sin(working_pressure_angle_rad))
    )


def bending_stress(
    load_factor: float,
    tangential_n: float,
    y_fa: float,
    y_sa: float,
    y_epsilon: float,
    face_width_mm: float,
    module_mm: float,
) -> float:
    """``sigma_F = K_F F_t Y_Fa Y_Sa Y_eps / (b m)`` in MPa (eq. 10-4)."""
    return load_factor * tangential_n * y_fa * y_sa * y_epsilon / (face_width_mm * module_mm)


def contact_stress(
    load_factor: float,
    tangential_n: float,
    face_width_mm: float,
    pinion_reference_diameter_mm: float,
    ratio: float,
    z_h: float,
    z_e: float,
    z_epsilon: float,
) -> float:
    """``sigma_H = Z_H Z_E Z_eps sqrt(K_H F_t (u + 1) / (b d1 u))`` in MPa (eq. 10-10)."""
    base = (
        load_factor
        * tangential_n
        * (ratio + 1.0)
        / (face_width_mm * pinion_reference_diameter_mm * ratio)
    )
    return z_h * z_e * z_epsilon * sqrt(base)


def stress_cycles(speed_rpm: float, life_hours: float, meshes_per_revolution: float = 1.0) -> float:
    """``N = 60 n j L_h`` (eq. 10-15); ``j = 1`` for a single gear pair."""
    return 60.0 * speed_rpm * meshes_per_revolution * life_hours


# ---------------------------------------------------------------------------
# Options and results
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class StrengthOptions:
    """Free choices of the check that are not part of the design input.

    Defaults are those of textbook example 10-1 and the course assignment:
    grade 7 accuracy, uniform load, asymmetric support, ``S_H = 1``,
    ``S_F = 1.4`` and forged-steel / forged-steel elasticity.
    """

    precision_grade: int = 7
    load_condition: str = "uniform"
    speed_increasing: bool = False
    support: str = "asymmetric"
    contact_safety_factor: float = 1.0
    bending_safety_factor: float = 1.4
    #: ``Z_E`` in ``MPa^0.5``; defaults to forged steel against forged steel.
    elastic_coefficient: float = 189.8
    #: ``[sigma_Hlim]`` overrides in MPa as ``(pinion, wheel)``; ``None`` uses
    #: the appendix A.7 database (MQ/ML mid values) for the given materials.
    contact_fatigue_limits_mpa: tuple[float, float] | None = None
    #: ``[sigma_Flim]`` overrides in MPa as ``(pinion, wheel)``.
    bending_fatigue_limits_mpa: tuple[float, float] | None = None


def _validate_fatigue_limits(override: object) -> None:
    """Reject an override that is not two positive finite MPa values."""
    if override is None:
        return
    if not isinstance(override, (tuple, list)) or len(override) != 2:
        raise ValidationError(
            "fatigue_limits", "fatigue_limits_invalid", {"override": override}
        )
    for value in override:
        try:
            positive("fatigue_limits", value)
        except ValidationError:
            raise ValidationError(
                "fatigue_limits", "fatigue_limits_invalid", {"override": override}
            ) from None


def validate_strength_options(options: StrengthOptions) -> None:
    """Validate every field of *options* and raise ``ValidationError``.

    The kernel and the parameter form share this check, so no option that
    can reach :func:`strength_check` produces a meaningless stress or an
    always-passing check.
    """
    if not isinstance(options, StrengthOptions):
        raise ValidationError(
            "options",
            "wrong_type",
            {"expected": "StrengthOptions", "actual": type(options).__name__},
        )
    integer(
        "precision_grade",
        options.precision_grade,
        minimum=MIN_PRECISION_GRADE,
        maximum=MAX_PRECISION_GRADE,
    )
    application_factor(options.load_condition)
    canonical_support(options.support)
    if not isinstance(options.speed_increasing, bool):
        raise ValidationError(
            "speed_increasing", "boolean_required", {"value": options.speed_increasing}
        )
    positive("contact_safety_factor", options.contact_safety_factor)
    positive("bending_safety_factor", options.bending_safety_factor)
    positive("elastic_coefficient", options.elastic_coefficient)
    _validate_fatigue_limits(options.contact_fatigue_limits_mpa)
    _validate_fatigue_limits(options.bending_fatigue_limits_mpa)


@dataclass(frozen=True, slots=True)
class BendingResult:
    """Bending check of one gear."""

    #: ``"pinion"`` or ``"wheel"``.
    gear: str
    teeth: int
    profile_shift: float
    #: Tooth form factor ``Y_Fa`` (table 10-5, with the profile-shift correction).
    y_fa: float
    #: Stress correction factor ``Y_Sa``.
    y_sa: float
    #: Contact ratio factor ``Y_eps`` (common to both gears).
    y_epsilon: float
    stress_cycles: float
    life_factor: float
    fatigue_limit_mpa: float
    safety_factor: float
    allowable_mpa: float
    stress_mpa: float

    @property
    def utilisation(self) -> float:
        """``sigma_F / [sigma_F]``; below 1 means the gear satisfies the check."""
        return self.stress_mpa / self.allowable_mpa

    @property
    def satisfied(self) -> bool:
        return self.stress_mpa <= self.allowable_mpa

    @property
    def margin_mpa(self) -> float:
        """``[sigma_F] - sigma_F`` in MPa; positive when the check passes."""
        return self.allowable_mpa - self.stress_mpa


@dataclass(frozen=True, slots=True)
class ContactResult:
    """Contact check of the pair (``sigma_H`` is the same on both flanks)."""

    z_h: float
    z_e: float
    z_epsilon: float
    stress_mpa: float
    #: Life factors ``K_HN`` of ``(pinion, wheel)``.
    life_factors: tuple[float, float]
    fatigue_limits_mpa: tuple[float, float]
    safety_factor: float
    #: Allowable contact stresses of ``(pinion, wheel)`` in MPa.
    allowable_mpa: tuple[float, float]

    @property
    def governing_allowable_mpa(self) -> float:
        """The smaller of the two allowable stresses, which governs the check."""
        return min(self.allowable_mpa)

    @property
    def governing_gear(self) -> str:
        return "pinion" if self.allowable_mpa[0] <= self.allowable_mpa[1] else "wheel"

    @property
    def utilisation(self) -> float:
        """``sigma_H / [sigma_H]``; below 1 means the pair satisfies the check."""
        return self.stress_mpa / self.governing_allowable_mpa

    @property
    def satisfied(self) -> bool:
        return self.stress_mpa <= self.governing_allowable_mpa

    @property
    def margin_mpa(self) -> float:
        return self.governing_allowable_mpa - self.stress_mpa


@dataclass(frozen=True, slots=True)
class StrengthReport:
    """Complete bending and contact fatigue check of a gear pair."""

    #: Reference-circle forces the checks are based on (``F_t = 2 T1 / d1``).
    forces: ForceComponents
    load_factors: LoadFactors
    pitch_line_velocity_m_s: float
    contact_ratio: float
    y_epsilon: float
    z_epsilon: float
    #: Common face width ``min(b1, b2)`` in mm.
    face_width_mm: float
    phi_d: float
    #: ``b / h`` used for ``K_Fbeta``.
    width_over_height: float
    bending: tuple[BendingResult, BendingResult]
    contact: ContactResult

    @property
    def pinion_bending(self) -> BendingResult:
        return self.bending[0]

    @property
    def wheel_bending(self) -> BendingResult:
        return self.bending[1]

    @property
    def satisfied(self) -> bool:
        """``True`` when both the bending and the contact checks pass."""
        return self.contact.satisfied and all(item.satisfied for item in self.bending)

    def remedies(self, language: str = "en") -> tuple[str, ...]:
        """Suggested changes for every check that fails, in textbook order.

        The quantitative hints hold the load factors and allowables fixed, so
        they are first estimates: re-run the check after changing the design.
        ``language`` selects the wording; the default English is what reports
        and exports use, while the GUI asks for Chinese.
        """
        suggestions: list[str] = []
        if not self.contact.satisfied:
            # With ``b = phi_d d1`` the contact stress scales as ``d1^(-3/2)``.
            needed = self.contact.utilisation ** (2.0 / 3.0)
            diameter = self.forces.pitch_diameter_mm
            suggestions.append(
                format_message(
                    "remedy_contact",
                    {"diameter": diameter, "grown": diameter * needed},
                    language=language,
                )
            )
        for item in self.bending:
            if item.satisfied:
                continue
            suggestions.append(
                format_message(
                    "remedy_bending",
                    {
                        "gear": format_message(f"gear_{item.gear}", language=language),
                        # ``sigma_F`` scales as ``m^(-2)`` (``F_t`` and
                        # ``b m`` both follow ``m``).
                        "stress": item.stress_mpa,
                        "allowable": item.allowable_mpa,
                        "factor": sqrt(item.utilisation),
                    },
                    language=language,
                )
            )
        return tuple(suggestions)

    def as_dict(self) -> dict[str, object]:
        """Plain-data view for the GUI, the report and the export."""
        return {
            "forces": self.forces.as_dict(),
            "load_factors": {
                "KA": self.load_factors.application,
                "KV": self.load_factors.dynamic,
                "KHalpha": self.load_factors.contact_transverse,
                "KHbeta": self.load_factors.contact_face,
                "KH": self.load_factors.contact,
                "KFalpha": self.load_factors.bending_transverse,
                "KFbeta": self.load_factors.bending_face,
                "KF": self.load_factors.bending,
            },
            "pitch_line_velocity_m_s": self.pitch_line_velocity_m_s,
            "contact_ratio": self.contact_ratio,
            "y_epsilon": self.y_epsilon,
            "z_epsilon": self.z_epsilon,
            "face_width_mm": self.face_width_mm,
            "phi_d": self.phi_d,
            "width_over_height": self.width_over_height,
            "bending": [
                {
                    "gear": item.gear,
                    "teeth": item.teeth,
                    "profile_shift": item.profile_shift,
                    "y_fa": item.y_fa,
                    "y_sa": item.y_sa,
                    "stress_cycles": item.stress_cycles,
                    "life_factor": item.life_factor,
                    "fatigue_limit_mpa": item.fatigue_limit_mpa,
                    "safety_factor": item.safety_factor,
                    "allowable_mpa": item.allowable_mpa,
                    "stress_mpa": item.stress_mpa,
                    "utilisation": item.utilisation,
                    "satisfied": item.satisfied,
                }
                for item in self.bending
            ],
            "contact": {
                "z_h": self.contact.z_h,
                "z_e": self.contact.z_e,
                "z_epsilon": self.contact.z_epsilon,
                "stress_mpa": self.contact.stress_mpa,
                "life_factors": self.contact.life_factors,
                "fatigue_limits_mpa": self.contact.fatigue_limits_mpa,
                "safety_factor": self.contact.safety_factor,
                "allowable_mpa": self.contact.allowable_mpa,
                "governing_allowable_mpa": self.contact.governing_allowable_mpa,
                "governing_gear": self.contact.governing_gear,
                "utilisation": self.contact.utilisation,
                "satisfied": self.contact.satisfied,
            },
            "satisfied": self.satisfied,
            "remedies": list(self.remedies()),
        }


# ---------------------------------------------------------------------------
# Check
# ---------------------------------------------------------------------------


def _limits(
    override: tuple[float, float] | None,
    materials: tuple[GearMaterial, GearMaterial],
    hardness: tuple[float, float],
    *,
    contact: bool,
) -> tuple[float, float]:
    if override is not None:
        return tuple(override)
    index = 0 if contact else 1
    return tuple(
        fatigue_limits(material, hbs)[index]
        for material, hbs in zip(materials, hardness, strict=True)
    )


def strength_check(
    design: GearDesignInput,
    geometry: GearPairGeometry | None = None,
    options: StrengthOptions | None = None,
) -> StrengthReport:
    """Run the bending and contact fatigue checks for ``design``.

    ``geometry`` may be supplied when it was computed already; it is derived
    from ``design.gear_pair`` otherwise.  ``options`` holds the free choices,
    see :class:`StrengthOptions`.
    """
    if not isinstance(design, GearDesignInput):
        raise ValidationError(
            "design",
            "wrong_type",
            {"expected": "GearDesignInput", "actual": type(design).__name__},
        )
    if geometry is not None and not isinstance(geometry, GearPairGeometry):
        raise ValidationError(
            "geometry",
            "wrong_type",
            {"expected": "GearPairGeometry", "actual": type(geometry).__name__},
        )
    options = StrengthOptions() if options is None else options
    validate_strength_options(options)

    geometry = geometry if geometry is not None else gear_pair_geometry(design.gear_pair)
    pair = design.gear_pair
    operating = design.operating_conditions
    materials = (design.pinion_material, design.wheel_material)
    hardness = (materials[0].hardness_hbs, materials[1].hardness_hbs)
    hardened = min(hardness) > HARD_FACE_HARDNESS_HBS

    # Reference-circle load, common face width and pitch line velocity.
    mesh: MeshForces = mesh_forces(geometry, operating)
    ft = mesh.reference.tangential_n
    d1 = geometry.pinion.reference_diameter_mm
    face_width = min(pair.pinion_face_width_mm, pair.wheel_face_width_mm)
    phi_d = face_width / d1
    velocity = pi * d1 * operating.pinion_speed_rpm / 60000.0

    # Load factors.
    k_a = application_factor(options.load_condition, speed_increasing=options.speed_increasing)
    k_v = dynamic_factor(velocity, options.precision_grade)
    k_h_alpha = tooth_load_distribution_factor(
        k_a * ft / face_width,
        hardened=hardened,
        helical=False,
        precision_grade=options.precision_grade,
    )
    k_h_beta = tooth_width_distribution_factor(
        phi_d,
        face_width,
        options.precision_grade,
        hardened=hardened,
        support=options.support,
    )
    tooth_height = geometry.pinion.full_tooth_height_mm
    k_f_beta = bending_tooth_width_distribution_factor(k_h_beta, face_width, tooth_height)
    load_factors = LoadFactors(
        application=k_a,
        dynamic=k_v,
        contact_transverse=k_h_alpha,
        contact_face=k_h_beta,
        bending_transverse=k_h_alpha,  # textbook: K_Falpha = K_Halpha for spur gears
        bending_face=k_f_beta,
    )

    # Contact-ratio factors, zone factor and stress cycles.
    y_epsilon, z_epsilon = contact_ratio_factors(geometry.contact_ratio)
    z_h = zone_factor(pair.pressure_angle_rad, geometry.working_pressure_angle_rad)
    n1 = stress_cycles(operating.pinion_speed_rpm, operating.life_hours)
    n2 = n1 / geometry.transmission_ratio

    # Bending, gear by gear.
    bending: list[BendingResult] = []
    h_limits = _limits(options.contact_fatigue_limits_mpa, materials, hardness, contact=True)
    f_limits = _limits(options.bending_fatigue_limits_mpa, materials, hardness, contact=False)
    for index, (name, gear, material, cycles) in enumerate(
        (
            ("pinion", geometry.pinion, materials[0], n1),
            ("wheel", geometry.wheel, materials[1], n2),
        )
    ):
        y_fa, y_sa = tooth_form_factors(
            gear.teeth,
            gear.profile_shift,
            tip_diameter_over_module=gear.tip_diameter_over_module,
        )
        life_factor = bending_life_factor(material, cycles, hardness[index])
        if options.bending_fatigue_limits_mpa is not None:
            allowable = life_factor * f_limits[index] / options.bending_safety_factor
        else:
            allowable = allowable_bending_stress(
                material,
                cycles,
                safety_factor=options.bending_safety_factor,
                hardness_hbs=hardness[index],
            )
        bending.append(
            BendingResult(
                gear=name,
                teeth=gear.teeth,
                profile_shift=gear.profile_shift,
                y_fa=y_fa,
                y_sa=y_sa,
                y_epsilon=y_epsilon,
                stress_cycles=cycles,
                life_factor=life_factor,
                fatigue_limit_mpa=f_limits[index],
                safety_factor=options.bending_safety_factor,
                allowable_mpa=allowable,
                stress_mpa=bending_stress(
                    load_factors.bending, ft, y_fa, y_sa, y_epsilon, face_width, pair.module_mm
                ),
            )
        )

    # Contact, same stress on both flanks.
    contact_life = tuple(
        contact_life_factor(material, cycles, hbs)
        for material, cycles, hbs in zip(materials, (n1, n2), hardness, strict=True)
    )
    if options.contact_fatigue_limits_mpa is not None:
        allowable_contact = tuple(
            factor * limit / options.contact_safety_factor
            for factor, limit in zip(contact_life, h_limits, strict=True)
        )
    else:
        allowable_contact = tuple(
            allowable_contact_stress(
                material, cycles, safety_factor=options.contact_safety_factor, hardness_hbs=hbs
            )
            for material, cycles, hbs in zip(materials, (n1, n2), hardness, strict=True)
        )
    contact = ContactResult(
        z_h=z_h,
        z_e=options.elastic_coefficient,
        z_epsilon=z_epsilon,
        stress_mpa=contact_stress(
            load_factors.contact,
            ft,
            face_width,
            d1,
            geometry.transmission_ratio,
            z_h,
            options.elastic_coefficient,
            z_epsilon,
        ),
        life_factors=contact_life,
        fatigue_limits_mpa=h_limits,
        safety_factor=options.contact_safety_factor,
        allowable_mpa=allowable_contact,
    )

    return StrengthReport(
        forces=mesh.reference,
        load_factors=load_factors,
        pitch_line_velocity_m_s=velocity,
        contact_ratio=geometry.contact_ratio,
        y_epsilon=y_epsilon,
        z_epsilon=z_epsilon,
        face_width_mm=face_width,
        phi_d=phi_d,
        width_over_height=face_width / tooth_height,
        bending=(bending[0], bending[1]),
        contact=contact,
    )
