"""Chinese wording of the messages the calculation kernel reports.

The kernel under :mod:`src.data` and :mod:`src.core` reports its rules in
English, and its own tests read that wording.  The form shows each message
next to the field that caused it, so it translates the rules here instead of
duplicating them.  A message that matches no rule is shown unchanged.
"""

from __future__ import annotations

import re

from src.data.errors import ValidationError

__all__ = ["STAGE_LABELS", "describe_failure", "error_text", "translate_message"]

#: Chinese names of the stages of a design run.
STAGE_LABELS: dict[str, str] = {
    "geometry": "几何计算",
    "forces": "受力分析",
    "strength check": "强度校核",
}



def _limits(match: re.Match[str]) -> str:
    """``must be at least 5; got 3`` in Chinese, keeping the limit and value."""
    _, limit, value = match.groups()
    verb = "不得超过" if match.group(1) == "at most" else "不得小于"
    return f"{verb} {limit}，当前为 {value}"


def _interval(match: re.Match[str]) -> str:
    left, low, high, right, value = match.groups()
    return f"应在 {left}{low}, {high}{right} 范围内，当前为 {value}"


def _choices(match: re.Match[str]) -> str:
    kind, unknown, known = match.groups()
    return f"未知的{kind}{unknown}；可选：{known}"


#: ``(pattern, replacement)``; the first matching pattern translates.
_RULES: tuple[tuple[re.Pattern[str], object], ...] = (
    (re.compile(r"^must be greater than 0; got (.+)$"), r"必须大于 0，当前为 \1"),
    (re.compile(r"^must be greater than or equal to 0; got (.+)$"), r"必须不小于 0，当前为 \1"),
    (re.compile(r"^must not be negative$"), "不能为负数"),
    (re.compile(r"^must be (at least|at most) (.+); got (.+)$"), _limits),
    (re.compile(r"^must be in (\[|\()(.+), ([^\]\)]+)(\]|\)); got (.+)$"), _interval),
    (re.compile(r"^must be (?:a )?finite(?: number)?; got (.+)$"), r"必须是有限数字，当前为 \1"),
    (re.compile(r"^must be a number; got (.+)$"), r"必须是数字，当前为 \1"),
    (re.compile(r"^must be an integer; got (.+)$"), r"必须是整数，当前为 \1"),
    (re.compile(r"^must not be empty$"), "不能为空"),
    (
        re.compile(r"^no fatigue data for '(.+)'; known materials: (.+)$"),
        r"没有材料“\1”的疲劳极限数据；可选材料：\2",
    ),
    (
        re.compile(r"^unknown load condition (.+); expected one of (.+)$"),
        r"未知的载荷状态 \1；可选：\2",
    ),
    (
        re.compile(r"^unknown support arrangement (.+); expected one of (.+)$"),
        r"未知的轴支承布置 \1；可选：\2",
    ),
    (
        re.compile(r"^the tooth tip would be pointed; reduce the profile shift or add teeth$"),
        "齿顶会变尖：请减小变位系数或增加齿数",
    ),
    (
        re.compile(r"^the tip circle must lie outside the base circle for this tooth count$"),
        "齿顶圆必须大于基圆：齿数太少或变位系数过大",
    ),
    (
        re.compile(r"^the profile shift sum x1 \+ x2 is too negative for backlash-free meshing$"),
        "变位系数之和 x₁ + x₂ 过小，无法无侧隙啮合",
    ),
    (
        re.compile(
            r"^unsupported combination hardened=.*, support=.*; "
            r"soft grades are 6/7/8 and hardened grades are 5/6$"
        ),
        "齿面硬度与支承布置组合下没有可用的精度等级（软齿面可用 6、7、8 级，硬齿面可用 5、6 级）",
    ),
)


def describe_failure(failure: Exception) -> str:
    """Describe why a design run stopped, in Chinese."""
    stage = getattr(failure, "stage", None)
    error = getattr(failure, "error", failure)
    name = STAGE_LABELS.get(stage, stage)
    text = translate_message(error_text(error))
    return f"{name}失败：{text}" if name else text


def error_text(error: BaseException) -> str:
    """Return the message of *error* without the field name its type may prefix."""
    if isinstance(error, ValidationError):
        return error.message
    return str(error)


def translate_message(message: str) -> str:
    """Return *message* in Chinese when one of the rules applies to it."""
    for pattern, replacement in _RULES:
        match = pattern.match(message)
        if match is None:
            continue
        if callable(replacement):
            return replacement(match)
        return pattern.sub(replacement, message)
    return message
