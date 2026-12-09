"""Tests of the Chinese wording of the kernel messages shown by the form."""

from __future__ import annotations

import pytest

from src.app.design_run import DesignFailure
from src.app.messages import describe_failure, error_text, translate_message
from src.app.parameters import FieldError, path_for_field
from src.data.validation import ValidationError, integer, positive


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("must be greater than 0; got 0", "必须大于 0，当前为 0"),
        ("must be greater than or equal to 0; got -1.5", "必须不小于 0，当前为 -1.5"),
        ("must be at least 5; got 3", "不得小于 5，当前为 3"),
        ("must be at most 12; got 13", "不得超过 12，当前为 13"),
        ("must be in [0.1, 0.4); got 0.5", "应在 [0.1, 0.4) 范围内，当前为 0.5"),
        ("must not be negative", "不能为负数"),
        ("must be a finite number; got nan", "必须是有限数字，当前为 nan"),
        ("must be an integer; got 3.0", "必须是整数，当前为 3.0"),
        ("must not be empty", "不能为空"),
        (
            "no fatigue data for '42CrMo'; known materials: 40CR, 45",
            "没有材料“42CrMo”的疲劳极限数据；可选材料：40CR, 45",
        ),
        (
            "unknown load condition 'stormy'; expected one of uniform, light_impact",
            "未知的载荷状态 'stormy'；可选：uniform, light_impact",
        ),
        (
            "the tooth tip would be pointed; reduce the profile shift or add teeth",
            "齿顶会变尖：请减小变位系数或增加齿数",
        ),
        (
            "the tip circle must lie outside the base circle for this tooth count",
            "齿顶圆必须大于基圆：齿数太少或变位系数过大",
        ),
        (
            "the profile shift sum x1 + x2 is too negative for backlash-free meshing",
            "变位系数之和 x₁ + x₂ 过小，无法无侧隙啮合",
        ),
        (
            "unsupported combination hardened=True, support='symmetric', grade=9; "
            "soft grades are 6/7/8 and hardened grades are 5/6",
            "齿面硬度与支承布置组合下没有可用的精度等级"
            "（软齿面可用 6、7、8 级，硬齿面可用 5、6 级）",
        ),
    ],
)
def test_kernel_rules_are_translated(message: str, expected: str) -> None:
    assert translate_message(message) == expected


def test_a_message_without_a_rule_is_shown_as_it_is() -> None:
    assert translate_message("theta iteration did not converge") == (
        "theta iteration did not converge"
    )


def test_a_real_kernel_message_is_translated() -> None:
    with pytest.raises(ValidationError) as info:
        positive("module_mm", 0.0)
    message = translate_message(error_text(info.value))
    assert message == "必须大于 0，当前为 0.0"
    error = FieldError(path_for_field(info.value.field), info.value.field, message)
    assert str(error) == "模数 m (mm): 必须大于 0，当前为 0.0"

    with pytest.raises(ValidationError) as info:
        integer("precision_grade", 13, minimum=5, maximum=12)
    assert translate_message(info.value.message) == "不得超过 12，当前为 13"


def test_a_field_without_an_editor_is_named_in_chinese() -> None:
    assert str(FieldError(None, "involute", "stopped")) == "渐开线计算: stopped"
    assert str(FieldError(None, "qs", "outside the valid range")) == (
        "qs: outside the valid range"
    )


def test_a_failed_stage_is_described_in_chinese() -> None:
    assert describe_failure(DesignFailure("forces", RuntimeError("knot"))) == (
        "受力分析失败：knot"
    )
    failure = DesignFailure(
        "geometry", ValidationError("involute", "theta iteration is singular")
    )
    assert describe_failure(failure) == "几何计算失败：theta iteration is singular"


def test_other_exceptions_are_translated_like_messages() -> None:
    assert describe_failure(RuntimeError("must not be empty")) == "不能为空"
