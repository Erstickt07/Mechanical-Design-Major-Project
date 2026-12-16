"""Unit tests for the bending and contact fatigue checks."""

from __future__ import annotations

import math
from dataclasses import FrozenInstanceError, replace

import pytest

from src.core import gear_pair_geometry, strength_check
from src.core.strength import (
    ELASTIC_COEFFICIENTS,
    StrengthOptions,
    bending_stress,
    contact_ratio_factors,
    contact_stress,
    stress_cycles,
    validate_strength_options,
    zone_factor,
)
from src.data import (
    PINION_MATERIAL_40CR,
    WHEEL_MATERIAL_45,
    GearDesignInput,
    GearMaterial,
    GearPairParameters,
    OperatingConditions,
    ValidationError,
    default_design_input,
)

# ---------------------------------------------------------------------------
# Reference values: textbook example 10-1
# ---------------------------------------------------------------------------

#: Read-off values of the example (limits from figures 10-20/10-21).
PINION_40CR = GearMaterial("40Cr", "调质", 280.0, 600.0, 500.0, 700.0, 500.0)
WHEEL_45 = GearMaterial("45", "调质", 240.0, 550.0, 320.0, 650.0, 360.0)

#: Trial design state of the contact check: ``d1t = 63.177 mm``, ``b = 63.177 mm``.
EXAMPLE_TRIAL = GearPairParameters(63.177 / 24, 24, 77, 20.0, 0.0, 0.0, 63.177, 63.177)
#: Trial design state of the bending check: ``m1 = 1.872 mm``, ``d1 = 44.928 mm``.
EXAMPLE_BENDING_TRIAL = GearPairParameters(1.872, 24, 77, 20.0, 0.0, 0.0, 44.928, 44.928)
#: Final design: ``z = 35/112``, ``m = 2 mm``, ``b = 75/70 mm``.
EXAMPLE_FINAL = GearPairParameters(2.0, 35, 112, 20.0, 0.0, 0.0, 75.0, 70.0)
EXAMPLE_OPTIONS = StrengthOptions(
    contact_fatigue_limits_mpa=(600.0, 550.0),
    bending_fatigue_limits_mpa=(500.0, 320.0),
)
#: ``2 x 8 h x 250 days x 15 years``: ``L_h = 60000 h``, ``N1 = 3.492e9``.
EXAMPLE_OPERATING = OperatingConditions(
    11.0, 970.0, life_years=15.0, working_days_per_year=250, hours_per_day=16.0
)

T1_NMM = 108298.97  # 9.55e6 * 11 / 970


def _example(pair: GearPairParameters, **operating: float) -> GearDesignInput:
    return GearDesignInput(pair, PINION_40CR, WHEEL_45, EXAMPLE_OPERATING)


# ---------------------------------------------------------------------------
# Scalar factors
# ---------------------------------------------------------------------------


class TestScalarFactors:
    def test_contact_ratio_factors_match_example(self) -> None:
        y_eps, z_eps = contact_ratio_factors(1.711)
        assert y_eps == pytest.approx(0.25 + 0.75 / 1.711)
        assert y_eps == pytest.approx(0.688, abs=1e-3)
        assert z_eps == pytest.approx(0.873, abs=1e-3)

    def test_contact_ratio_factors_reject_non_meshing_ratio(self) -> None:
        with pytest.raises(ValidationError):
            contact_ratio_factors(0.9)

    def test_zone_factor_standard_gear_is_textbook_2_5(self) -> None:
        alpha = math.radians(20.0)
        assert zone_factor(alpha, alpha) == pytest.approx(
            math.sqrt(2.0 / (math.cos(alpha) * math.sin(alpha)))
        )
        assert zone_factor(alpha, alpha) == pytest.approx(2.5, abs=0.01)

    def test_zone_factor_profile_shifted_pair(self) -> None:
        # ``alpha' = 21.988 deg``: ``Z_H`` drops below the standard-gear value.
        z_h = zone_factor(math.radians(20.0), math.radians(21.98825))
        assert z_h == pytest.approx(2.3684, rel=1e-4)
        assert z_h < zone_factor(math.radians(20.0), math.radians(20.0))

    def test_contact_stress_reproduces_example_design_result(self) -> None:
        # With ``K_H = 1.77`` the corrected diameter ``d1H = 70.022 mm`` gives
        # exactly ``[sigma_H] = 500.5 MPa`` (eq. 10-12).
        z_eps = contact_ratio_factors(1.711)[1]
        sigma_h = contact_stress(
            1.77, 2 * T1_NMM / 70.022, 70.022, 70.022, 112 / 35, 2.4936, 189.8, z_eps
        )
        assert sigma_h == pytest.approx(500.5, rel=2e-3)

    def test_contact_stress_on_trial_diameter(self) -> None:
        # ``d1t = 63.177 mm`` with ``K_Ht = 1.3`` gives ``[sigma_H]``; with the
        # real ``K_H = 1.77`` it is ``[sigma_H] sqrt(1.77 / 1.3) = 583.9 MPa``.
        z_eps = contact_ratio_factors(1.711)[1]
        u = 77 / 24

        def stress(k_h: float) -> float:
            return contact_stress(k_h, 2 * T1_NMM / 63.177, 63.177, 63.177, u, 2.4936, 189.8, z_eps)

        assert stress(1.3) == pytest.approx(500.5, rel=2e-3)
        assert stress(1.77) == pytest.approx(583.9, rel=2e-3)

    def test_bending_stress_reproduces_example_design_result(self) -> None:
        # Wheel: ``Y_Fa Y_Sa = 2.226 x 1.764``, ``K_F = 1.378``, ``m_t = 1.909 mm``
        # gives exactly ``[sigma_F]2 = 201 MPa`` (eq. 10-13).
        sigma_f = bending_stress(1.378, 2 * T1_NMM / 45.816, 2.226, 1.764, 0.688, 45.816, 1.909)
        assert sigma_f == pytest.approx(201.0, abs=1.0)

    def test_stress_cycles(self) -> None:
        assert stress_cycles(970.0, 60000.0) == pytest.approx(3.492e9)
        assert stress_cycles(960.0, 72000.0) == pytest.approx(4.1472e9)


# ---------------------------------------------------------------------------
# Full check: textbook example 10-1
# ---------------------------------------------------------------------------


class TestExampleTenOne:
    def test_life_factors_match_read_off_values(self) -> None:
        # Figure 10-19: ``K_HN1 = 0.88``, ``K_HN2 = 0.91``; figure 10-18: ``K_FN = 0.85 / 0.88``.
        report = strength_check(_example(EXAMPLE_TRIAL), options=EXAMPLE_OPTIONS)
        assert report.contact.life_factors[0] == pytest.approx(0.88, abs=0.01)
        assert report.contact.life_factors[1] == pytest.approx(0.91, abs=0.01)
        # The digitised curve 10-18 lies about 2 % above the read-off values.
        assert report.pinion_bending.life_factor == pytest.approx(0.85, abs=0.025)
        assert report.wheel_bending.life_factor == pytest.approx(0.88, abs=0.025)

    def test_allowable_stresses_with_read_off_limits(self) -> None:
        report = strength_check(_example(EXAMPLE_TRIAL), options=EXAMPLE_OPTIONS)
        assert report.contact.allowable_mpa[0] == pytest.approx(528.0, abs=6.0)
        assert report.contact.allowable_mpa[1] == pytest.approx(500.5, abs=6.0)
        assert report.pinion_bending.allowable_mpa == pytest.approx(304.0, abs=8.0)
        assert report.wheel_bending.allowable_mpa == pytest.approx(201.0, abs=4.0)

    def test_load_factors(self) -> None:
        report = strength_check(_example(EXAMPLE_TRIAL), options=EXAMPLE_OPTIONS)
        factors = report.load_factors
        assert factors.application == 1.0
        assert factors.dynamic == pytest.approx(1.12, abs=0.01)  # figure 10-8 read-off
        assert factors.contact_transverse == 1.2  # KA Ft / b < 100 N/mm
        assert factors.contact_face == pytest.approx(1.32, abs=0.005)  # table 10-4
        # 1.77 in the example, whose read-off K_V = 1.12 is 1 % above the analytic one.
        assert factors.contact == pytest.approx(1.77, abs=0.02)
        assert factors.contact == pytest.approx(
            factors.application * factors.dynamic * 1.2 * factors.contact_face
        )
        assert factors.bending_transverse == factors.contact_transverse

    def test_bending_load_factors(self) -> None:
        # ``m1 = 1.872 mm``: ``b/h = 10.67``, ``K_V = 1.08``, ``K_Fbeta = 1.276``.
        report = strength_check(_example(EXAMPLE_BENDING_TRIAL), options=EXAMPLE_OPTIONS)
        factors = report.load_factors
        assert report.width_over_height == pytest.approx(10.67, abs=0.05)
        assert factors.dynamic == pytest.approx(1.08, abs=0.02)
        assert factors.bending_face == pytest.approx(1.276, abs=0.01)
        # ``KA Ft / b = 107 N/mm >= 100`` gives ``K_Falpha = 1.0`` as in the example.
        assert factors.bending_transverse == 1.0
        assert factors.bending == pytest.approx(1.378, abs=0.03)

    def test_pitch_line_velocity_and_width_ratio(self) -> None:
        report = strength_check(_example(EXAMPLE_TRIAL), options=EXAMPLE_OPTIONS)
        assert report.pitch_line_velocity_m_s == pytest.approx(3.209, rel=1e-3)
        assert report.phi_d == pytest.approx(1.0)
        assert report.width_over_height == pytest.approx(63.177 / (2.25 * 63.177 / 24), rel=1e-6)

    def test_final_design_passes_both_checks(self) -> None:
        report = strength_check(_example(EXAMPLE_FINAL), options=EXAMPLE_OPTIONS)
        assert report.contact.stress_mpa == pytest.approx(493.8, rel=1e-3)
        assert report.contact.stress_mpa <= report.contact.governing_allowable_mpa
        assert report.contact.governing_gear == "wheel"
        assert report.pinion_bending.stress_mpa == pytest.approx(104.4, rel=1e-3)
        assert report.wheel_bending.stress_mpa == pytest.approx(100.9, rel=1e-3)
        assert report.satisfied
        assert report.remedies() == ()


# ---------------------------------------------------------------------------
# Full check: course assignment pair
# ---------------------------------------------------------------------------


class TestAssignmentPair:
    def test_values(self) -> None:
        report = strength_check(default_design_input())
        factors = report.load_factors
        assert (factors.application, factors.contact_transverse, factors.bending_transverse) == (
            1.0,
            1.2,
            1.2,
        )
        assert factors.dynamic == pytest.approx(1.1138, rel=1e-4)
        assert factors.contact_face == pytest.approx(1.3213, rel=1e-4)
        assert factors.contact == pytest.approx(1.7660, rel=1e-4)
        assert factors.bending == pytest.approx(1.7345, rel=1e-4)
        assert report.pitch_line_velocity_m_s == pytest.approx(3.418, rel=1e-4)
        assert report.contact_ratio == pytest.approx(1.5782, rel=1e-4)
        assert report.y_epsilon == pytest.approx(0.7252, rel=1e-4)
        assert report.z_epsilon == pytest.approx(0.8985, rel=1e-4)
        assert report.contact.z_h == pytest.approx(2.3684, rel=1e-4)

    def test_stresses_use_reference_circle_force(self) -> None:
        report = strength_check(default_design_input())
        assert report.forces.pitch_diameter_mm == pytest.approx(68.0)
        assert report.forces.tangential_n == pytest.approx(2925.86, rel=1e-5)
        assert report.contact.stress_mpa == pytest.approx(489.03, rel=1e-4)
        assert report.contact.allowable_mpa[1] == pytest.approx(496.01, rel=1e-4)
        assert report.pinion_bending.stress_mpa == pytest.approx(103.64, rel=1e-4)
        assert report.wheel_bending.stress_mpa == pytest.approx(104.71, rel=1e-4)

    def test_passes_with_small_contact_margin(self) -> None:
        report = strength_check(default_design_input())
        assert report.satisfied
        assert report.contact.utilisation == pytest.approx(0.986, abs=1e-3)
        assert report.contact.utilisation > 0.9
        assert max(item.utilisation for item in report.bending) < 0.5

    def test_cycles_and_allowables_from_database(self) -> None:
        report = strength_check(default_design_input())
        assert report.pinion_bending.stress_cycles == pytest.approx(4.1472e9)
        assert report.wheel_bending.stress_cycles == pytest.approx(4.1472e9 / (109 / 34))
        assert report.contact.fatigue_limits_mpa == (648.14, 548.06)
        assert report.pinion_bending.fatigue_limit_mpa == pytest.approx(528.44)
        assert report.contact.safety_factor == 1.0
        assert report.pinion_bending.safety_factor == 1.4

    def test_material_fatigue_fields_are_descriptive_only(self) -> None:
        design = default_design_input()
        baseline = strength_check(design)
        altered = replace(
            design,
            pinion_material=replace(
                design.pinion_material,
                contact_fatigue_limit_mpa=1200.0,
                bending_fatigue_limit_mpa=900.0,
            ),
            wheel_material=replace(
                design.wheel_material,
                contact_fatigue_limit_mpa=1100.0,
                bending_fatigue_limit_mpa=800.0,
            ),
        )
        # The fields are a descriptive snapshot; editing them cannot change
        # the check, which reads appendix A.7.
        assert strength_check(altered) == baseline

        # Explicit StrengthOptions values remain the only override path.
        overridden = strength_check(
            altered,
            options=StrengthOptions(
                contact_fatigue_limits_mpa=(700.0, 600.0),
                bending_fatigue_limits_mpa=(600.0, 400.0),
            ),
        )
        assert overridden.contact.fatigue_limits_mpa == (700.0, 600.0)
        assert tuple(item.fatigue_limit_mpa for item in overridden.bending) == (600.0, 400.0)


# ---------------------------------------------------------------------------
# Conclusions and remedies
# ---------------------------------------------------------------------------


class TestConclusions:
    def test_small_pair_fails_everything_and_suggests_remedies(self) -> None:
        small = GearPairParameters(2.0, 17, 40, 20.0, 0.0, 0.0, 30.0, 30.0)
        report = strength_check(
            GearDesignInput(small, PINION_MATERIAL_40CR, WHEEL_MATERIAL_45, EXAMPLE_OPERATING)
        )
        assert not report.satisfied
        assert not report.contact.satisfied
        assert not report.pinion_bending.satisfied
        assert not report.wheel_bending.satisfied
        assert all(
            margin < 0 for margin in (report.contact.margin_mpa, report.pinion_bending.margin_mpa)
        )
        remedies = report.remedies()
        assert len(remedies) == 3
        assert remedies[0].startswith("Contact fatigue fails")
        # 34 mm * utilisation^(2/3)
        assert f"{34.0 * report.contact.utilisation ** (2.0 / 3.0):.2f} mm" in remedies[0]
        assert "Bending fatigue of the pinion" in remedies[1]
        assert "Bending fatigue of the wheel" in remedies[2]
        assert report.as_dict()["remedies"] == list(remedies)
        assert report.as_dict()["satisfied"] is False

    def test_remedies_can_be_requested_in_chinese(self) -> None:
        small = GearPairParameters(2.0, 17, 40, 20.0, 0.0, 0.0, 30.0, 30.0)
        report = strength_check(
            GearDesignInput(small, PINION_MATERIAL_40CR, WHEEL_MATERIAL_45, EXAMPLE_OPERATING)
        )

        english = report.remedies()
        chinese = report.remedies(language="zh")

        assert len(chinese) == len(english) == 3
        assert chinese[0].startswith("齿面接触疲劳强度不足")
        assert chinese[1].startswith("小齿轮齿根弯曲疲劳强度不足")
        assert chinese[2].startswith("大齿轮齿根弯曲疲劳强度不足")
        # The default report stays English even after the GUI requests Chinese.
        assert report.as_dict()["remedies"] == list(english)

    def test_contact_remedy_estimate_really_passes(self) -> None:
        # Enlarging the pinion by the suggested factor with ``phi_d`` held
        # fixed must clear the contact check (the estimate ignores the change
        # of the load factors, so allow a small tolerance).
        small = GearPairParameters(2.0, 17, 40, 20.0, 0.0, 0.0, 30.0, 30.0)
        report = strength_check(
            GearDesignInput(small, PINION_MATERIAL_40CR, WHEEL_MATERIAL_45, EXAMPLE_OPERATING)
        )
        factor = report.contact.utilisation ** (2.0 / 3.0)
        teeth = math.ceil(17 * factor)
        bigger = GearPairParameters(
            2.0, teeth, round(teeth * 40 / 17), 20.0, 0.0, 0.0, 2.0 * teeth, 2.0 * teeth
        )
        after = strength_check(
            GearDesignInput(bigger, PINION_MATERIAL_40CR, WHEEL_MATERIAL_45, EXAMPLE_OPERATING)
        )
        assert after.contact.utilisation < 1.05

    def test_options_change_the_result(self) -> None:
        design = default_design_input()
        base = strength_check(design)
        wider = strength_check(design, options=StrengthOptions(contact_safety_factor=1.1))
        assert wider.contact.allowable_mpa[1] == pytest.approx(base.contact.allowable_mpa[1] / 1.1)
        assert not wider.satisfied  # the assignment pair passes with only 1.4 % margin
        heavier = strength_check(design, options=StrengthOptions(load_condition="moderate_impact"))
        assert heavier.load_factors.application == 1.5
        assert heavier.contact.stress_mpa > base.contact.stress_mpa
        assert heavier.contact.stress_mpa == pytest.approx(
            base.contact.stress_mpa * math.sqrt(1.5), rel=1e-6
        )


# ---------------------------------------------------------------------------
# Data surface
# ---------------------------------------------------------------------------


class TestDataSurface:
    def test_elastic_coefficients_table(self) -> None:
        assert ELASTIC_COEFFICIENTS[frozenset({"forged_steel", "forged_steel"})] == 189.8
        assert ELASTIC_COEFFICIENTS[frozenset({"cast_iron", "forged_steel"})] == 162.0

    def test_results_are_frozen(self) -> None:
        report = strength_check(default_design_input())
        for obj, name in (
            (report, "face_width_mm"),
            (report.contact, "z_h"),
            (report.pinion_bending, "y_fa"),
            (StrengthOptions(), "precision_grade"),
        ):
            with pytest.raises(FrozenInstanceError):
                setattr(obj, name, 0)  # type: ignore[misc]

    def test_accepts_precomputed_geometry(self) -> None:
        design = default_design_input()
        geometry = gear_pair_geometry(design.gear_pair)
        assert strength_check(design, geometry) == strength_check(design)

    def test_rejects_wrong_types(self) -> None:
        with pytest.raises(ValidationError):
            strength_check(default_design_input().gear_pair)
        with pytest.raises(ValidationError):
            strength_check(default_design_input(), geometry="pair")
        with pytest.raises(ValidationError):
            strength_check(default_design_input(), options={"grade": 7})
        with pytest.raises(ValidationError):
            strength_check(
                default_design_input(), options=StrengthOptions(contact_fatigue_limits_mpa=(600.0,))
            )

    def test_as_dict_is_plain_data(self) -> None:
        data = strength_check(default_design_input()).as_dict()
        assert data["load_factors"]["KH"] == pytest.approx(1.7660, rel=1e-4)
        assert data["contact"]["governing_gear"] == "wheel"
        assert [item["gear"] for item in data["bending"]] == ["pinion", "wheel"]
        assert data["forces"]["tangential_n"] == pytest.approx(2925.86, rel=1e-5)
        assert isinstance(data["remedies"], list)


# ---------------------------------------------------------------------------
# Option validation (issue #42)
# ---------------------------------------------------------------------------


class TestOptionsValidation:
    @pytest.mark.parametrize(
        "value", [0.0, -1.0, math.inf, -math.inf, math.nan, "189.8", True]
    )
    def test_rejects_non_positive_or_non_finite_elastic_coefficient(
        self, value: object
    ) -> None:
        options = StrengthOptions(elastic_coefficient=value)  # type: ignore[arg-type]
        with pytest.raises(ValidationError) as info:
            strength_check(default_design_input(), options=options)
        assert info.value.field == "elastic_coefficient"

    @pytest.mark.parametrize(
        "name", ["contact_safety_factor", "bending_safety_factor"]
    )
    @pytest.mark.parametrize("value", [0.0, -1.0, math.inf, -math.inf, math.nan, "1.0"])
    def test_rejects_invalid_safety_factors(self, name: str, value: object) -> None:
        options = replace(StrengthOptions(), **{name: value})
        with pytest.raises(ValidationError) as info:
            strength_check(default_design_input(), options=options)
        assert info.value.field == name

    def test_negative_safety_factor_with_override_is_rejected(self) -> None:
        # Before the unified validation this divided by a negative while
        # building [sigma_H] and could report a passing contact check.
        options = StrengthOptions(
            contact_fatigue_limits_mpa=(600.0, 550.0),
            contact_safety_factor=-1.0,
        )
        with pytest.raises(ValidationError) as info:
            strength_check(default_design_input(), options=options)
        assert info.value.field == "contact_safety_factor"

    @pytest.mark.parametrize(
        "override",
        [
            (600.0, -1.0),
            (600.0, 0.0),
            (600.0, math.inf),
            (600.0, math.nan),
            ("600", 550.0),
            (600.0,),
            (600.0, 550.0, 500.0),
            600.0,
        ],
    )
    def test_rejects_invalid_fatigue_limit_overrides(self, override: object) -> None:
        options = StrengthOptions(
            contact_fatigue_limits_mpa=override,  # type: ignore[arg-type]
            bending_fatigue_limits_mpa=override,  # type: ignore[arg-type]
        )
        with pytest.raises(ValidationError) as info:
            strength_check(default_design_input(), options=options)
        assert info.value.field == "fatigue_limits"

    @pytest.mark.parametrize(
        ("options", "field"),
        [
            (StrengthOptions(precision_grade=4), "precision_grade"),
            (StrengthOptions(precision_grade=13), "precision_grade"),
            (StrengthOptions(precision_grade=True), "precision_grade"),  # type: ignore[arg-type]
            (StrengthOptions(load_condition="bogus"), "load_condition"),
            (StrengthOptions(support="bogus"), "support"),
            (StrengthOptions(speed_increasing="yes"), "speed_increasing"),  # type: ignore[arg-type]
        ],
    )
    def test_rejects_invalid_choice_fields(
        self, options: StrengthOptions, field: str
    ) -> None:
        with pytest.raises(ValidationError) as info:
            strength_check(default_design_input(), options=options)
        assert info.value.field == field

    def test_accepts_valid_options_and_rejects_wrong_type(self) -> None:
        assert validate_strength_options(StrengthOptions()) is None
        with pytest.raises(ValidationError) as info:
            validate_strength_options({})  # type: ignore[arg-type]
        assert info.value.field == "options"
