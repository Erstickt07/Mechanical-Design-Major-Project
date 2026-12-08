"""Unit tests for the built-in strength lookup tables."""

from __future__ import annotations

import pytest

from src.data import (
    APPLICATION_FACTORS,
    ValidationError,
    allowable_bending_stress,
    allowable_contact_stress,
    analytic_tip_form_factors,
    application_factor,
    bending_life_factor,
    bending_tooth_width_distribution_factor,
    contact_life_factor,
    default_design_input,
    dynamic_factor,
    dynamic_factor_constants,
    fatigue_limits,
    interpolate,
    log_interpolate,
    material_strength_data,
    tooth_form_factors,
    tooth_height_mm,
    tooth_load_distribution_factor,
    tooth_width_distribution_factor,
    transmission_accuracy_coefficient,
)

# ---------------------------------------------------------------------------
# Interpolation helpers
# ---------------------------------------------------------------------------


def test_linear_interpolation_midpoint_and_endpoints() -> None:
    points = ((0.0, 0.0), (10.0, 20.0))

    assert interpolate(0.0, points) == pytest.approx(0.0)
    assert interpolate(10.0, points) == pytest.approx(20.0)
    assert interpolate(2.5, points) == pytest.approx(5.0)
    assert interpolate(7.5, points) == pytest.approx(15.0)


def test_interpolation_clamps_outside_range() -> None:
    points = ((10.0, 1.0), (20.0, 2.0))

    assert interpolate(5.0, points) == pytest.approx(1.0)
    assert interpolate(25.0, points) == pytest.approx(2.0)
    with pytest.raises(ValueError):
        interpolate(5.0, points, clamp=False)
    with pytest.raises(ValueError):
        interpolate(25.0, points, clamp=False)


def test_interpolation_rejects_bad_tables_and_values() -> None:
    with pytest.raises(ValueError):
        interpolate(1.0, ((0.0, 0.0),))
    with pytest.raises(ValueError):
        interpolate(1.0, ((1.0, 0.0), (1.0, 1.0)))
    with pytest.raises(ValueError):
        interpolate(float("nan"), ((0.0, 0.0), (1.0, 1.0)))
    with pytest.raises(ValueError):
        interpolate(1.0, ((0.0, 0.0), (1.0, float("inf"))))


def test_log_interpolation_is_linear_in_log_cycles() -> None:
    points = ((1.0e6, 1.0), (1.0e8, 0.5))

    # 10**7 is halfway between 10**6 and 10**8.
    assert log_interpolate(1.0e7, points) == pytest.approx(0.75)
    assert log_interpolate(1.0e6, points) == pytest.approx(1.0)
    assert log_interpolate(1.0e8, points) == pytest.approx(0.5)


def test_log_interpolation_rejects_non_positive_cycles() -> None:
    with pytest.raises(ValueError):
        log_interpolate(0.0, ((1.0, 1.0), (10.0, 0.5)))
    with pytest.raises(ValueError):
        log_interpolate(-5.0, ((1.0, 1.0), (10.0, 0.5)))


# ---------------------------------------------------------------------------
# Tooth form factors (table 10-5)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("teeth", "expected_yfa", "expected_ysa"),
    [
        (17, 2.97, 1.52),
        (18, 2.91, 1.53),
        (23, 2.69, 1.575),
        (24, 2.65, 1.58),
        (25, 2.62, 1.59),
        (30, 2.52, 1.625),
        (45, 2.35, 1.68),
        (100, 2.18, 1.79),
        (150, 2.14, 1.83),
        (200, 2.12, 1.865),
        (1000, 2.06, 1.97),
    ],
)
def test_tooth_form_table_points_are_returned_exactly(
    teeth: int, expected_yfa: float, expected_ysa: float
) -> None:
    yfa, ysa = tooth_form_factors(teeth)

    assert yfa == pytest.approx(expected_yfa)
    assert ysa == pytest.approx(expected_ysa)


def test_tooth_form_interpolates_between_table_points() -> None:
    # z=34 lies between 30 and 35.
    yfa, ysa = tooth_form_factors(34)

    assert yfa == pytest.approx(2.52 + 0.8 * (2.45 - 2.52))
    assert ysa == pytest.approx(1.625 + 0.8 * (1.65 - 1.625))


def test_tooth_form_clamps_outside_table_range() -> None:
    assert tooth_form_factors(8) == pytest.approx((2.97, 1.52))
    assert tooth_form_factors(5000) == pytest.approx((2.06, 1.97))


def test_analytic_branch_a_matches_table_at_z20() -> None:
    # Regression from appendix A.3: z=20, x=0 on the tip-loading branch.
    yfa, ysa = analytic_tip_form_factors(20, 0.0)

    assert yfa == pytest.approx(2.80, abs=0.01)
    assert ysa == pytest.approx(1.55, abs=0.01)


def test_positive_profile_shift_lowers_yfa_and_raises_ysa() -> None:
    base_yfa, base_ysa = tooth_form_factors(34)
    shifted_yfa, shifted_ysa = tooth_form_factors(34, profile_shift=0.5)
    negative_yfa, negative_ysa = tooth_form_factors(34, profile_shift=-0.5)

    assert shifted_yfa < base_yfa < negative_yfa
    assert shifted_ysa > base_ysa > negative_ysa


def test_assignment_profile_shift_uses_analytic_correction() -> None:
    # Assignment pinion: z=34, x1=0.502 (docs/题目要求.md).
    base_yfa, base_ysa = tooth_form_factors(34)
    shifted_yfa, shifted_ysa = tooth_form_factors(34, profile_shift=0.502)

    assert shifted_yfa < base_yfa
    assert shifted_ysa > base_ysa


def test_tip_diameter_override_affects_tip_loaded_factors() -> None:
    nominal = tooth_form_factors(34, profile_shift=0.502)
    shortened = tooth_form_factors(
        34,
        profile_shift=0.502,
        tip_diameter_over_module=34.0 + 2.0 * (1.0 + 0.502) - 0.4,
    )

    assert shortened != nominal
    with pytest.raises(ValidationError):
        tooth_form_factors(20, 0.0, tip_diameter_over_module=10.0)


def test_tooth_form_rejects_invalid_inputs() -> None:
    with pytest.raises(ValidationError):
        tooth_form_factors(0)
    with pytest.raises(ValidationError):
        tooth_form_factors(34, profile_shift=1.5)


# ---------------------------------------------------------------------------
# Application factor KA
# ---------------------------------------------------------------------------


def test_application_factor_electric_motor_values() -> None:
    assert application_factor("uniform") == pytest.approx(1.00)
    assert application_factor("light_impact") == pytest.approx(1.25)
    assert application_factor("moderate_impact") == pytest.approx(1.50)
    assert application_factor("heavy_impact") == pytest.approx(1.75)
    assert APPLICATION_FACTORS["uniform"] == pytest.approx(1.0)


def test_application_factor_accepts_chinese_labels() -> None:
    assert application_factor("均匀平稳") == pytest.approx(1.00)
    assert application_factor("轻微冲击") == pytest.approx(1.25)
    assert application_factor("中等冲击") == pytest.approx(1.50)
    assert application_factor("严重冲击") == pytest.approx(1.75)


def test_application_factor_speed_increasing_multiplier() -> None:
    assert application_factor("uniform", speed_increasing=True) == pytest.approx(1.10)


def test_application_factor_rejects_unknown_condition() -> None:
    with pytest.raises(ValidationError):
        application_factor("unknown")


# ---------------------------------------------------------------------------
# Dynamic factor KV
# ---------------------------------------------------------------------------


def test_dynamic_factor_analytic_constants_match_figure_10_8() -> None:
    b6, a6, v_max6 = dynamic_factor_constants(6)
    assert (b6, a6, v_max6) == pytest.approx((0.25, 92.0, 50.0))

    b12, a12, v_max12 = dynamic_factor_constants(12)
    assert b12 == pytest.approx(0.9148, abs=1e-4)
    assert a12 == pytest.approx(54.77, abs=1e-2)
    assert v_max12 == pytest.approx(16.11, abs=1e-2)


def test_dynamic_factor_follows_analytic_curve_nodes() -> None:
    assert dynamic_factor(0.0, 7) == pytest.approx(1.0)
    assert dynamic_factor(10.0, 6) == pytest.approx(1.104, abs=1e-3)
    assert dynamic_factor(20.0, 8) == pytest.approx(1.366, abs=1e-3)
    assert dynamic_factor(10.0, 11) == pytest.approx(1.586, abs=1e-3)
    assert dynamic_factor(11.0, 12) == pytest.approx(1.761, abs=1e-3)


def test_dynamic_factor_example_readoffs_are_near_curve_seven() -> None:
    # Example 10-1 read 1.08/1.12; with the conservative C=grade mapping the
    # analytic curve gives 1.094/1.111.  Read-offs are not the formula source.
    assert dynamic_factor(2.282, 7) == pytest.approx(1.094, abs=1e-3)
    assert dynamic_factor(3.209, 7) == pytest.approx(1.111, abs=1e-3)


def test_dynamic_factor_is_monotonic_and_clamps_at_curve_limit() -> None:
    velocities = [0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 20.0]
    grade_seven = [dynamic_factor(velocity, 7) for velocity in velocities]

    assert grade_seven == sorted(grade_seven)
    assert dynamic_factor(3.0, 6) < dynamic_factor(3.0, 7) < dynamic_factor(3.0, 8)

    _, _, v_max9 = dynamic_factor_constants(9)
    assert dynamic_factor(100.0, 9) == pytest.approx(dynamic_factor(v_max9, 9))


def test_transmission_accuracy_coefficient_and_explicit_override() -> None:
    coefficient = transmission_accuracy_coefficient(34, 2.0, 20.0)

    assert isinstance(coefficient, int)
    assert 5 <= coefficient <= 12
    assert dynamic_factor(
        10.0, 7, transmission_accuracy_coefficient=6
    ) == pytest.approx(dynamic_factor(10.0, 6))


def test_dynamic_factor_rejects_invalid_inputs() -> None:
    with pytest.raises(ValidationError):
        dynamic_factor(-1.0, 7)
    with pytest.raises(ValidationError):
        dynamic_factor(1.0, 4)
    with pytest.raises(ValidationError):
        dynamic_factor(1.0, 13)
    with pytest.raises(ValidationError):
        dynamic_factor(1.0, 7, transmission_accuracy_coefficient=13)


# ---------------------------------------------------------------------------
# Transverse factor Kalpha
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("hardened", "helical", "expected"),
    [
        (False, False, 1.2),
        (True, False, 1.2),
        (False, True, 1.4),
        (True, True, 1.4),
    ],
)
def test_kalpha_below_100_uses_upper_bound_column(
    hardened: bool, helical: bool, expected: float
) -> None:
    # The "< 100 N/mm" column gives only lower bounds; code uses that bound.
    assert tooth_load_distribution_factor(
        99.9, hardened=hardened, helical=helical, precision_grade=5
    ) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("hardened", "helical", "expected_by_grade"),
    [
        (False, False, {5: 1.0, 6: 1.0, 7: 1.0, 8: 1.1}),
        (True, False, {5: 1.0, 6: 1.0, 7: 1.1, 8: 1.2}),
        (False, True, {5: 1.0, 6: 1.1, 7: 1.2, 8: 1.4}),
        (True, True, {5: 1.0, 6: 1.1, 7: 1.2, 8: 1.4}),
    ],
)
def test_kalpha_table_10_3_full_grid(
    hardened: bool, helical: bool, expected_by_grade: dict[int, float]
) -> None:
    # Expanded merged cells: hard spur grades 5-6, soft spur grades 5-7.
    for grade, expected in expected_by_grade.items():
        value = tooth_load_distribution_factor(
            100.0, hardened=hardened, helical=helical, precision_grade=grade
        )
        assert value == pytest.approx(expected)
        assert tooth_load_distribution_factor(
            150.0, hardened=hardened, helical=helical, precision_grade=grade
        ) == pytest.approx(expected)


def test_kalpha_table_10_3_applies_to_cast_iron_per_footnote() -> None:
    # Footnote ③ of table 10-3: grey and nodular cast iron use the same table;
    # there is no separate override returning 1.0.
    assert tooth_load_distribution_factor(50.0, hardened=False) == pytest.approx(1.2)
    assert tooth_load_distribution_factor(
        500.0, hardened=False, precision_grade=7
    ) == pytest.approx(1.0)


def test_kalpha_rejects_grade_outside_table() -> None:
    with pytest.raises(ValidationError):
        tooth_load_distribution_factor(150.0, hardened=False, precision_grade=9)
    with pytest.raises(ValidationError):
        tooth_load_distribution_factor(50.0, hardened=False, precision_grade=9)


# ---------------------------------------------------------------------------
# Face factor Kbeta
# ---------------------------------------------------------------------------


def test_kh_beta_non_symmetric_grade_seven_matches_example() -> None:
    # Regression: table 10-4 non-symmetric column, phi_d=1, b=63.177,
    # grade 7, soft gear; width interpolation gives the textbook 1.320.
    value = tooth_width_distribution_factor(
        1.0,
        63.177,
        precision_grade=7,
        hardened=False,
        support="non_symmetric",
    )

    assert value == pytest.approx(1.320, abs=1e-3)


def test_kh_beta_follows_table_10_4_lookup_independent_of_example() -> None:
    symmetric = tooth_width_distribution_factor(1.2, 80.0, 7, support="symmetric")
    non_symmetric = tooth_width_distribution_factor(0.8, 60.0, 7, support="non_symmetric")

    # Exact node read from table 10-4 symmetric grade 7.
    assert symmetric == pytest.approx(1.299)
    # Width interpolation (b=60 between 40 and 80) in the non-symmetric column.
    assert non_symmetric == pytest.approx(1.2055)


def test_kh_beta_support_arrangement_increases_load_concentration() -> None:
    symmetric = tooth_width_distribution_factor(1.0, 63.177, 7, support="symmetric")
    non_symmetric = tooth_width_distribution_factor(1.0, 63.177, 7, support="non_symmetric")
    cantilever = tooth_width_distribution_factor(1.0, 63.177, 7, support="cantilever")

    assert symmetric < non_symmetric < cantilever


def test_kh_beta_accepts_chinese_support_names_and_width_effect() -> None:
    narrow = tooth_width_distribution_factor(1.0, 40.0, 7, support="非对称布置")
    wide = tooth_width_distribution_factor(1.0, 90.0, 7, support="非对称布置")

    assert narrow == pytest.approx(1.315)
    assert wide == pytest.approx(1.3265)
    assert wide > narrow


def test_kh_beta_hardened_lookup_with_clamping() -> None:
    low = tooth_width_distribution_factor(0.5, 30.0, 5, hardened=True, support="symmetric")
    high = tooth_width_distribution_factor(1.4, 150.0, 5, hardened=True, support="cantilever")

    assert low == pytest.approx(1.122)
    assert high == pytest.approx(5.761)
    assert low >= 1.0
    assert high > low


def test_kh_beta_rejects_unsupported_grade_combinations() -> None:
    with pytest.raises(ValidationError):
        tooth_width_distribution_factor(1.0, 60.0, 5, hardened=False)
    with pytest.raises(ValidationError):
        tooth_width_distribution_factor(1.0, 60.0, 7, hardened=True)


def test_tooth_height_and_kf_beta_example() -> None:
    height = tooth_height_mm(2.0)
    assert height == pytest.approx(4.5)

    kf_beta = bending_tooth_width_distribution_factor(1.320, 44.928, 44.928 / 10.667)
    assert kf_beta == pytest.approx(1.286, abs=0.012)
    assert kf_beta < 1.320


def test_kf_beta_limits() -> None:
    assert bending_tooth_width_distribution_factor(1.3, 1.0, 100.0) == pytest.approx(1.0, abs=0.01)
    assert bending_tooth_width_distribution_factor(1.3, 1.0e6, 1.0) == pytest.approx(1.3, rel=1e-3)


# ---------------------------------------------------------------------------
# Material fatigue data
# ---------------------------------------------------------------------------


def test_material_fatigue_limits_match_example() -> None:
    assert fatigue_limits("40Cr", 280.0) == pytest.approx((600.0, 500.0))
    assert fatigue_limits("45", 240.0) == pytest.approx((550.0, 320.0))


def test_material_lookup_accepts_gear_material_object() -> None:
    design = default_design_input()
    pinion = material_strength_data(design.pinion_material)
    wheel = material_strength_data(design.wheel_material)

    assert pinion.hardness_hbs == pytest.approx(280.0)
    assert wheel.hardness_hbs == pytest.approx(240.0)


def test_material_lookup_rejects_unknown_material_or_hardness() -> None:
    with pytest.raises(ValidationError):
        material_strength_data("20CrMnTi", 300.0)
    with pytest.raises(ValidationError):
        material_strength_data("40Cr", 300.0)


def test_material_lookup_by_name_uses_the_single_row() -> None:
    row = material_strength_data("40Cr")
    assert row.hardness_hbs == pytest.approx(280.0)


def test_life_factors_reproduce_example_10_1() -> None:
    assert contact_life_factor("40Cr", 3.492e9, 280.0) == pytest.approx(0.88)
    assert bending_life_factor("40Cr", 3.492e9, 280.0) == pytest.approx(0.85)
    assert contact_life_factor("45", 1.088e9, 240.0) == pytest.approx(0.91)
    assert bending_life_factor("45", 1.088e9, 240.0) == pytest.approx(0.88)


def test_life_factors_are_between_anchor_points() -> None:
    low = contact_life_factor("40Cr", 1.0e6, 280.0)
    middle = contact_life_factor("40Cr", 1.0e9, 280.0)
    high = contact_life_factor("40Cr", 1.0e10, 280.0)

    assert high < middle < low
    assert low == pytest.approx(1.0)


def test_allowable_stresses_match_example_10_1() -> None:
    assert allowable_contact_stress("40Cr", 3.492e9, hardness_hbs=280.0) == pytest.approx(528.0)
    assert allowable_contact_stress("45", 1.088e9, hardness_hbs=240.0) == pytest.approx(500.5)
    assert allowable_bending_stress(
        "40Cr", 3.492e9, safety_factor=1.4, hardness_hbs=280.0
    ) == pytest.approx(303.57, abs=0.01)
    assert allowable_bending_stress(
        "45", 1.088e9, safety_factor=1.4, hardness_hbs=240.0
    ) == pytest.approx(201.14, abs=0.01)


def test_allowable_stress_rejects_zero_safety_factor() -> None:
    with pytest.raises(ValidationError):
        allowable_contact_stress("45", 1.0e8, safety_factor=0.0)
