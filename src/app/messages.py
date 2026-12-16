"""Chinese wording of the messages the calculation kernel reports.

The kernel raises :class:`~src.data.errors.ValidationError` with a stable code
and its parameters; the bilingual templates live in
:mod:`src.data.messages`.  This module only picks Chinese for the GUI and
formats non-kernel exceptions unchanged.
"""

from __future__ import annotations

from src.data.errors import ValidationError

__all__ = [
    "GEAR_LABELS",
    "LOAD_CONDITION_LABELS",
    "STAGE_LABELS",
    "SUPPORT_LABELS",
    "describe_failure",
    "display_value",
    "error_text",
]

#: Chinese names of the stages of a design run.
STAGE_LABELS: dict[str, str] = {
    "geometry": "几何计算",
    "forces": "受力分析",
    "strength check": "强度校核",
}

#: Chinese labels of the load conditions of table 10-2.
LOAD_CONDITION_LABELS: dict[str, str] = {
    "uniform": "均匀平稳",
    "light_impact": "轻微冲击",
    "moderate_impact": "中等冲击",
    "heavy_impact": "严重冲击",
}

#: Chinese labels of the shaft support arrangements of table 10-4.
SUPPORT_LABELS: dict[str, str] = {
    "symmetric": "对称布置",
    "non_symmetric": "非对称布置",
    "cantilever": "悬臂布置",
}

#: Chinese labels of the gears a result row can refer to.
GEAR_LABELS: dict[str, str] = {
    "pinion": "小齿轮",
    "wheel": "大齿轮",
}

_OPTION_LABELS: dict[str, dict[str, str]] = {
    "options.load_condition": LOAD_CONDITION_LABELS,
    "options.support": SUPPORT_LABELS,
}


def display_value(path: str, value: object) -> object:
    """Return the Chinese label of an option key stored at *path*.

    Values that are not internal keys of the option are returned unchanged, so
    the CSV parameter table can use this for every column.
    """
    labels = _OPTION_LABELS.get(path)
    if labels is None or not isinstance(value, str):
        return value
    return labels.get(value, value)


def describe_failure(failure: Exception, language: str = "zh") -> str:
    """Describe why a design run stopped, in Chinese."""
    stage = getattr(failure, "stage", None)
    error = getattr(failure, "error", failure)
    name = STAGE_LABELS.get(stage, stage)
    text = error_text(error, language)
    return f"{name}失败：{text}" if name else text


def error_text(error: BaseException, language: str = "zh") -> str:
    """Return the text of *error*; kernel rules are rendered from their code."""
    if isinstance(error, ValidationError):
        return error.localized_message(language)
    return str(error)
