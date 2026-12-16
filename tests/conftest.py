"""Shared pytest configuration."""

from __future__ import annotations

import hashlib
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


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """Keep pytest's cache out of a non-ASCII repository path.

    Some Windows systems cannot create ``.pytest_cache`` below a path that
    contains non-ASCII characters.  The cache only records convenience data,
    so move it to an ASCII temporary directory in that case.
    """
    root = str(config.rootpath)
    if root.isascii():
        return
    digest = hashlib.sha1(root.encode("utf-8")).hexdigest()[:12]
    cache_dir = Path(tempfile.gettempdir()) / "pytest-cache" / digest
    # Create it with ordinary permissions: pytest's own atomic cache setup
    # changes the directory mode and can fail under hardened Windows shells.
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache = getattr(config, "cache", None)
    if cache is None:
        # The cache provider has not built its Cache yet: steer that build.
        config._inicache["cache_dir"] = str(cache_dir)
    else:
        # A provider version that ran first has already built the Cache.
        cache._cachedir = cache_dir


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
