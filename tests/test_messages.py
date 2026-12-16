"""Tests of the stable error codes and the bilingual kernel catalog."""

from __future__ import annotations

import pytest

from src.data.errors import ValidationError
from src.data.messages import MESSAGES, SUPPORTED_LANGUAGES, format_message
from src.data.validation import integer, positive


def test_every_message_has_every_supported_language() -> None:
    for code, translations in MESSAGES.items():
        assert set(translations) == set(SUPPORTED_LANGUAGES), code
        for template in translations.values():
            assert template, code


def test_validation_error_keeps_the_rule_and_its_parameters() -> None:
    with pytest.raises(ValidationError) as info:
        positive("module_mm", 0.0)

    error = info.value
    assert error.field == "module_mm"
    assert error.code == "not_positive"
    assert error.params == {"number": 0.0}
    # The default stays English for reports, exports and the command line.
    assert error.message == "must be greater than 0; got 0.0"
    assert str(error) == "module_mm: must be greater than 0; got 0.0"
    assert error.localized_message("zh") == "必须大于 0，当前为 0.0"


def test_stable_error_code_renders_chinese() -> None:
    with pytest.raises(ValidationError) as info:
        integer("precision_grade", 13, minimum=5, maximum=12)

    error = info.value
    assert error.code == "above_maximum"
    assert error.params == {"maximum": 12, "number": 13}
    assert error.localized_message("zh") == "不得超过 12，当前为 13"


def test_unknown_code_or_language_is_rejected() -> None:
    with pytest.raises(KeyError, match="missing_code"):
        ValidationError("module_mm", "missing_code")
    with pytest.raises(ValueError, match="unsupported language"):
        ValidationError("module_mm", "not_positive", {"number": 0.0}, language="fr")
    with pytest.raises(KeyError, match="missing_code"):
        format_message("missing_code")
