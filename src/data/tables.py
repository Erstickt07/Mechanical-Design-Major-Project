"""Built-in lookup tables for the spur-gear strength calculation.

The tables follow the textbook used by the course (Pu Lianggui,
*Mechanical Design*, chapter 10).  Values are stored here so that the
strength module never hard-codes a factor or a fatigue limit.

Sources and precedence
----------------------
1. Tables and formulas reproduced in ``docs/reference/03``--``05`` are the
   primary source: table 10-1 for material properties (``docs/reference/02``),
   table 10-2 for ``KA``, table 10-3 for ``Kalpha``, table 10-4 for ``Kbeta``
   and table 10-5 for ``YFa/YSa``.  Complete table 10-1 and 10-3 transcriptions
   live in ``docs/reference/07-计算数据附录.md`` (A.1 and A.2).
2. Where the excerpt only points at a figure (10-8, 10-13, 10-18/10-19,
   10-20/10-21), the anchors below are digitised from that figure's grid.
   Their reproduction status and pending source images are tracked in appendix
   A.3--A.7; do not treat those anchors as textbook table values.
3. ``docs/reference/06`` (example 10-1) is used only as a regression check.
   It is never the primary source of a table entry; a disagreement with the
   example is resolved in favour of the table, formula or figure.
4. Each lookup constant below carries a comment naming its docs section or
   appendix entry so that every stored value can be checked without external
   web resources (issue #16 acceptance criterion).

The functions accept plain numbers as well as the immutable objects from
:mod:`src.data.models`.  All returned factors are dimensionless and all
fatigue limits are in MPa.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from math import acos, cos, isfinite, log, log10, pi, radians, sin, sqrt, tan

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


#: Source: table 10-5 in ``docs/reference/04`` and appendix A.3 (textbook
#: screenshot, 2026-12-07).  The last table column is z = infinity; it is
#: stored as 1000 so the generic interpolation helper stays finite.
TOOTH_FORM_INFINITY_TEETH = 1000
TOOTH_FORM_TABLE: tuple[ToothFormPoint, ...] = (
    ToothFormPoint(17, 2.97, 1.52),
    ToothFormPoint(18, 2.91, 1.53),
    ToothFormPoint(19, 2.85, 1.54),
    ToothFormPoint(20, 2.80, 1.55),
    ToothFormPoint(21, 2.76, 1.56),
    ToothFormPoint(22, 2.72, 1.57),
    ToothFormPoint(23, 2.69, 1.575),
    ToothFormPoint(24, 2.65, 1.58),
    ToothFormPoint(25, 2.62, 1.59),
    ToothFormPoint(26, 2.60, 1.595),
    ToothFormPoint(27, 2.57, 1.60),
    ToothFormPoint(28, 2.55, 1.61),
    ToothFormPoint(29, 2.53, 1.62),
    ToothFormPoint(30, 2.52, 1.625),
    ToothFormPoint(35, 2.45, 1.65),
    ToothFormPoint(40, 2.40, 1.67),
    ToothFormPoint(45, 2.35, 1.68),
    ToothFormPoint(50, 2.32, 1.70),
    ToothFormPoint(60, 2.28, 1.73),
    ToothFormPoint(70, 2.24, 1.75),
    ToothFormPoint(80, 2.22, 1.77),
    ToothFormPoint(90, 2.20, 1.78),
    ToothFormPoint(100, 2.18, 1.79),
    ToothFormPoint(150, 2.14, 1.83),
    ToothFormPoint(200, 2.12, 1.865),
    ToothFormPoint(TOOTH_FORM_INFINITY_TEETH, 2.06, 1.97),
)

#: Basic-rack parameters from table 10-5 footnote ① (appendix A.3).  They are
#: the rack/tool parameters, not the gear's addendum diameter.
TOOTH_FORM_PRESSURE_ANGLE_DEG = 20.0
TOOTH_FORM_ADDENDUM_COEFFICIENT = 1.0
TOOTH_FORM_CLEARANCE_COEFFICIENT = 0.25
TOOTH_FORM_TOOL_TIP_RADIUS_COEFFICIENT = 0.38
TOOTH_FORM_TOOL_TOP_LAND_COEFFICIENT = 0.0


def analytic_tip_form_factors(
    teeth: int,
    profile_shift: float = 0.0,
    *,
    tip_diameter_over_module: float | None = None,
) -> tuple[float, float]:
    """Return raw branch-A (tip-loaded) ``(YFa, YSa)`` from appendix A.3.

    Branch A is the textbook / GB/T 3480-1997 method-2 basis: the load acts at
    the gear tip ``d_an``, and the caller must still multiply by
    ``Yε = 0.25 + 0.75/εα`` in the bending formula.  Formulae follow
    GB/T 3480.3-2021 / ISO 6336-3:2019 for the 30°-tangent root geometry, but
    with the tip-loading branch selected to match table 10-5.

    ``tip_diameter_over_module`` is the actual ``d_a / m_n``.  By default no
    addendum shortening is assumed (``d_a/m_n = z + 2(ha* + x)``); pass the
    real value from the geometry module when a shifted pair has ``Δy``.
    """
    teeth_value = integer("teeth", teeth, minimum=1)
    shift = in_range(
        "profile_shift", profile_shift, MIN_PROFILE_SHIFT, MAX_PROFILE_SHIFT
    )
    alpha = radians(TOOTH_FORM_PRESSURE_ANGLE_DEG)
    ha_star = TOOTH_FORM_ADDENDUM_COEFFICIENT
    hf_p_star = ha_star + TOOTH_FORM_CLEARANCE_COEFFICIENT
    rho_p_star = TOOTH_FORM_TOOL_TIP_RADIUS_COEFFICIENT
    s_pr_star = TOOTH_FORM_TOOL_TOP_LAND_COEFFICIENT
    z = float(teeth_value)

    e_star = (
        pi / 4.0
        - hf_p_star * tan(alpha)
        + s_pr_star / cos(alpha)
        - (1.0 - sin(alpha)) * rho_p_star / cos(alpha)
    )
    g = rho_p_star - hf_p_star + shift
    h_coefficient = 2.0 / z * (pi / 2.0 - e_star) - pi / 3.0
    a = 2.0 * g / z

    theta = pi / 6.0
    for _ in range(60):
        derivative = 1.0 - a / cos(theta) ** 2
        if abs(derivative) < 1.0e-12:
            raise ValidationError("profile_shift", "theta_singular")
        residual = theta - a * tan(theta) + h_coefficient
        step = residual / derivative
        theta -= step
        if abs(step) <= 1.0e-12:
            break
    else:
        raise ValidationError("profile_shift", "theta_not_converged")

    s_fn_star = z * sin(pi / 3.0 - theta) + sqrt(3.0) * (g / cos(theta) - rho_p_star)
    root_denominator = cos(theta) * (z * cos(theta) ** 2 - 2.0 * g)
    if root_denominator <= 0.0:
        raise ValidationError("profile_shift", "invalid_root_geometry")
    rho_f_star = rho_p_star + 2.0 * g * g / root_denominator

    if tip_diameter_over_module is None:
        tip_ratio = z + 2.0 * (ha_star + shift)
    else:
        tip_ratio = positive("tip_diameter_over_module", tip_diameter_over_module)
    base_ratio = z * cos(alpha)
    if tip_ratio <= base_ratio:
        raise ValidationError(
            "tip_diameter_over_module", "tip_too_small_for_base"
        )

    alpha_l = acos(base_ratio / tip_ratio)
    inv = lambda value: tan(value) - value  # noqa: E731
    gamma_l = (pi / 2.0 + 2.0 * shift * tan(alpha)) / z + inv(alpha) - inv(alpha_l)
    alpha_fan = alpha_l - gamma_l
    h_fa_star = 0.5 * (
        (cos(gamma_l) - sin(gamma_l) * tan(alpha_fan)) * tip_ratio
        - z * cos(pi / 3.0 - theta)
        - g / cos(theta)
        + rho_p_star
    )
    if h_fa_star <= 0.0:
        raise ValidationError("profile_shift", "tip_load_arm_non_positive")

    y_fa = 6.0 * h_fa_star * cos(alpha_fan) / (s_fn_star**2 * cos(alpha))
    length_ratio = s_fn_star / h_fa_star
    q_s = s_fn_star / (2.0 * rho_f_star)
    if not 1.0 <= q_s < 8.0:
        raise ValidationError("profile_shift", "qs_out_of_range")
    y_sa = (1.2 + 0.13 * length_ratio) * q_s ** (1.0 / (1.21 + 2.3 / length_ratio))
    return y_fa, y_sa


def tooth_form_factors(
    teeth: int,
    profile_shift: float = 0.0,
    *,
    tip_diameter_over_module: float | None = None,
) -> tuple[float, float]:
    """Return ``(YFa, YSa)`` for a spur gear (table 10-5 / appendix A.3).

    ``teeth`` is the actual tooth count.  Values between table entries are
    interpolated linearly; values below 17 or above 1000 are clamped to the
    nearest entry because table 10-5, not an extrapolation, is the design
    basis.  ``profile_shift`` is the rack shift coefficient ``x``.

    With ``x = 0`` and no explicit tip diameter the textbook table is returned
    exactly.  Otherwise the branch-A analytic result is normalised by its
    ``x = 0`` counterpart and applied to the table value, so the shift
    correction follows the standard geometry while the zero point stays
    anchored to table 10-5.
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

    if shift == 0.0 and tip_diameter_over_module is None:
        return yfa, ysa

    shifted_yfa, shifted_ysa = analytic_tip_form_factors(
        teeth_value, shift, tip_diameter_over_module=tip_diameter_over_module
    )
    reference_yfa, reference_ysa = analytic_tip_form_factors(teeth_value, 0.0)
    yfa *= shifted_yfa / reference_yfa
    ysa *= shifted_ysa / reference_ysa
    return max(yfa, 1.0), max(ysa, 1.0)


# ---------------------------------------------------------------------------
# Application factor KA (table 10-2, electric-motor column)
# ---------------------------------------------------------------------------

#: Source: table 10-2 (electric-motor column) in ``docs/reference/03`` §二.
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
            "unknown_load_condition",
            {"value": load_condition, "allowed": allowed},
        )
    factor = APPLICATION_FACTORS[canonical]
    if speed_increasing:
        factor *= SPEED_INCREASING_FACTOR
    return factor


# ---------------------------------------------------------------------------
# Dynamic factor KV (figure 10-8, original analytic formula)
# Source: docs/reference/07-计算数据附录.md A.4 and docs/reference/03 §三.
# The formula is the simplified AGMA / 齿轮手册 (2nd ed., ref. [37]) basis of
# figure 10-8; no digitised curves are used any more.
# ---------------------------------------------------------------------------

MIN_PRECISION_GRADE = 5
MAX_PRECISION_GRADE = 12
MIN_ACCURACY_COEFFICIENT = 5
MAX_ACCURACY_COEFFICIENT = 12


def transmission_accuracy_coefficient(
    teeth: int,
    module_mm: float,
    fpt_um: float,
) -> int:
    """Return the handbook coefficient ``C`` from ``z``, ``m_n`` and ``f_pt``.

    Formula from 齿轮手册 (2nd ed.), reproduced in appendix A.4.  ``f_pt`` is
    in micrometres and ``m_n`` in millimetres.  The result is rounded and
    clamped to the 5--12 range used by figure 10-8.
    """
    teeth_value = integer("teeth", teeth, minimum=1)
    module = positive("module_mm", module_mm)
    fpt = positive("fpt_um", fpt_um)
    value = (
        -0.5048 * log(teeth_value)
        - 1.144 * log(module)
        + 2.852 * log(fpt)
        + 3.32
    )
    return max(MIN_ACCURACY_COEFFICIENT, min(MAX_ACCURACY_COEFFICIENT, round(value)))


def dynamic_factor_constants(
    accuracy_coefficient: int,
) -> tuple[float, float, float]:
    """Return ``(B, A, v_max)`` for one figure-10-8 coefficient ``C``.

    ``v_max`` is in m/s.  For ``C <= 5`` the handbook gives ``Kv = 1.0--1.1``;
    the code uses the lower bound (``B = 0``, ``Kv = 1``).
    """
    coefficient = integer(
        "accuracy_coefficient",
        accuracy_coefficient,
        minimum=MIN_ACCURACY_COEFFICIENT,
        maximum=MAX_ACCURACY_COEFFICIENT,
    )
    if coefficient <= 5:
        b = 0.0
        a = 50.0 + 56.0 * (1.0 - b)
    else:
        b = 0.25 * (coefficient - 5.0) ** (2.0 / 3.0)
        a = 50.0 + 56.0 * (1.0 - b)
    v_max = (a + (14.0 - coefficient)) ** 2 / 200.0
    return b, a, v_max


def dynamic_factor(
    pitch_line_velocity_m_s: float,
    precision_grade: int = 7,
    *,
    transmission_accuracy_coefficient: int | None = None,
) -> float:
    """Return ``KV`` from the analytic basis of figure 10-8 (appendix A.4).

    ``B = 0.25(C - 5)^(2/3)``, ``A = 50 + 56(1 - B)`` and
    ``Kv = [(A + sqrt(200 v)) / A]^B`` with ``v`` in m/s.  Above
    ``v_max = [A + (14 - C)]² / 200`` the handbook requires a dynamic
    analysis; this function clamps to the curve endpoint instead.

    The textbook notes that reading ``C`` as the gear precision grade is
    conservative.  By default ``C = precision_grade``; pass the computed
    ``transmission_accuracy_coefficient`` when ``f_pt`` is known for a less
    conservative value.
    """
    velocity = finite_number("pitch_line_velocity_m_s", pitch_line_velocity_m_s)
    if velocity < 0.0:
        raise ValidationError("pitch_line_velocity_m_s", "not_negative")
    grade = integer(
        "precision_grade",
        precision_grade,
        minimum=MIN_PRECISION_GRADE,
        maximum=MAX_PRECISION_GRADE,
    )
    if transmission_accuracy_coefficient is None:
        coefficient = grade
    else:
        coefficient = integer(
            "transmission_accuracy_coefficient",
            transmission_accuracy_coefficient,
            minimum=MIN_ACCURACY_COEFFICIENT,
            maximum=MAX_ACCURACY_COEFFICIENT,
        )
    b, a, v_max = dynamic_factor_constants(coefficient)
    if b == 0.0:
        return 1.0
    bounded_velocity = min(velocity, v_max)
    return ((a + sqrt(200.0 * bounded_velocity)) / a) ** b


# ---------------------------------------------------------------------------
# Transverse load distribution factor Kalpha (table 10-3)
# Source: docs/reference/07-计算数据附录.md A.2 and docs/reference/03 §四.
# ---------------------------------------------------------------------------

#: ``KA*Ft/b >= 100 N/mm`` branch of table 10-3.  The repeated 1.0 values
#: expand the original merged cells: grades 5--6 for hard spur gears and
#: grades 5--7 for soft spur gears.  KHalpha and KFalpha share each row.
_ALPHA_AT_OR_ABOVE_100: dict[tuple[str, str], dict[int, float]] = {
    ("hard", "spur"): {5: 1.0, 6: 1.0, 7: 1.1, 8: 1.2},
    ("hard", "helical"): {5: 1.0, 6: 1.1, 7: 1.2, 8: 1.4},
    ("soft", "spur"): {5: 1.0, 6: 1.0, 7: 1.0, 8: 1.1},
    ("soft", "helical"): {5: 1.0, 6: 1.1, 7: 1.2, 8: 1.4},
}

#: ``KA*Ft/b < 100 N/mm`` branch (the "5级或更低" column).  Table 10-3 gives
#: only lower bounds, so these are design values, not exact table readings.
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
) -> float:
    """Return ``Kalpha`` from table 10-3 (appendix A.2).

    ``ka_ft_over_b_n_per_mm`` is ``KA * Ft / b``; ``precision_grade`` must
    already be the lower of the two meshing gears' grades (footnote ①).
    Below 100 N/mm the table gives only lower bounds (>=1.2 for spur gears,
    >=1.4 for helical gears), and the design value used here is that bound.
    Footnote ③ says the table also applies to grey and nodular cast iron, so
    no separate cast-iron override is applied.
    """
    load_intensity = finite_number("ka_ft_over_b_n_per_mm", ka_ft_over_b_n_per_mm)
    if load_intensity < 0.0:
        raise ValidationError("ka_ft_over_b_n_per_mm", "not_negative")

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

#: Face-width coefficient nodes phi_d = b/d1 (table 10-4 row blocks).
KH_BETA_PHI_D_NODES: tuple[float, ...] = (0.2, 0.4, 0.6, 0.8, 1.0, 1.2)

#: Face-width nodes in mm (table 10-4 columns inside each phi_d block).
KH_BETA_WIDTH_NODES: tuple[float, ...] = (40.0, 80.0, 120.0, 160.0, 200.0)

#: Specification of each row's 15 values in order:
#: ``(hardened, support, precision_grade)``.  Soft-face gears carry grades
#: 6/7/8; hardened gears carry grades 5/6.
KH_BETA_COLUMNS: tuple[tuple[bool, str, int], ...] = (
    (False, "symmetric", 6),
    (False, "symmetric", 7),
    (False, "symmetric", 8),
    (False, "non_symmetric", 6),
    (False, "non_symmetric", 7),
    (False, "non_symmetric", 8),
    (False, "cantilever", 6),
    (False, "cantilever", 7),
    (False, "cantilever", 8),
    (True, "symmetric", 5),
    (True, "symmetric", 6),
    (True, "non_symmetric", 5),
    (True, "non_symmetric", 6),
    (True, "cantilever", 5),
    (True, "cantilever", 6),
)


@dataclass(frozen=True, slots=True)
class KHBetaRow:
    """One (phi_d, face width) block of table 10-4 with its 15 column values."""

    phi_d: float
    face_width_mm: float
    values: tuple[float, ...]


#: Complete table 10-4 (contact face-load factor KHbeta): 30 blocks x 15 values.
#: Source: ``docs/reference/03`` §五 transcribed in issue #15.
#: The textbook gives KHbeta only as this lookup table, not as an empirical
#: formula, so this is the authoritative source; no empirical formula is used.
KH_BETA_TABLE: tuple[KHBetaRow, ...] = (
    KHBetaRow(0.2, 40.0, (1.052, 1.066, 1.109, 1.053, 1.066, 1.109, 1.054, 1.067, 1.111, 1.064, 1.067, 1.065, 1.067, 1.070, 1.070)),
    KHBetaRow(0.2, 80.0, (1.058, 1.075, 1.121, 1.059, 1.075, 1.121, 1.060, 1.077, 1.123, 1.068, 1.073, 1.069, 1.073, 1.071, 1.076)),
    KHBetaRow(0.2, 120.0, (1.064, 1.084, 1.134, 1.065, 1.084, 1.134, 1.066, 1.086, 1.135, 1.072, 1.079, 1.073, 1.080, 1.075, 1.082)),
    KHBetaRow(0.2, 160.0, (1.070, 1.093, 1.146, 1.071, 1.093, 1.146, 1.072, 1.095, 1.148, 1.076, 1.086, 1.077, 1.086, 1.079, 1.089)),
    KHBetaRow(0.2, 200.0, (1.076, 1.102, 1.158, 1.077, 1.103, 1.159, 1.078, 1.104, 1.160, 1.080, 1.092, 1.081, 1.093, 1.083, 1.095)),
    KHBetaRow(0.4, 40.0, (1.072, 1.085, 1.128, 1.074, 1.087, 1.130, 1.099, 1.112, 1.155, 1.096, 1.098, 1.100, 1.102, 1.140, 1.143)),
    KHBetaRow(0.4, 80.0, (1.078, 1.094, 1.140, 1.080, 1.096, 1.143, 1.105, 1.121, 1.168, 1.100, 1.104, 1.104, 1.104, 1.144, 1.149)),
    KHBetaRow(0.4, 120.0, (1.084, 1.103, 1.153, 1.086, 1.106, 1.155, 1.111, 1.131, 1.180, 1.104, 1.111, 1.108, 1.115, 1.148, 1.155)),
    KHBetaRow(0.4, 160.0, (1.090, 1.112, 1.165, 1.092, 1.115, 1.168, 1.117, 1.140, 1.193, 1.108, 1.117, 1.112, 1.121, 1.152, 1.162)),
    KHBetaRow(0.4, 200.0, (1.096, 1.122, 1.178, 1.098, 1.124, 1.180, 1.123, 1.149, 1.205, 1.112, 1.124, 1.116, 1.128, 1.156, 1.168)),
    KHBetaRow(0.6, 40.0, (1.104, 1.117, 1.160, 1.116, 1.129, 1.172, 1.243, 1.256, 1.299, 1.148, 1.150, 1.168, 1.170, 1.376, 1.388)),
    KHBetaRow(0.6, 80.0, (1.110, 1.126, 1.172, 1.122, 1.138, 1.185, 1.249, 1.265, 1.311, 1.152, 1.156, 1.172, 1.177, 1.380, 1.396)),
    KHBetaRow(0.6, 120.0, (1.116, 1.135, 1.185, 1.128, 1.148, 1.197, 1.254, 1.274, 1.324, 1.156, 1.163, 1.176, 1.183, 1.385, 1.404)),
    KHBetaRow(0.6, 160.0, (1.122, 1.144, 1.197, 1.134, 1.157, 1.210, 1.261, 1.283, 1.336, 1.160, 1.169, 1.180, 1.189, 1.390, 1.411)),
    KHBetaRow(0.6, 200.0, (1.128, 1.154, 1.210, 1.140, 1.166, 1.222, 1.267, 1.293, 1.349, 1.164, 1.176, 1.196, 1.196, 1.395, 1.419)),
    KHBetaRow(0.8, 40.0, (1.148, 1.162, 1.205, 1.188, 1.201, 1.244, 1.587, 1.601, 1.644, 1.220, 1.223, 1.284, 1.287, 2.044, 2.057)),
    KHBetaRow(0.8, 80.0, (1.154, 1.171, 1.217, 1.194, 1.210, 1.257, 1.593, 1.610, 1.656, 1.224, 1.229, 1.288, 1.293, 2.049, 2.064)),
    KHBetaRow(0.8, 120.0, (1.160, 1.180, 1.230, 1.199, 1.219, 1.269, 1.599, 1.619, 1.669, 1.228, 1.236, 1.292, 1.299, 2.054, 2.072)),
    KHBetaRow(0.8, 160.0, (1.166, 1.189, 1.242, 1.206, 1.229, 1.281, 1.605, 1.628, 1.681, 1.232, 1.242, 1.296, 1.306, 2.058, 2.080)),
    KHBetaRow(0.8, 200.0, (1.172, 1.198, 1.254, 1.212, 1.238, 1.294, 1.611, 1.637, 1.639, 1.236, 1.248, 1.300, 1.312, 2.063, 2.087)),
    KHBetaRow(1.0, 40.0, (1.206, 1.219, 1.262, 1.302, 1.315, 1.358, 2.278, 2.291, 2.334, 1.314, 1.316, 1.491, 1.504, 3.382, 3.395)),
    KHBetaRow(1.0, 80.0, (1.212, 1.228, 1.275, 1.308, 1.324, 1.371, 2.284, 2.300, 2.347, 1.318, 1.323, 1.469, 1.511, 3.387, 3.402)),
    KHBetaRow(1.0, 120.0, (1.218, 1.238, 1.287, 1.314, 1.334, 1.383, 2.290, 2.310, 2.359, 1.322, 1.329, 1.500, 1.519, 3.391, 3.410)),
    KHBetaRow(1.0, 160.0, (1.224, 1.247, 1.300, 1.320, 1.343, 1.396, 2.296, 2.319, 2.372, 1.326, 1.336, 1.505, 1.526, 3.396, 3.417)),
    KHBetaRow(1.0, 200.0, (1.230, 1.256, 1.312, 1.326, 1.352, 1.408, 2.302, 2.328, 2.384, 1.330, 1.348, 1.510, 1.534, 3.401, 3.425)),
    KHBetaRow(1.2, 40.0, (1.276, 1.290, 1.333, 1.475, 1.489, 1.532, 3.499, 3.512, 3.556, 1.441, 1.454, 1.827, 1.840, 5.748, 5.761)),
    KHBetaRow(1.2, 80.0, (1.282, 1.299, 1.345, 1.481, 1.498, 1.544, 3.505, 3.522, 3.568, 1.446, 1.462, 1.832, 1.847, 5.753, 5.768)),
    KHBetaRow(1.2, 120.0, (1.288, 1.308, 1.358, 1.487, 1.507, 1.557, 3.511, 3.531, 3.578, 1.451, 1.469, 1.836, 1.855, 5.758, 5.776)),
    KHBetaRow(1.2, 160.0, (1.294, 1.317, 1.370, 1.493, 1.516, 1.569, 3.517, 3.540, 3.593, 1.456, 1.477, 1.841, 1.862, 5.762, 5.784)),
    KHBetaRow(1.2, 200.0, (1.300, 1.326, 1.382, 1.500, 1.525, 1.581, 3.523, 3.549, 3.605, 1.460, 1.484, 1.870, 1.870, 5.767, 5.791)),
)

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


#: Canonical support arrangements of table 10-4, in table order.
SUPPORT_ARRANGEMENTS: tuple[str, ...] = ("symmetric", "non_symmetric", "cantilever")


def canonical_support(support: str) -> str:
    """Return the key of :data:`SUPPORT_ARRANGEMENTS` named by *support*.

    The English and Chinese aliases of table 10-4 are accepted.  Raises a
    ``ValidationError`` for any other text.
    """
    key = required_text("support", support).strip().lower().replace("-", "_")
    key = _SUPPORT_ALIASES.get(key, key)
    if key not in SUPPORT_ARRANGEMENTS:
        allowed = ", ".join(SUPPORT_ARRANGEMENTS)
        raise ValidationError(
            "support",
            "unknown_support_arrangement",
            {"value": support, "allowed": allowed},
        )
    return key


def _kh_beta_column_index(hardened: bool, support: str, grade: int) -> int:
    """Return the table-10-4 column index for a surface/support/grade combo."""
    target = (hardened, support, grade)
    for index, column in enumerate(KH_BETA_COLUMNS):
        if column == target:
            return index
    raise ValidationError(
        "precision_grade",
        "unsupported_combination",
        {"hardened": hardened, "support": support, "grade": grade},
    )


def _kh_beta_lookup(
    phi_d: float,
    face_width_mm: float,
    column_index: int,
) -> float:
    """Bilinear interpolation of one table-10-4 column (width then phi_d)."""
    # Reshape the flat 30 blocks into a 6 (phi_d) x 5 (width) grid for column.
    column_values = [row.values[column_index] for row in KH_BETA_TABLE]
    at_phi_node: list[float] = []
    for phi_index in range(len(KH_BETA_PHI_D_NODES)):
        width_values = column_values[
            phi_index * len(KH_BETA_WIDTH_NODES):(phi_index + 1) * len(KH_BETA_WIDTH_NODES)
        ]
        width_points = tuple(zip(KH_BETA_WIDTH_NODES, width_values, strict=True))
        at_phi_node.append(interpolate(face_width_mm, width_points, clamp=True))
    phi_points = tuple(zip(KH_BETA_PHI_D_NODES, at_phi_node, strict=True))
    return interpolate(phi_d, phi_points, clamp=True)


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
    The value is read from the lookup table with bilinear interpolation; the
    textbook provides no empirical formula, so none is used.
    """
    phi_d_value = positive("phi_d", phi_d)
    width = positive("face_width_mm", face_width_mm)
    support_key = canonical_support(support)
    grade = integer("precision_grade", precision_grade, minimum=5, maximum=8)
    column_index = _kh_beta_column_index(bool(hardened), support_key, grade)
    value = _kh_beta_lookup(phi_d_value, width, column_index)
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
        raise ValidationError("clearance_coefficient", "not_negative")
    return (2.0 * addendum + clearance) * module


#: Figure 10-13 / GB/T 3480.1 §7.5: the lowest plotted curve is b/h = 3.
MIN_B_OVER_H_FOR_KF_BETA = 3.0


def bending_tooth_width_distribution_factor(
    kh_beta: float,
    face_width_mm: float,
    tooth_height_mm: float,
) -> float:
    """Return ``KFbeta`` from figure 10-13 (appendix A.5).

    ``KFbeta = KHbeta ** N`` with
    ``N = (b/h)^2 / (1 + b/h + (b/h)^2)``.  Below ``b/h = 3`` the lowest
    plotted curve is used (ratio clamped to 3); as ``b/h -> infinity`` the
    exponent tends to 1 and ``KFbeta -> KHbeta``.

    ``face_width_mm`` must be the smaller of the two face widths (a single
    helix width for double-helical gears); ``tooth_height_mm`` is the full
    tooth height, ``2.25 m`` for a standard full-depth tooth.
    """
    kh_value = finite_number("kh_beta", kh_beta)
    if kh_value < 1.0:
        raise ValidationError("kh_beta", "kh_beta_too_small")
    width = positive("face_width_mm", face_width_mm)
    height = positive("tooth_height_mm", tooth_height_mm)
    ratio = max(width / height, MIN_B_OVER_H_FOR_KF_BETA)
    exponent = ratio * ratio / (1.0 + ratio + ratio * ratio)
    return kh_value**exponent


# ---------------------------------------------------------------------------
# Material fatigue limits and life factors
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LifeCurveAnchors:
    """Three-segment log-log life curve: (N0, Kmax), (NC, 1), (1e10, 0.85)."""

    n0: float
    k_max: float
    n_c: float
    k_1e10: float = 0.85


#: Source: figures 10-18/10-19 and appendix A.6.  ``lower`` is the hatched
#: region's lower envelope, ``upper`` is 1.0, ``mid`` is their geometric mean.
BENDING_LIFE_CURVES: dict[str, LifeCurveAnchors] = {
    "1": LifeCurveAnchors(1.0e3, 2.5, 3.0e6),
    "2": LifeCurveAnchors(1.0e4, 2.5, 3.0e6),
    "3": LifeCurveAnchors(1.0e3, 1.6, 3.0e6),
    "4": LifeCurveAnchors(1.0e3, 1.1, 3.0e6),
}
CONTACT_LIFE_CURVES: dict[str, LifeCurveAnchors] = {
    "1": LifeCurveAnchors(6.0e5, 1.6, 1.6e8),
    "2": LifeCurveAnchors(1.0e5, 1.6, 5.0e7),
    "3": LifeCurveAnchors(1.0e5, 1.3, 2.0e6),
    "4": LifeCurveAnchors(1.0e5, 1.1, 2.0e6),
}
MAX_LIFE_CYCLES = 1.0e10
VALID_LIFE_MODES = ("lower", "mid", "upper")


def life_factor(
    cycles: float,
    anchors: LifeCurveAnchors,
    *,
    mode: str = "lower",
) -> float:
    """Return ``KN`` on a figure-10-18/10-19 three-segment curve (appendix A.6)."""
    count = positive("cycles", cycles)
    if mode not in VALID_LIFE_MODES:
        raise ValidationError("mode", "expected_one_of", {"allowed": ", ".join(VALID_LIFE_MODES)})
    if count <= anchors.n0:
        return anchors.k_max
    if count <= anchors.n_c:
        exponent = log(anchors.n_c / count) / log(anchors.n_c / anchors.n0)
        return anchors.k_max**exponent

    effective = min(count, MAX_LIFE_CYCLES)
    exponent = log(effective / anchors.n_c) / log(MAX_LIFE_CYCLES / anchors.n_c)
    lower = anchors.k_1e10**exponent
    if mode == "lower":
        return lower
    if mode == "upper":
        return 1.0
    return (lower * 1.0) ** 0.5


@dataclass(frozen=True, slots=True)
class FatigueLimitLine:
    """One quality line ``sigma = slope * hardness + intercept`` from figs 10-20/21."""

    slope: float
    intercept: float
    cap: float | None = None

    def value(self, hardness: float) -> float:
        """Return the limit in MPa at ``hardness`` (cap applied when present)."""
        result = self.slope * hardness + self.intercept
        return min(result, self.cap) if self.cap is not None else result


@dataclass(frozen=True, slots=True)
class FatigueLimitMaterial:
    """All quality lines and life curves for one material category."""

    unit: str
    hardness_min: float
    hardness_max: float
    bending: dict[str, FatigueLimitLine]
    contact: dict[str, FatigueLimitLine]
    bending_curve: str
    contact_curve: str


def _line(pair: tuple[float, float], cap: float | None = None) -> FatigueLimitLine:
    return FatigueLimitLine(pair[0], pair[1], cap)


#: Source: figures 10-20/10-21 and appendix A.7; sigma_Flim includes Y_ST = 2.
FATIGUE_LIMIT_DATABASE: dict[str, FatigueLimitMaterial] = {
    "GGG_nodular_iron": FatigueLimitMaterial("HBW", 175, 300,
        {"ML": _line((0.700, 238)), "MQ": _line((0.700, 238)), "ME": _line((0.760, 268))},
        {"ML": _line((1.434, 211)), "MQ": _line((1.434, 211)), "ME": _line((1.500, 250))},
        "1", "1"),
    "GTS_malleable_iron": FatigueLimitMaterial("HBW", 135, 250,
        {"ML": _line((0.690, 154)), "MQ": _line((0.690, 154)), "ME": _line((0.806, 256))},
        {"ML": _line((1.371, 143)), "MQ": _line((1.371, 143)), "ME": _line((1.333, 267))},
        "1", "2"),
    "GG_grey_iron": FatigueLimitMaterial("HBW", 150, 240,
        {"ML": _line((0.512, 16)), "MQ": _line((0.512, 16)), "ME": _line((0.400, 106))},
        {"ML": _line((1.033, 132)), "MQ": _line((1.033, 132)), "ME": _line((1.465, 122))},
        "3", "3"),
    "St_normalized_wrought": FatigueLimitMaterial("HBW", 110, 210,
        {"ML": _line((0.910, 138)), "MQ": _line((0.910, 138)), "ME": _line((0.772, 294))},
        {"ML": _line((1.000, 190)), "MQ": _line((1.000, 190)), "ME": _line((1.520, 250))},
        "3", "2"),
    "St_normalized_cast": FatigueLimitMaterial("HBW", 140, 210,
        {"ML": _line((0.626, 124)), "MQ": _line((0.626, 124)), "ME": _line((0.508, 274))},
        {"ML": _line((0.986, 131)), "MQ": _line((0.986, 131)), "ME": _line((1.143, 237))},
        "3", "2"),
    "V_alloy_steel": FatigueLimitMaterial("HBW", 200, 360,
        {"ML": _line((0.846, 208)), "MQ": _line((0.850, 374)), "ME": _line((0.716, 462)), "MX": _line((0.716, 462))},
        {"ML": _line((1.313, 188)), "MQ": _line((1.313, 373)), "ME": _line((1.313, 440)), "MX": _line((2.213, 260))},
        "1", "2"),
    "V_carbon_steel": FatigueLimitMaterial("HBW", 115, 250,
        {"ML": _line((0.500, 216)), "MQ": _line((0.480, 326)), "ME": _line((0.566, 404))},
        {"ML": _line((0.963, 283)), "MQ": _line((0.925, 360)), "ME": _line((0.838, 432))},
        "1", "2"),
    "V_alloy_cast": FatigueLimitMaterial("HBW", 200, 360,
        {"ML": _line((0.728, 322)), "MQ": _line((0.728, 322)), "ME": _line((0.712, 372))},
        {"ML": _line((1.276, 298)), "MQ": _line((1.276, 298)), "ME": _line((1.350, 356))},
        "1", "2"),
    "V_carbon_cast": FatigueLimitMaterial("HBW", 130, 215,
        {"ML": _line((0.448, 234)), "MQ": _line((0.448, 234)), "ME": _line((0.572, 334))},
        {"ML": _line((0.831, 300)), "MQ": _line((0.831, 300)), "ME": _line((0.951, 345))},
        "1", "2"),
    "Eh_case_hardened_core25_Jlow": FatigueLimitMaterial("HV1", 600, 800,
        {"ML": _line((0.0, 624)), "MQ": _line((0.0, 850)), "ME": _line((0.0, 1050))},
        {"ML": _line((0.0, 1300)), "MQ": _line((0.0, 1500)), "ME": _line((0.0, 1650))},
        "2", "2"),
    "Eh_case_hardened_core25_Jhigh": FatigueLimitMaterial("HV1", 600, 800,
        {"ML": _line((0.0, 624)), "MQ": _line((0.0, 922)), "ME": _line((0.0, 1050))},
        {"ML": _line((0.0, 1300)), "MQ": _line((0.0, 1500)), "ME": _line((0.0, 1650))},
        "2", "2"),
    "Eh_case_hardened_core30": FatigueLimitMaterial("HV1", 600, 800,
        {"ML": _line((0.0, 624)), "MQ": _line((0.0, 1000)), "ME": _line((0.0, 1050))},
        {"ML": _line((0.0, 1300)), "MQ": _line((0.0, 1500)), "ME": _line((0.0, 1650))},
        "2", "2"),
    "IF_induction_flame": FatigueLimitMaterial("HV1", 485, 660,
        {"ML": _line((0.610, 152)), "MQ": _line((0.276, 580), 738.0), "ME": _line((0.542, 474))},
        {"ML": _line((0.652, 609), 1000.0), "MQ": _line((0.739, 742), 1185.0), "ME": _line((0.696, 923), 1340.0)},
        "2", "2"),
    "NT_nitriding_steel": FatigueLimitMaterial("HV1", 650, 900,
        {"ML": _line((0.0, 540)), "MQ": _line((0.0, 840)), "ME": _line((0.0, 936))},
        {"ML": _line((0.0, 1125)), "MQ": _line((0.0, 1250)), "ME": _line((0.0, 1450))},
        "3", "3"),
    "NV_nitrided_quenched": FatigueLimitMaterial("HV1", 450, 650,
        {"ML": _line((0.0, 516)), "MQ": _line((0.0, 726)), "ME": _line((0.0, 864))},
        {"ML": _line((0.0, 788)), "MQ": _line((0.0, 998)), "ME": _line((0.0, 1217))},
        "3", "3"),
    "NV_nitrocarburized": FatigueLimitMaterial("HV1", 300, 650,
        {"ML": _line((0.0, 450)), "MQ": _line((1.067, 240), 720.0), "ME": _line((1.067, 240), 720.0)},
        {"ML": _line((0.0, 650)), "MQ": _line((1.167, 425), 955.0), "ME": _line((1.167, 425), 955.0)},
        "4", "4"),
}
MATERIAL_KEY_ALIASES: dict[str, str] = {
    "40CR": "V_alloy_steel",
    "45": "V_carbon_steel",
}
VALID_QUALITY_GRADES = ("ML", "MQ", "ME", "MX", "MQ_ML_MID")


@dataclass(frozen=True, slots=True)
class MaterialStrengthData:
    """A material row with its hardness and life-curve assignments."""

    name: str
    heat_treatment: str
    hardness_hbs: float
    material_key: str
    bending_curve: str
    contact_curve: str

    def contact_life_factor(self, cycles: float, *, mode: str = "lower") -> float:
        """``KHN`` at ``cycles`` stress cycles."""
        return life_factor(cycles, CONTACT_LIFE_CURVES[self.contact_curve], mode=mode)

    def bending_life_factor(self, cycles: float, *, mode: str = "lower") -> float:
        """``KFN`` at ``cycles`` stress cycles."""
        return life_factor(cycles, BENDING_LIFE_CURVES[self.bending_curve], mode=mode)


#: Assignment materials; fatigue limits are computed from FATIGUE_LIMIT_DATABASE.
MATERIAL_STRENGTH_TABLE: tuple[MaterialStrengthData, ...] = (
    MaterialStrengthData("40Cr", "调质", 280.0, "V_alloy_steel", "1", "2"),
    MaterialStrengthData("45", "调质", 240.0, "V_carbon_steel", "1", "2"),
)

_HARDNESS_TOLERANCE_HBS = 1.0


def _normalized_material_name(name: str) -> str:
    return required_text("name", name).strip().replace(" ", "").upper()


def material_strength_data(
    material: GearMaterial | str,
    hardness_hbs: float | None = None,
) -> MaterialStrengthData:
    """Return the fatigue-data row for a named material or database key.

    A named row (table 10-1) is returned when the hardness matches it.  At any
    other hardness the named material falls back to the lines of its database
    category, exactly as a category key such as ``"V_alloy_steel"`` does.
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
    if candidates:
        if target_hardness is None:
            if len(candidates) == 1:
                return candidates[0]
            raise ValidationError("hardness_hbs", "missing_hardness")
        hardness_value = positive("hardness_hbs", target_hardness)
        for row in candidates:
            if abs(row.hardness_hbs - hardness_value) <= _HARDNESS_TOLERANCE_HBS:
                return row
        # The named rows are assignments of a database category (40Cr is an
        # alloy steel): another hardness uses the lines of that category.
        category_keys = {row.material_key for row in candidates}
        if len(category_keys) == 1:
            key = category_keys.pop()
            if key in FATIGUE_LIMIT_DATABASE:
                return _category_row(key, hardness_value)
        expected = ", ".join(f"{row.hardness_hbs:g} HBS" for row in candidates)
        raise ValidationError(
            "hardness_hbs",
            "no_fatigue_data_at_hardness",
            {"name": name, "hardness": hardness_value, "expected": expected},
        )

    key = _database_key(normalized)
    if key is None:
        raise ValidationError(
            "material",
            "no_fatigue_data",
            {
                "name": name,
                "known": (
                    ", ".join(sorted(MATERIAL_KEY_ALIASES))
                    + ", "
                    + ", ".join(FATIGUE_LIMIT_DATABASE)
                ),
            },
        )
    if target_hardness is None:
        raise ValidationError("hardness_hbs", "hardness_required")
    hardness_value = positive("hardness_hbs", target_hardness)
    return _category_row(key, hardness_value)


def _database_key(normalized: str) -> str | None:
    """Return the database key a normalized *name* stands for, if any."""
    key = MATERIAL_KEY_ALIASES.get(normalized, normalized)
    # The keys are mixed case (``V_alloy_steel``); accept any spelling.
    matches = [candidate for candidate in FATIGUE_LIMIT_DATABASE if candidate.upper() == key]
    return matches[0] if matches else None


def _category_row(key: str, hardness: float) -> MaterialStrengthData:
    """Return the fatigue-data row of database category *key* at *hardness*."""
    category = FATIGUE_LIMIT_DATABASE[key]
    return MaterialStrengthData(
        name=key,
        heat_treatment="见 FATIGUE_LIMIT_DATABASE",
        hardness_hbs=hardness,
        material_key=key,
        bending_curve=category.bending_curve,
        contact_curve=category.contact_curve,
    )


def _resolved_limit(
    material: GearMaterial | str,
    hardness_hbs: float | None,
    quality: str,
    *,
    contact: bool,
) -> float:
    if quality not in VALID_QUALITY_GRADES:
        raise ValidationError(
            "quality", "expected_one_of", {"allowed": ", ".join(VALID_QUALITY_GRADES)}
        )
    row = material_strength_data(material, hardness_hbs)
    category = FATIGUE_LIMIT_DATABASE[row.material_key]
    lines = category.contact if contact else category.bending
    if quality == "MQ_ML_MID":
        return (lines["ML"].value(row.hardness_hbs) + lines["MQ"].value(row.hardness_hbs)) / 2.0
    if quality not in lines:
        raise ValidationError(
            "quality", "no_quality_line", {"material_key": row.material_key, "quality": quality}
        )
    return lines[quality].value(row.hardness_hbs)


def fatigue_limits(
    material: GearMaterial | str,
    hardness_hbs: float | None = None,
    *,
    quality: str = "MQ_ML_MID",
    reversed_bending: bool = False,
) -> tuple[float, float]:
    """Return ``(sigma_Hlim, sigma_Flim)`` in MPa (appendix A.7).

    Defaults follow the textbook: read halfway between MQ and ML.  Hardness
    outside the recommended range is extrapolated linearly (appendix A.7).
    For reversed bending, ``sigma_Flim`` is reduced to 70% of the pulsating
    value.
    """
    contact_limit = _resolved_limit(material, hardness_hbs, quality, contact=True)
    bending_limit = _resolved_limit(material, hardness_hbs, quality, contact=False)
    if reversed_bending:
        bending_limit *= 0.70
    return contact_limit, bending_limit


def contact_life_factor(
    material: GearMaterial | str,
    cycles: float,
    hardness_hbs: float | None = None,
    *,
    mode: str = "lower",
) -> float:
    """Return ``KHN`` for ``material`` at ``cycles`` (appendix A.6)."""
    return material_strength_data(material, hardness_hbs).contact_life_factor(cycles, mode=mode)


def bending_life_factor(
    material: GearMaterial | str,
    cycles: float,
    hardness_hbs: float | None = None,
    *,
    mode: str = "lower",
) -> float:
    """Return ``KFN`` for ``material`` at ``cycles`` (appendix A.6)."""
    return material_strength_data(material, hardness_hbs).bending_life_factor(cycles, mode=mode)


def allowable_contact_stress(
    material: GearMaterial | str,
    cycles: float,
    *,
    safety_factor: float = 1.0,
    hardness_hbs: float | None = None,
    quality: str = "MQ_ML_MID",
    mode: str = "lower",
) -> float:
    """Return ``[sigma_H] = KHN * sigma_Hlim / SH`` in MPa."""
    safety = positive("safety_factor", safety_factor)
    limit = fatigue_limits(material, hardness_hbs, quality=quality)[0]
    return contact_life_factor(material, cycles, hardness_hbs, mode=mode) * limit / safety


def allowable_bending_stress(
    material: GearMaterial | str,
    cycles: float,
    *,
    safety_factor: float = 1.4,
    hardness_hbs: float | None = None,
    quality: str = "MQ_ML_MID",
    mode: str = "lower",
    reversed_bending: bool = False,
) -> float:
    """Return ``[sigma_F] = KFN * sigma_Flim / SF`` in MPa."""
    safety = positive("safety_factor", safety_factor)
    limit = fatigue_limits(
        material, hardness_hbs, quality=quality, reversed_bending=reversed_bending
    )[1]
    return bending_life_factor(material, cycles, hardness_hbs, mode=mode) * limit / safety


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
