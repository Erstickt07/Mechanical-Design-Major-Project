"""Smoke tests that bootstrap the test suite and verify core dependencies."""

import sys


def test_python_version() -> None:
    assert sys.version_info >= (3, 10)


def test_numpy_importable() -> None:
    import numpy

    assert numpy is not None


def test_basic_logic() -> None:
    assert 2 + 2 == 4
