"""Tests for the export commands of the application window."""

from __future__ import annotations

from dataclasses import replace

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QFileDialog, QMessageBox

from src.app.design_run import DesignFailure
from src.app.export import CSV_HEADERS
from src.app.main_window import MainWindow

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@pytest.fixture
def out_dir(tmp_path_factory):
    """Return a plain directory: the private permissions of pytest's
    temporary directories cannot be read back in every sandbox."""
    import shutil
    import tempfile
    from pathlib import Path

    target = Path(tempfile.gettempdir()) / "gear-export-window"
    target.mkdir(exist_ok=True)
    yield target
    shutil.rmtree(target, ignore_errors=True)


def choose(monkeypatch, path: str) -> None:
    """Make every file dialog return *path*."""
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", staticmethod(lambda *args: (path, ""))
    )


def test_export_actions_follow_the_result(qt_app) -> None:
    window = MainWindow()
    assert window.export_csv_action.isEnabled()
    assert window.export_png_action.isEnabled()

    window._set_result(replace(window.result, layout=None, drawing_error="knot"))
    assert window.export_csv_action.isEnabled()
    assert not window.export_png_action.isEnabled()

    window.show_failure(DesignFailure("forces", RuntimeError("knot")))
    assert not window.export_csv_action.isEnabled()
    assert not window.export_png_action.isEnabled()


def test_export_csv_writes_the_results_of_the_window(qt_app, monkeypatch, out_dir) -> None:
    window = MainWindow()
    choose(monkeypatch, str(out_dir / "计算结果"))

    window.export_csv_dialog()

    text = (out_dir / "计算结果.csv").read_bytes().decode("utf-8-sig")
    assert text.splitlines()[0] == ",".join(CSV_HEADERS)
    assert "小齿轮变位系数" in text
    assert "已导出计算结果" in window.statusBar().currentMessage()


def test_export_png_writes_the_drawing_of_the_window(qt_app, monkeypatch, out_dir) -> None:
    window = MainWindow()
    choose(monkeypatch, str(out_dir / "drawing.png"))

    window.export_png_dialog()

    data = (out_dir / "drawing.png").read_bytes()
    assert data.startswith(PNG_SIGNATURE)
    assert "已导出啮合图" in window.statusBar().currentMessage()


def test_a_cancelled_dialog_exports_nothing(qt_app, monkeypatch, out_dir) -> None:
    window = MainWindow()
    before = window.statusBar().currentMessage()
    choose(monkeypatch, "")

    window.export_csv_dialog()
    window.export_png_dialog()

    assert list(out_dir.iterdir()) == []
    assert window.statusBar().currentMessage() == before


def test_a_file_that_cannot_be_written_opens_an_error(qt_app, monkeypatch, out_dir) -> None:
    window = MainWindow()
    shown = []
    monkeypatch.setattr(
        QMessageBox, "critical", staticmethod(lambda *args: shown.append(args[1:3]))
    )
    choose(monkeypatch, str(out_dir / "missing" / "results.csv"))

    window.export_csv_dialog()

    assert len(shown) == 1
    assert shown[0][0] == "导出失败"
    assert "results.csv" in shown[0][1]
    assert not (out_dir / "missing").exists()


def test_export_actions_are_in_the_file_menu(qt_app) -> None:
    window = MainWindow()
    menu = window.export_csv_action.associatedObjects()[0]
    assert menu is window.export_png_action.associatedObjects()[0]
    assert menu.title() == "文件(&F)"
    assert window.export_csv_action.shortcut().toString() == "Ctrl+E"
    assert window.export_png_action.shortcut().toString() == "Ctrl+Shift+E"
