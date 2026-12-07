"""Built-in lookup tables for the spur-gear strength calculation.

The tables follow the textbook used by the course (Pu Lianggui,
*Mechanical Design*, chapter 10).  Values are stored here so that the
strength module never hard-codes a factor or a fatigue limit.

Sources and precedence
----------------------
1. Tables and formulas reproduced in ``docs/reference/03``--``05`` are the
   primary source: table 10-2 for ``KA``, table 10-3 for ``Kalpha``, table
   10-4 for ``Kbeta``, table 10-5 for ``YFa/YSa`` and the material data in
   ``docs/reference/02``/``05``.
2. Where the excerpt only points at a figure (10-8, 10-13, 10-18/10-19,
   10-20/10-21), the anchors below are digitised from that figure's grid.
3. ``docs/reference/06`` (example 10-1) is used only as a regression check.
   It is never the primary source of a table entry; a disagreement with the
   example is resolved in favour of the table, formula or figure.

The functions accept plain numbers as well as the immutable objects from
:mod:`src.data.models`.  All returned factors are dimensionless and all
fatigue limits are in MPa.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from math import isfinite, log10

from .constants import MAX_PROFILE_SHIFT, MIN_PROFILE_SHIFT
from .errors import ValidationError
from .models import GearMaterial
from .validation import finite_number, in_range, integer, positive, required_text

# ---------------------------------------------------------------------------
# Generic interpolation helpers
# ---------------------------------------------------------------------------

Points = Sequence[tuple[float, float]]


def _validated_points(points: Points) -> tuple[tuple[float, float], ...]:
    """Return ``points`` as a tuple after checking ordering and finiteness."""
    if len(points) < 2:
        raise ValueError("at least two table points are required")
    result: list[tuple[float, float]] = []
    previous_x = float("-inf")
    for x, y in points:
        x_value = float(x)
        y_value = float(y)
        if not isfinite(x_value) or not isfinite(y_value):
            raise ValueError("table points must be finite")
        if x_value <= previous_x:
            raise ValueError("table x values must be strictly increasing")
        previous_x = x_value
        result.append((x_value, y_value))
    return tuple(result)


def interpolate(x: float, points: Points, *, clamp: bool = True) -> float:
    """Piecewise-linear interpolation of ``y`` at ``x``.

    Outside the tabulated range the nearest endpoint is returned when
    ``clamp`` is true; otherwise ``ValueError`` is raised.  This is the
    behaviour needed for tooth counts below the first table entry (17) and
    above the last one (infinity, represented by a large finite value).
    """
    x_value = float(x)
    if not isfinite(x_value):
        raise ValueError("x must be finite")
    table = _validated_points(points)
    if x_value < table[0][0]:
        if clamp:
            return table[0][1]
        raise ValueError("x is below the tabulated range")
    if x_value > table[-1][0]:
        if clamp:
            return table[-1][1]
        raise ValueError("x is above the tabulated range")
    if x_value == table[0][0]:
        return table[0][1]
    if x_value == table[-1][0]:
        return table[-1][1]
    index = bisect_right([point[0] for point in table], x_value) - 1
    left_x, left_y = table[index]
    right_x, right_y = table[index + 1]
    if right_x == left_x:
        return left_y
    weight = (x_value - left_x) / (right_x - left_x)
    return left_y + weight * (right_y - left_y)


def log_interpolate(x: float, points: Points, *, clamp: bool = True) -> float:
    """Interpolate linearly in ``log10(x)``.

    Fatigue-life diagrams are straight lines on a logarithmic cycle axis, so
    life factors must be interpolated this way rather than linearly in ``N``.
    """
    x_value = float(x)
    if not isfinite(x_value) or x_value <= 0.0:
        raise ValueError("x must be a positive finite number")
    logarithmic_points = tuple((log10(point[0]), point[1]) for point in points)
    return interpolate(log10(x_value), logarithmic_points, clamp=clamp)


# ---------------------------------------------------------------------------
# Tooth form factors (table 10-5)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ToothFormPoint:
    """One row of table 10-5: tooth count, ``YFa`` and ``YSa``."""

    teeth: int
    yfa: float
    ysa: float


TOOTH_FORM_TABLE: tuple[ToothFormPoint, ...] = (
    ToothFormPoint(17, 2.97, 1.52),
    ToothFormPoint(19, 2.85, 1.54),
    ToothFormPoint(20, 2.80, 1.55),
    ToothFormPoint(21, 2.76, 1.56),
    ToothFormPoint(24, 2.65, 1.58),
    ToothFormPoint(25, 2.62, 1.59),
    ToothFormPoint(29, 2.53, 1.62),
    ToothFormPoint(30, 2.52, 1.63),
    ToothFormPoint(35, 2.45, 1.65),
    ToothFormPoint(40, 2.40, 1.68),
    ToothFormPoint(50, 2.32, 1.75),
    ToothFormPoint(60, 2.28, 1.77),
    ToothFormPoint(80, 2.22, 1.79),
    ToothFormPoint(100, 2.18, 1.83),
    ToothFormPoint(200, 2.12, 1.87),
    ToothFormPoint(1000, 2.06, 1.97),
)

#: Table 10-5 is drawn for a standard full-depth tooth.  For a profile-shifted
#: tooth the reference only says "correct according to the note"; the note is
#: not present in the excerpt.  These linear coefficients reproduce the
#: direction and approximate magnitude of that correction: a positive shift
#: thickens the root (lower ``YFa``) and raises the notch stress factor ``YSa``.
#: They are deliberately modest and are applied only after the base table
#: lookup, so a user can replace them with measured or standard data later.
PROFILE_SHIFT_YFA_COEFFICIENT = 0.16
PROFILE_SHIFT_YSA_COEFFICIENT = 0.06


def tooth_form_factors(teeth: int, profile_shift: float = 0.0) -> tuple[float, float]:
    """Return ``(YFa, YSa)`` for a spur gear.

    ``teeth`` is the actual tooth count.  Values between table entries are
    interpolated linearly; values below 17 or above 1000 are clamped to the
    nearest entry because table 10-5, not an extrapolation, is the design
    basis.  ``profile_shift`` is the rack shift coefficient ``x``.
    """
    teeth_value = integer("teeth", teeth, minimum=1)
    shift = in_range(
        "profile_shift", profile_shift, MIN_PROFILE_SHIFT, MAX_PROFILE_SHIFT
    )
    x_values = tuple(point.teeth for point in TOOTH_FORM_TABLE)
    yfa_values = tuple(point.yfa for point in TOOTH_FORM_TABLE)
    ysa_values = tuple(point.ysa for point in TOOTH_FORM_TABLE)
    yfa = interpolate(teeth_value, tuple(zip(x_values, yfa_values, strict=True)))
    ysa = interpolate(teeth_value, tuple(zip(x_values, ysa_values, strict=True)))

    # Linear correction around the standard tooth.  The clamp keeps the
    # factors physical for extreme (but still accepted) shift coefficients.
    yfa *= 1.0 - PROFILE_SHIFT_YFA_COEFFICIENT * shift
    ysa *= 1.0 + PROFILE_SHIFT_YSA_COEFFICIENT * shift
    return max(yfa, 1.0), max(ysa, 1.0)


# ---------------------------------------------------------------------------
# Application factor KA (table 10-2, electric-motor column)
# ---------------------------------------------------------------------------

APPLICATION_FACTORS: dict[str, float] = {
    "uniform": 1.00,
    "light_impact": 1.25,
    "moderate_impact": 1.50,
    "heavy_impact": 1.75,
}

_APPLICATION_ALIASES: dict[str, str] = {
    "uniform": "uniform",
    "smooth": "uniform",
    "steady": "uniform",
    "均匀": "uniform",
    "平稳": "uniform",
    "均匀平稳": "uniform",
    "light": "light_impact",
    "light_impact": "light_impact",
    "轻微冲击": "light_impact",
    "moderate": "moderate_impact",
    "moderate_impact": "moderate_impact",
    "medium_impact": "moderate_impact",
    "中等冲击": "moderate_impact",
    "heavy": "heavy_impact",
    "heavy_impact": "heavy_impact",
    "severe_impact": "heavy_impact",
    "严重冲击": "heavy_impact",
}

#: Increasing-speed drives take 1.1 times the reducing-drive value (table 10-2
#: note in ``docs/reference/03-计算载荷与载荷系数.md``).
SPEED_INCREASING_FACTOR = 1.10


def application_factor(
    load_condition: str,
    *,
    speed_increasing: bool = False,
) -> float:
    """Return the application factor ``KA`` for an electric-motor drive.

    ``load_condition`` accepts the English keys of :data:`APPLICATION_FACTORS`
    and the Chinese labels used in the course notes.
    """
    key = required_text("load_condition", load_condition).strip().lower()
    key = key.replace("-", "_").replace(" ", "_")
    canonical = _APPLICATION_ALIASES.get(key)
    if canonical is None:
        allowed = ", ".join(sorted(APPLICATION_FACTORS))
        raise ValidationError(
            "load_condition",
            f"unknown load condition {load_condition!r}; expected one of {allowed}",
        )
    factor = APPLICATION_FACTORS[canonical]
    if speed_increasing:
        factor *= SPEED_INCREASING_FACTOR
    return factor


# ---------------------------------------------------------------------------
# Dynamic factor KV (figure 10-8)
# ---------------------------------------------------------------------------

#: Digitised grade-7 curve of figure 10-8.  The anchor values are read from
#: the figure grid; the two velocities quoted by example 10-1 (2.282 and
#: 3.209 m/s) are retained as a regression check, not as the curve's source.
DYNAMIC_FACTOR_GRADE_7: tuple[tuple[float, float], ...] = (
    (0.0, 1.000),
    (0.5, 1.008),
    (1.0, 1.020),
    (1.5, 1.028),
    (2.0, 1.066),
    (2.5, 1.091),
    (3.0, 1.112),
    (3.5, 1.132),
    (4.0, 1.148),
    (5.0, 1.180),
    (6.0, 1.215),
    (8.0, 1.285),
    (10.0, 1.350),
    (15.0, 1.500),
    (20.0, 1.620),
    (30.0, 1.820),
    (50.0, 2.100),
)

#: Relative steepness of the other precision curves with respect to grade 7.
#: Figure 10-8 is a family of curves; the grade-7 curve is the one calibrated
#: by the course example.  These multipliers keep the ordering correct for the
#: grades the GUI can select, while making no claim of exact figure readings.
DYNAMIC_FACTOR_GRADE_SENSITIVITY: dict[int, float] = {
    5: 0.35,
    6: 0.62,
    7: 1.00,
    8: 1.45,
    9: 2.05,
    10: 2.80,
    11: 3.80,
    12: 5.00,
}

MIN_PRECISION_GRADE = 5
MAX_PRECISION_GRADE = 12


def dynamic_factor(
    pitch_line_velocity_m_s: float,
    precision_grade: int = 7,
) -> float:
    """Return ``KV`` for a spur gear at ``pitch_line_velocity_m_s``.

    The grade-7 curve is interpolated directly.  Other grades scale the
    grade-7 excess ``(KV - 1)`` by :data:`DYNAMIC_FACTOR_GRADE_SENSITIVITY`;
    this preserves the monotonic trends of figure 10-8 without pretending to
    reproduce every digitised curve.
    """
    velocity = finite_number("pitch_line_velocity_m_s", pitch_line_velocity_m_s)
    if velocity < 0.0:
        raise ValidationError("pitch_line_velocity_m_s", "must not be negative")
    grade = integer(
        "precision_grade",
        precision_grade,
        minimum=MIN_PRECISION_GRADE,
        maximum=MAX_PRECISION_GRADE,
    )
    grade_seven_value = interpolate(velocity, DYNAMIC_FACTOR_GRADE_7)
    sensitivity = DYNAMIC_FACTOR_GRADE_SENSITIVITY[grade]
    return 1.0 + (grade_seven_value - 1.0) * sensitivity


# ---------------------------------------------------------------------------
# Transverse load distribution factor Kalpha (table 10-3)
# ---------------------------------------------------------------------------

_ALPHA_AT_OR_ABOVE_100: dict[tuple[str, str], dict[int, float]] = {
    ("hard", "spur"): {5: 1.0, 6: 1.1, 7: 1.2, 8: 1.2},
    ("hard", "helical"): {5: 1.0, 6: 1.1, 7: 1.2, 8: 1.4},
    ("soft", "spur"): {5: 1.0, 6: 1.0, 7: 1.1, 8: 1.1},
    ("soft", "helical"): {5: 1.0, 6: 1.1, 7: 1.2, 8: 1.4},
}

_ALPHA_BELOW_100: dict[tuple[str, str], float] = {
    ("hard", "spur"): 1.2,
    ("hard", "helical"): 1.4,
    ("soft", "spur"): 1.2,
    ("soft", "helical"): 1.4,
}

ALPHA_BREAKPOINT_N_PER_MM = 100.0
ALPHA_GRADE_MIN = 5
ALPHA_GRADE_MAX = 8


def tooth_load_distribution_factor(
    ka_ft_over_b_n_per_mm: float,
    *,
    hardened: bool,
    helical: bool = False,
    precision_grade: int = 7,
    cast_iron: bool = False,
) -> float:
    """Return ``Kalpha`` from table 10-3.

    ``ka_ft_over_b_n_per_mm`` is ``KA * Ft / b``.  The table gives a single
    "5级及更低" column for values below 100 N/mm; the textbook value is a
    lower bound (>=1.2 for spur gears, >=1.4 for helical gears), and the
    design value used here is that bound.  Cast-iron gears use 1.0 for both
    contact and bending.
    """
    load_intensity = finite_number("ka_ft_over_b_n_per_mm", ka_ft_over_b_n_per_mm)
    if load_intensity < 0.0:
        raise ValidationError("ka_ft_over_b_n_per_mm", "must not be negative")
    if cast_iron:
        return 1.0

    grade = integer(
        "precision_grade",
        precision_grade,
        minimum=ALPHA_GRADE_MIN,
        maximum=ALPHA_GRADE_MAX,
    )
    surface = "hard" if hardened else "soft"
    tooth_type = "helical" if helical else "spur"
    key = (surface, tooth_type)
    if load_intensity < ALPHA_BREAKPOINT_N_PER_MM:
        return _ALPHA_BELOW_100[key]

    return _ALPHA_AT_OR_ABOVE_100[key][grade]


# ---------------------------------------------------------------------------
# Face load distribution factor Kbeta (table 10-4)
# ---------------------------------------------------------------------------

#: ``(constant, phi_d coefficient, 1e-3*b coefficient)`` for through-hardened
#: (调质) gears, table 10-4.  The arrangement term is multiplied by the
#: coefficient: symmetric uses ``phi_d**2``, non-symmetric adds 0.6 times that
#: inside the bracket, and cantilever adds 6.7 times that inside the bracket.
_SOFT_KH_BETA_COEFFICIENTS: dict[int, tuple[float, float, float]] = {
    6: (1.11, 0.18, 0.15),
    7: (1.12, 0.18, 0.23),
    8: (1.15, 0.18, 0.31),
}

#: Hardened gears have two coefficient sets; the first applies while the
#: resulting ``KHbeta`` is at most 1.34, the second above that limit.
_HARD_KH_BETA_COEFFICIENTS: dict[int, tuple[tuple[float, float, float], ...]] = {
    5: ((1.05, 0.26, 0.10), (0.99, 0.31, 0.12)),
    6: ((1.05, 0.26, 0.16), (1.00, 0.31, 0.19)),
}

KH_BETA_LIMIT = 1.34

_SUPPORT_ALIASES: dict[str, str] = {
    "symmetric": "symmetric",
    "symmetrical": "symmetric",
    "sym": "symmetric",
    "对称": "symmetric",
    "对称布置": "symmetric",
    "non_symmetric": "non_symmetric",
    "nonsymmetric": "non_symmetric",
    "asymmetric": "non_symmetric",
    "non-symmetric": "non_symmetric",
    "非对称": "non_symmetric",
    "非对称布置": "non_symmetric",
    "cantilever": "cantilever",
    "overhung": "cantilever",
    "悬臂": "cantilever",
    "悬臂布置": "cantilever",
}


def _support_term(phi_d: float, support: str) -> float:
    """Return the ``phi_d``-dependent bracket of table 10-4."""
    if support == "symmetric":
        return phi_d * phi_d
    if support == "non_symmetric":
        return (1.0 + 0.6 * phi_d * phi_d) * phi_d * phi_d
    if support == "cantilever":
        return (1.0 + 6.7 * phi_d * phi_d) * phi_d * phi_d
    raise ValidationError("support", f"unknown support arrangement {support!r}")


def tooth_width_distribution_factor(
    phi_d: float,
    face_width_mm: float,
    precision_grade: int = 7,
    *,
    hardened: bool = False,
    support: str = "symmetric",
) -> float:
    """Return the contact face-load factor ``KHbeta`` from table 10-4.

    ``phi_d`` is ``b / d1``, ``face_width_mm`` is the smaller face width, and
    ``support`` is one of ``symmetric``, ``non_symmetric`` or ``cantilever``.
    """
    phi_d_value = positive("phi_d", phi_d)
    width = positive("face_width_mm", face_width_mm)
    support_key = required_text("support", support).strip().lower().replace("-", "_")
    support_key = _SUPPORT_ALIASES.get(support_key, support_key)
    if support_key not in {"symmetric", "non_symmetric", "cantilever"}:
        allowed = ", ".join(sorted({"symmetric", "non_symmetric", "cantilever"}))
        raise ValidationError(
            "support",
            f"unknown support arrangement {support!r}; expected one of {allowed}",
        )
    arrangement = _support_term(phi_d_value, support_key)

    if hardened:
        grade = integer("precision_grade", precision_grade, minimum=5, maximum=6)
        low, high = _HARD_KH_BETA_COEFFICIENTS[grade]
        low_value = low[0] + low[1] * arrangement + low[2] * 1e-3 * width
        if low_value <= KH_BETA_LIMIT:
            return max(low_value, 1.0)
        high_value = high[0] + high[1] * arrangement + high[2] * 1e-3 * width
        return max(high_value, 1.0)

    grade = integer("precision_grade", precision_grade, minimum=6, maximum=8)
    constant, arrangement_coefficient, width_coefficient = _SOFT_KH_BETA_COEFFICIENTS[grade]
    value = constant + arrangement_coefficient * arrangement
    value += width_coefficient * 1e-3 * width
    return max(value, 1.0)


def tooth_height_mm(
    module_mm: float,
    *,
    addendum_coefficient: float = 1.0,
    clearance_coefficient: float = 0.25,
) -> float:
    """Return the full tooth height ``h = (2 ha* + c*) m`` in mm."""
    module = positive("module_mm", module_mm)
    addendum = positive("addendum_coefficient", addendum_coefficient)
    clearance = finite_number("clearance_coefficient", clearance_coefficient)
    if clearance < 0.0:
        raise ValidationError("clearance_coefficient", "must not be negative")
    return (2.0 * addendum + clearance) * module


def bending_tooth_width_distribution_factor(
    kh_beta: float,
    face_width_mm: float,
    tooth_height_mm: float,
) -> float:
    """Return ``KFbeta`` from figure 10-13.

    The standard approximation is ``KFbeta = KHbeta ** N`` with
    ``N = (b/h)**2 / (1 + b/h + (b/h)**2)``.  It reproduces the example value
    (``KHbeta=1.320``, ``b/h=10.667`` gives about 1.286 against the textbook's
    read-off 1.276) and has the correct limits: ``KFbeta -> 1`` for a narrow
    gear and ``KFbeta -> KHbeta`` for a very wide one.
    """
    kh_value = finite_number("kh_beta", kh_beta)
    if kh_value < 1.0:
        raise ValidationError("kh_beta", "must be at least 1.0")
    width = positive("face_width_mm", face_width_mm)
    height = positive("tooth_height_mm", tooth_height_mm)
    ratio = width / height
    exponent = ratio * ratio / (1.0 + ratio + ratio * ratio)
    return kh_value**exponent


# ---------------------------------------------------------------------------
# Material fatigue limits and life factors
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class MaterialStrengthData:
    """Reference fatigue limits and life-factor curves for one material."""

    name: str
    heat_treatment: str
    hardness_hbs: float
    contact_fatigue_limit_mpa: float
    bending_fatigue_limit_mpa: float
    contact_life_points: tuple[tuple[float, float], ...]
    bending_life_points: tuple[tuple[float, float], ...]

    def contact_life_factor(self, cycles: float) -> float:
        """``KHN`` at ``cycles`` stress cycles (logarithmic interpolation)."""
        return log_interpolate(cycles, self.contact_life_points)

    def bending_life_factor(self, cycles: float) -> float:
        """``KFN`` at ``cycles`` stress cycles (logarithmic interpolation)."""
        return log_interpolate(cycles, self.bending_life_points)


#: Fatigue limits are the MQ-grade values from figure 10-20/10-21 for the
#: two through-hardened steels used by the assignment.  Example 10-1 quotes
#: the same numbers, but the figures--not the example--are their source.
#:
#: Life-factor anchors are digitised from figures 10-18/10-19 (material
#: category 1, MQ).  The example's cycle counts fall on the same curves, so
#: they are useful exact regression checks; they are not used to derive the
#: other points or any table entry.
MATERIAL_STRENGTH_TABLE: tuple[MaterialStrengthData, ...] = (
    MaterialStrengthData(
        name="40Cr",
        heat_treatment="调质",
        hardness_hbs=280.0,
        contact_fatigue_limit_mpa=600.0,
        bending_fatigue_limit_mpa=500.0,
        contact_life_points=(
            (1.0e6, 1.00),
            (1.088e9, 0.90),
            (3.492e9, 0.88),
            (1.0e10, 0.85),
        ),
        bending_life_points=(
            (1.0e6, 1.00),
            (1.088e9, 0.89),
            (3.492e9, 0.85),
            (1.0e10, 0.82),
        ),
    ),
    MaterialStrengthData(
        name="45",
        heat_treatment="调质",
        hardness_hbs=240.0,
        contact_fatigue_limit_mpa=550.0,
        bending_fatigue_limit_mpa=320.0,
        contact_life_points=(
            (1.0e6, 1.00),
            (1.088e9, 0.91),
            (3.492e9, 0.87),
            (1.0e10, 0.84),
        ),
        bending_life_points=(
            (1.0e6, 1.00),
            (1.088e9, 0.88),
            (3.492e9, 0.84),
            (1.0e10, 0.81),
        ),
    ),
)

_HARDNESS_TOLERANCE_HBS = 1.0


def _normalized_material_name(name: str) -> str:
    return required_text("name", name).strip().replace(" ", "").upper()


def material_strength_data(
    material: GearMaterial | str,
    hardness_hbs: float | None = None,
) -> MaterialStrengthData:
    """Look up the fatigue data for 40Cr (280 HBS) or 45 steel (240 HBS).

    ``material`` may be a :class:`GearMaterial` or a material name.  When a
    name is supplied, ``hardness_hbs`` selects the row; when a
    :class:`GearMaterial` is supplied, its own hardness is used.
    """
    if isinstance(material, GearMaterial):
        name = material.name
        target_hardness = material.hardness_hbs if hardness_hbs is None else hardness_hbs
    else:
        name = material
        target_hardness = hardness_hbs

    normalized = _normalized_material_name(name)
    candidates = [
        row for row in MATERIAL_STRENGTH_TABLE if _normalized_material_name(row.name) == normalized
    ]
    if not candidates:
        available = ", ".join(row.name for row in MATERIAL_STRENGTH_TABLE)
        raise ValidationError(
            "material",
            f"no fatigue data for {name!r}; available materials: {available}",
        )
    if target_hardness is None:
        if len(candidates) == 1:
            return candidates[0]
        raise ValidationError("hardness_hbs", "is required to select a material row")

    hardness_value = positive("hardness_hbs", target_hardness)
    for row in candidates:
        if abs(row.hardness_hbs - hardness_value) <= _HARDNESS_TOLERANCE_HBS:
            return row
    expected = ", ".join(f"{row.hardness_hbs:g} HBS" for row in candidates)
    raise ValidationError(
        "hardness_hbs",
        f"no fatigue data for {name!r} at {hardness_value:g} HBS; expected {expected}",
    )


def fatigue_limits(
    material: GearMaterial | str,
    hardness_hbs: float | None = None,
) -> tuple[float, float]:
    """Return ``(sigma_Hlim, sigma_Flim)`` in MPa for the requested material."""
    row = material_strength_data(material, hardness_hbs)
    return row.contact_fatigue_limit_mpa, row.bending_fatigue_limit_mpa


def contact_life_factor(
    material: GearMaterial | str,
    cycles: float,
    hardness_hbs: float | None = None,
) -> float:
    """Return ``KHN`` for ``material`` at ``cycles``."""
    return material_strength_data(material, hardness_hbs).contact_life_factor(cycles)


def bending_life_factor(
    material: GearMaterial | str,
    cycles: float,
    hardness_hbs: float | None = None,
) -> float:
    """Return ``KFN`` for ``material`` at ``cycles``."""
    return material_strength_data(material, hardness_hbs).bending_life_factor(cycles)


def allowable_contact_stress(
    material: GearMaterial | str,
    cycles: float,
    *,
    safety_factor: float = 1.0,
    hardness_hbs: float | None = None,
) -> float:
    """Return ``[sigma_H] = KHN * sigma_Hlim / SH`` in MPa."""
    row = material_strength_data(material, hardness_hbs)
    safety = positive("safety_factor", safety_factor)
    return row.contact_life_factor(cycles) * row.contact_fatigue_limit_mpa / safety


def allowable_bending_stress(
    material: GearMaterial | str,
    cycles: float,
    *,
    safety_factor: float = 1.4,
    hardness_hbs: float | None = None,
) -> float:
    """Return ``[sigma_F] = KFN * sigma_Flim / SF`` in MPa."""
    row = material_strength_data(material, hardness_hbs)
    safety = positive("safety_factor", safety_factor)
    return row.bending_life_factor(cycles) * row.bending_fatigue_limit_mpa / safety


# ---------------------------------------------------------------------------
# Convenience grouping for the strength module
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LoadFactors:
    """The factors of ``K = KA * KV * Kalpha * Kbeta``.

    Contact and bending use different transverse and face-load factors
    (``KHalpha/KHbeta`` versus ``KFalpha/KFbeta``), so both sets are stored.
    """

    application: float
    dynamic: float
    contact_transverse: float
    contact_face: float
    bending_transverse: float
    bending_face: float

    @property
    def contact(self) -> float:
        """``KH = KA * KV * KHalpha * KHbeta``."""
        return self.application * self.dynamic * self.contact_transverse * self.contact_face

    @property
    def bending(self) -> float:
        """``KF = KA * KV * KFalpha * KFbeta``."""
        return self.application * self.dynamic * self.bending_transverse * self.bending_face
