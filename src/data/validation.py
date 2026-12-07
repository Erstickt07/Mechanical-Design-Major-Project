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
        raise ValidationError(field, f"must be a number; got {value!r}")
    try:
        number = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValidationError(field, f"must be a finite number; got {value!r}") from exc
    if not math.isfinite(number):
        raise ValidationError(field, f"must be finite; got {value!r}")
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
        raise ValidationError(field, f"must be an integer; got {value!r}")
    number = int(value)
    if minimum is not None and number < minimum:
        raise ValidationError(field, f"must be at least {minimum}; got {number}")
    if maximum is not None and number > maximum:
        raise ValidationError(field, f"must be at most {maximum}; got {number}")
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
            f"must be in {left}{minimum}, {maximum}{right}; got {number}",
        )
    return number


def positive(field: str, value: object) -> float:
    """Return *value* as a strictly positive float."""
    number = finite_number(field, value)
    if number <= 0:
        raise ValidationError(field, f"must be greater than 0; got {number}")
    return number


def non_negative(field: str, value: object) -> float:
    """Return *value* as a float greater than or equal to zero."""
    number = finite_number(field, value)
    if number < 0:
        raise ValidationError(field, f"must be greater than or equal to 0; got {number}")
    return number


def optional_positive(field: str, value: object) -> float | None:
    """Validate an optional positive number, passing ``None`` through."""
    if value is None:
        return None
    return positive(field, value)


def required_text(field: str, value: object) -> str:
    """Return trimmed non-empty text or raise a validation error."""
    if not isinstance(value, str):
        raise ValidationError(field, f"must be text; got {type(value).__name__}")
    text = value.strip()
    if not text:
        raise ValidationError(field, "must not be empty")
    return text
