"""Chinese wording of the messages the calculation kernel reports.

The kernel raises :class:`~src.data.errors.ValidationError` with a stable code
and its parameters; the bilingual templates live in
:mod:`src.data.messages`.  This module only picks Chinese for the GUI and
formats non-kernel exceptions unchanged.
"""

from __future__ import annotations

from src.data.errors import ValidationError

__all__ = ["STAGE_LABELS", "describe_failure", "error_text"]

#: Chinese names of the stages of a design run.
STAGE_LABELS: dict[str, str] = {
    "geometry": "几何计算",
    "forces": "受力分析",
    "strength check": "强度校核",
}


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
