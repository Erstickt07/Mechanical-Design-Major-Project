"""Validation error types for gear design inputs."""

from __future__ import annotations


class ValidationError(ValueError):
    """Raised when a user-supplied parameter fails validation.

    Parameters
    ----------
    field:
        Name of the invalid dataclass field, for example ``"module_mm"``.
    message:
        Human-readable explanation of the violated rule.  The message is
        intentionally free of implementation details so the GUI can display it
        directly to the user.
    """

    def __init__(self, field: str, message: str) -> None:
        self.field = field
        self.message = message
        super().__init__(f"{field}: {message}")
