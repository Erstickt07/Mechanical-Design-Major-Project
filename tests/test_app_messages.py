"""Tests of the Chinese wording the GUI shows for kernel rules."""

from __future__ import annotations

import pytest

from src.app.design_run import DesignFailure
from src.app.messages import describe_failure, display_value, error_text
from src.app.parameters import FieldError, path_for_field
from src.data.errors import ValidationError
from src.data.validation import integer, positive


@pytest.mark.parametrize(
    ("code", "params", "expected"),
    [
        ("not_positive", {"number": 0.0}, "必须大于 0，当前为 0.0"),
        ("below_zero", {"number": -1.5}, "必须不小于 0，当前为 -1.5"),
        ("below_minimum", {"minimum": 5, "number": 3}, "不得小于 5，当前为 3"),
        ("above_maximum", {"maximum": 12, "number": 13}, "不得超过 12，当前为 13"),
        (
            "out_of_range",
            {"left": "[", "minimum": 0.1, "maximum": 0.4, "right": ")", "number": 0.5},
            "应在 [0.1, 0.4) 范围内，当前为 0.5",
        ),
        ("not_negative", {}, "不能为负数"),
        ("not_finite", {"value": float("nan")}, "必须是有限数字，当前为 nan"),
        ("not_integer", {"value": 3.0}, "必须是整数，当前为 3.0"),
        ("empty_text", {}, "不能为空"),
        (
            "no_fatigue_data",
            {"name": "42CrMo", "known": "40CR, 45"},
            "没有材料“42CrMo”的疲劳极限数据；可选材料：40CR, 45",
        ),
        (
            "unknown_load_condition",
            {"value": "stormy", "allowed": "uniform, light_impact"},
            "未知的载荷状态 'stormy'；可选：uniform, light_impact",
        ),
        ("pointed_tip", {}, "齿顶会变尖：请减小变位系数或增加齿数"),
        ("tip_inside_base", {}, "齿顶圆必须大于基圆：齿数太少或变位系数过大"),
        ("shift_sum_too_negative", {}, "变位系数之和 x₁ + x₂ 过小，无法无侧隙啮合"),
        (
            "unsupported_combination",
            {"hardened": True, "support": "symmetric", "grade": 9},
            "齿面硬度与支承布置组合下没有可用的精度等级"
            "（软齿面可用 6、7、8 级，硬齿面可用 5、6 级）",
        ),
        ("theta_not_converged", {}, "θ 迭代未收敛"),
        ("qs_out_of_range", {}, "qs 超出有效范围 [1, 8)"),
    ],
)
def test_kernel_codes_are_rendered_in_chinese(
    code: str, params: dict[str, object], expected: str
) -> None:
    error = ValidationError("field", code, params)
    assert error_text(error) == expected


def test_a_real_kernel_message_is_translated() -> None:
    with pytest.raises(ValidationError) as info:
        positive("module_mm", 0.0)
    message = error_text(info.value)
    assert message == "必须大于 0，当前为 0.0"
    error = FieldError(path_for_field(info.value.field), info.value.field, message)
    assert str(error) == "模数 m (mm): 必须大于 0，当前为 0.0"

    with pytest.raises(ValidationError) as info:
        integer("precision_grade", 13, minimum=5, maximum=12)
    assert error_text(info.value) == "不得超过 12，当前为 13"


def test_a_field_without_an_editor_is_named_in_chinese() -> None:
    assert str(FieldError(None, "involute", "stopped")) == "渐开线计算: stopped"
    assert str(FieldError(None, "qs", "outside the valid range")) == (
        "qs: outside the valid range"
    )


def test_a_failed_stage_is_described_in_chinese() -> None:
    assert describe_failure(DesignFailure("forces", RuntimeError("knot"))) == (
        "受力分析失败：knot"
    )
    failure = DesignFailure("geometry", ValidationError("involute", "theta_singular"))
    assert describe_failure(failure) == "几何计算失败：θ 迭代出现奇异"


def test_other_exceptions_are_not_rewritten() -> None:
    assert describe_failure(RuntimeError("must not be empty")) == "must not be empty"


@pytest.mark.parametrize(
    ("path", "value", "expected"),
    [
        ("options.load_condition", "heavy_impact", "严重冲击"),
        ("options.support", "cantilever", "悬臂布置"),
        ("options.load_condition", "unknown", "unknown"),
        ("gear_pair.module_mm", 2.0, 2.0),
    ],
)
def test_option_keys_are_shown_with_the_form_labels(
    path: str, value: object, expected: object
) -> None:
    assert display_value(path, value) == expected
