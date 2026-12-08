"""Shared pytest configuration."""

from __future__ import annotations

import os

# Qt windows cannot open on a display-less CI runner, and when PyQt6 and
# PySide6 are both installed Matplotlib must be told which binding to load.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_API", "pyside6")
