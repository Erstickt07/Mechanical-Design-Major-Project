"""Shared pytest configuration."""

from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from pathlib import Path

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


@pytest.fixture
def plain_dir():
    """Return an empty directory that is removed after the test.

    It is made with plain permissions: the private mode of pytest's own
    temporary directories is unreadable under some Windows sandboxes.
    """
    base = Path(tempfile.gettempdir()) / "gear-design-tests"
    base.mkdir(exist_ok=True)
    target = base / uuid.uuid4().hex
    target.mkdir()
    yield target
    shutil.rmtree(target, ignore_errors=True)
