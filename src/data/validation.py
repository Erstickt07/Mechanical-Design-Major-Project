"""Reusable runtime validators for the gear data model.

The GUI passes values as plain Python objects, so the dataclasses cannot rely
on static type hints alone.  Every helper raises :class:`ValidationError` with
the field name and a message that can be shown directly to the user.
"""

from __future__ import annotations

import math
import numbers

from .errors import ValidationError


def finite_number(field: str, value: object) -> float:
    """Return *value* as a finite float or raise a validation error."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise ValidationError(field, "not_number", {"value": value})
    try:
        number = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValidationError(field, "not_finite_number", {"value": value}) from exc
    if not math.isfinite(number):
        raise ValidationError(field, "not_finite", {"value": value})
    return number


def integer(
    field: str,
    value: object,
    *,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    """Return *value* as an integer, rejecting booleans and floats."""
    if isinstance(value, bool) or not isinstance(value, numbers.Integral):
        raise ValidationError(field, "not_integer", {"value": value})
    number = int(value)
    if minimum is not None and number < minimum:
        raise ValidationError(field, "below_minimum", {"minimum": minimum, "number": number})
    if maximum is not None and number > maximum:
        raise ValidationError(field, "above_maximum", {"maximum": maximum, "number": number})
    return number


def in_range(
    field: str,
    value: object,
    minimum: float,
    maximum: float,
    *,
    include_minimum: bool = True,
    include_maximum: bool = True,
) -> float:
    """Return *value* as a float constrained to the given interval."""
    number = finite_number(field, value)
    low_ok = number >= minimum if include_minimum else number > minimum
    high_ok = number <= maximum if include_maximum else number < maximum
    if not (low_ok and high_ok):
        left = "[" if include_minimum else "("
        right = "]" if include_maximum else ")"
        raise ValidationError(
            field,
            "out_of_range",
            {
                "left": left,
                "minimum": minimum,
                "maximum": maximum,
                "right": right,
                "number": number,
            },
        )
    return number


def positive(field: str, value: object) -> float:
    """Return *value* as a strictly positive float."""
    number = finite_number(field, value)
    if number <= 0:
        raise ValidationError(field, "not_positive", {"number": number})
    return number


def non_negative(field: str, value: object) -> float:
    """Return *value* as a float greater than or equal to zero."""
    number = finite_number(field, value)
    if number < 0:
        raise ValidationError(field, "below_zero", {"number": number})
    return number


def optional_positive(field: str, value: object) -> float | None:
    """Validate an optional positive number, passing ``None`` through."""
    if value is None:
        return None
    return positive(field, value)


def required_text(field: str, value: object) -> str:
    """Return trimmed non-empty text or raise a validation error."""
    if not isinstance(value, str):
        raise ValidationError(field, "not_text", {"actual": type(value).__name__})
    text = value.strip()
    if not text:
        raise ValidationError(field, "empty_text")
    return text
