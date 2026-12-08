"""Tests for the application window and the GUI entry point."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QTimer

from src.app.main_window import MainWindow, default_layout
from src.core import gear_pair_geometry
from src.data import DEFAULT_GEAR_PAIR
from src.viz.canvas import GearDrawingCanvas
from src.viz.placement import meshing_layout

ASSIGNMENT_PAIR = gear_pair_geometry(DEFAULT_GEAR_PAIR)


def test_window_embeds_the_canvas(qt_app) -> None:
    window = MainWindow()
    assert isinstance(window.centralWidget(), GearDrawingCanvas)
    assert window.canvas is window.centralWidget()
    assert window.canvas.layout is not None
    assert len(window.canvas.figure.axes) == 1
    assert window.windowTitle() == "Spur Gear Pair"


def test_window_reports_the_centre_distance(qt_app) -> None:
    window = MainWindow()
    assert "144.917" in window.statusBar().currentMessage()


def test_window_shows_and_resizes(qt_app) -> None:
    window = MainWindow()
    window.resize(900, 600)
    window.show()
    qt_app.processEvents()
    assert window.isVisible()
    assert window.canvas.isVisible()
    assert (window.width(), window.height()) == (900, 600)
    window.close()


def test_window_accepts_a_custom_layout(qt_app) -> None:
    rotated = meshing_layout(ASSIGNMENT_PAIR, pinion_rotation_rad=0.2)
    window = MainWindow(rotated)
    assert window.canvas.layout is rotated


def test_default_layout_matches_the_assignment_pair(qt_app) -> None:
    layout = default_layout()
    assert layout.center_distance_mm == pytest.approx(
        ASSIGNMENT_PAIR.center_distance_mm
    )
    assert layout.pinion.geometry.teeth == 34
    assert layout.wheel.geometry.teeth == 109


def test_main_starts_and_quits(qt_app) -> None:
    from src import main as entry

    QTimer.singleShot(0, qt_app.quit)
    assert entry.main([]) == 0
    for widget in qt_app.topLevelWidgets():
        widget.close()
