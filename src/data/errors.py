"""Validation error types for gear design inputs."""

from __future__ import annotations

from collections.abc import Mapping

from .messages import format_message


class ValidationError(ValueError):
    """Raised when a user-supplied parameter fails validation.

    Parameters
    ----------
    field:
        Name of the invalid dataclass field, for example ``"module_mm"``.
    code:
        Stable identifier of the violated rule, for example ``"not_positive"``.
        The identifier is independent of the wording and of the display
        language.
    params:
        Parameters of the rule, for example ``{"number": 0.0}``.
    language:
        Language used for :attr:`message`.  The default is English, so
        reports, exports and the command line stay unchanged; the GUI asks
        for :meth:`localized_message` in Chinese.
    """

    def __init__(
        self,
        field: str,
        code: str,
        params: Mapping[str, object] | None = None,
        *,
        language: str = "en",
    ) -> None:
        self.field = field
        self.code = code
        self.params = dict(params or {})
        self.message = format_message(code, self.params, language=language)
        super().__init__(f"{field}: {self.message}")

    def localized_message(self, language: str = "en") -> str:
        """Return the message in *language*, keeping the same rule and params."""
        return format_message(self.code, self.params, language=language)
