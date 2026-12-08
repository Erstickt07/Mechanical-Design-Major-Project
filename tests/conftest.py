"""Shared pytest configuration."""

from __future__ import annotations

import os

import pytest

# Qt windows cannot open on a display-less CI runner, and when PyQt6 and
# PySide6 are both installed Matplotlib must be told which binding to load.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_API", "pyside6")


@pytest.fixture(scope="session")
def qt_app():
    """One QApplication for all GUI tests."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])
