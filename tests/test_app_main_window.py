"""Tests for the application window and the GUI entry point."""

from __future__ import annotations

import time

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget

from src.app.main_window import FRAME_INTERVAL_MS, MainWindow, default_layout
from src.core import gear_pair_geometry
from src.data import DEFAULT_GEAR_PAIR
from src.viz.canvas import GearDrawingCanvas
from src.viz.placement import meshing_layout

ASSIGNMENT_PAIR = gear_pair_geometry(DEFAULT_GEAR_PAIR)


def test_window_hosts_the_canvas_above_the_controls(qt_app) -> None:
    window = MainWindow()
    central = window.centralWidget()
    assert isinstance(central, QWidget)
    assert not isinstance(central, GearDrawingCanvas)
    assert window.canvas.parent() is central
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


def test_animation_starts_paused_at_real_time(qt_app) -> None:
    window = MainWindow()
    assert not window.is_animating
    assert window.play_button.text() == "Play"
    assert window.timer.interval() == FRAME_INTERVAL_MS
    assert window.speed_combo.currentData() == pytest.approx(1.0)


def test_play_and_pause_toggle_the_timer(qt_app) -> None:
    window = MainWindow()
    window.play()
    assert window.is_animating
    assert window.play_button.text() == "Pause"
    window.play()  # idempotent while running
    assert window.is_animating
    window.pause()
    assert not window.is_animating
    assert window.play_button.text() == "Play"


def test_tick_advances_the_rotation_and_redraws(qt_app) -> None:
    window = MainWindow()
    window.play()
    window._last_tick_s = time.perf_counter() - 0.2
    window._on_frame()
    window.pause()

    angle = window.motion.pinion_rotation_rad
    assert 0.0 < angle < 0.5
    assert window.layout.pinion.rotation_rad == pytest.approx(angle)
    assert "Pinion rotation" in window.statusBar().currentMessage()


def test_reset_returns_to_the_drawing_pose(qt_app) -> None:
    window = MainWindow()
    window.play()
    window._last_tick_s = time.perf_counter() - 0.2
    window._on_frame()

    window.reset_animation()

    assert not window.is_animating
    assert window.motion.pinion_rotation_rad == 0.0
    assert window.layout.pinion.rotation_rad == pytest.approx(0.0)
    assert "θ₁ =    0.0°" in window.statusBar().currentMessage()


def test_speed_combo_changes_the_motion_speed(qt_app) -> None:
    window = MainWindow()
    window.speed_combo.setCurrentIndex(window.speed_combo.findData(2.0))
    assert window.motion.speed == pytest.approx(2.0)

    window.set_speed(0.5)

    assert window.motion.speed == pytest.approx(0.5)
    assert window.speed_combo.currentData() == pytest.approx(0.5)


def test_main_starts_and_quits(qt_app) -> None:
    from src import main as entry

    QTimer.singleShot(0, qt_app.quit)
    assert entry.main([]) == 0
    for widget in qt_app.topLevelWidgets():
        widget.close()
