"""Tests for the calculation run behind the application window."""

from __future__ import annotations

from dataclasses import replace

import pytest

from src.app import design_run
from src.app.design_run import DesignFailure, run_design
from src.core import StrengthOptions, strength_check
from src.data import ValidationError, default_design_input, fatigue_limits
from src.viz.placement import MeshingLayout


def test_assignment_run_matches_the_kernel() -> None:
    design = default_design_input()
    result = run_design(design)
    assert result.design is design
    assert result.options == StrengthOptions()
    assert result.geometry.center_distance_mm == pytest.approx(144.917, abs=1e-3)
    assert result.strength == strength_check(design, result.geometry)
    assert result.strength.satisfied
    assert result.forces.reference.tangential_n == pytest.approx(2925.858, abs=1e-3)
    assert isinstance(result.layout, MeshingLayout)
    assert result.layout.pair is result.geometry
    assert result.drawing_error is None


def test_options_are_passed_to_the_strength_check() -> None:
    design = default_design_input()
    result = run_design(design, StrengthOptions(load_condition="heavy_impact"))
    assert result.options.load_condition == "heavy_impact"
    assert result.strength.load_factors.application == 1.75


def test_drawing_can_be_skipped() -> None:
    result = run_design(default_design_input(), with_drawing=False)
    assert result.layout is None
    assert result.drawing_error is None
    assert result.strength.satisfied


def test_geometry_failure_names_the_stage_and_the_field() -> None:
    design = default_design_input()
    design = replace(
        design,
        gear_pair=replace(design.gear_pair, pinion_teeth=10, pinion_profile_shift=1.0),
    )
    with pytest.raises(DesignFailure) as info:
        run_design(design)
    assert info.value.stage == "geometry"
    assert isinstance(info.value.error, ValidationError)
    assert "pointed" in str(info.value)
    assert info.value.field_path == "gear_pair.pinion_profile_shift"


def test_strength_failure_names_the_stage() -> None:
    design = default_design_input()
    design = replace(
        design,
        # The limits are set directly, as a script could do; they are only a
        # descriptive snapshot, so the strength check still reads the database
        # and rejects the name.
        wheel_material=replace(
            design.wheel_material,
            name="20CrMnTi",
            contact_fatigue_limit_mpa=1500.0,
            bending_fatigue_limit_mpa=850.0,
        ),
    )
    with pytest.raises(DesignFailure) as info:
        run_design(design)
    assert info.value.stage == "strength check"
    assert "no fatigue data" in str(info.value)
    # The kernel names "material" for both gears, so the run cannot tell which
    # gear is wrong; the form builder attributes that case itself.
    assert info.value.field_path is None


def test_named_material_at_another_hardness_uses_its_category() -> None:
    design = default_design_input()
    design = replace(
        design, wheel_material=replace(design.wheel_material, hardness_hbs=200.0)
    )
    result = run_design(design)
    # 45 at 200 HBS is read from the carbon-steel line of appendix A.7.
    assert result.strength.bending[1].fatigue_limit_mpa == pytest.approx(
        fatigue_limits("V_carbon_steel", 200.0)[1]
    )


def test_unexpected_kernel_error_is_reported_not_lost() -> None:
    design = default_design_input()

    def explode(*args: object, **kwargs: object) -> None:
        raise ZeroDivisionError("division by zero")

    original = design_run.mesh_forces
    design_run.mesh_forces = explode
    try:
        with pytest.raises(DesignFailure) as info:
            run_design(design)
    finally:
        design_run.mesh_forces = original
    assert info.value.stage == "forces"
    assert info.value.field_path is None
    assert "division by zero" in str(info.value)


def test_a_profile_failure_keeps_the_numerical_results(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(pair: object) -> None:
        raise ValidationError("profile", "tooth_space_vanishes")

    monkeypatch.setattr(design_run, "gear_profiles", explode)
    result = run_design(default_design_input())
    assert result.layout is None
    assert result.drawing_error == (
        "profile: the tooth space vanishes at the root circle; reduce the profile shift"
    )
    assert result.geometry.center_distance_mm == pytest.approx(144.917, abs=1e-3)
    assert result.strength.satisfied
