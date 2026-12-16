"""Tests for the application window and the GUI entry point."""

from __future__ import annotations

import sys
import time
from dataclasses import replace

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDockWidget, QTabWidget

from src.app.design_run import DesignFailure
from src.app.main_window import FRAME_INTERVAL_MS, MainWindow, default_layout
from src.app.results_panel import VERDICT_ERROR, VERDICT_OK
from src.core import gear_pair_geometry
from src.data import DEFAULT_GEAR_PAIR, ValidationError, default_design_input
from src.viz.canvas import GearDrawingCanvas

ASSIGNMENT_PAIR = gear_pair_geometry(DEFAULT_GEAR_PAIR)


def edited_design(**changes):
    """Return the assignment design with its gear pair fields *changed*."""
    design = default_design_input()
    return replace(design, gear_pair=replace(design.gear_pair, **changes))


def status(window) -> str:
    return window.statusBar().currentMessage()


def settle(qt_app, window) -> None:
    """Process events until no design is being calculated."""
    deadline = time.perf_counter() + 20.0
    while window.is_calculating and time.perf_counter() < deadline:
        qt_app.processEvents()
        time.sleep(0.002)
    qt_app.processEvents()
    assert not window.is_calculating


# -- layout ---------------------------------------------------------------


def test_window_hosts_the_canvas_in_the_drawing_tab(qt_app) -> None:
    window = MainWindow()
    central = window.centralWidget()
    assert isinstance(central, QTabWidget)
    assert window.tabs is central
    assert window.tabs.tabText(0) == "齿轮啮合演示"
    assert window.tabs.tabText(1) == "计算结果"
    assert not isinstance(central, GearDrawingCanvas)
    assert window.canvas.window() is window
    assert len(window.canvas.figure.axes) == 1
    assert window.windowTitle() == "直齿轮副设计"


def test_window_hosts_the_parameters_in_a_dock(qt_app) -> None:
    window = MainWindow()
    dock = window.findChild(QDockWidget, "parameters-dock")
    assert dock.widget() is window.input_panel
    assert dock.isVisibleTo(window)
    assert window.parameters_action.isChecked()


def test_window_shows_and_resizes(qt_app) -> None:
    window = MainWindow()
    window.resize(1000, 600)
    window.show()
    qt_app.processEvents()
    assert window.isVisible()
    assert window.canvas.isVisible()
    assert (window.width(), window.height()) == (1000, 600)
    window.close()


def test_default_layout_matches_the_assignment_pair(qt_app) -> None:
    layout = default_layout()
    assert layout.center_distance_mm == pytest.approx(ASSIGNMENT_PAIR.center_distance_mm)
    assert layout.pinion.geometry.teeth == 34
    assert layout.wheel.geometry.teeth == 109


# -- results --------------------------------------------------------------


def test_window_reports_the_centre_distance_and_the_verdict(qt_app) -> None:
    window = MainWindow()
    assert "144.917" in status(window)
    assert "疲劳校核通过" in status(window)


def test_window_shows_the_assignment_result_in_every_view(qt_app) -> None:
    window = MainWindow()
    result = window.result
    assert result.design.gear_pair is DEFAULT_GEAR_PAIR or result.design == default_design_input()
    assert window.canvas.layout is result.layout
    assert window.results_panel.verdict_label.text() == VERDICT_OK
    assert window.results_panel.table("geometry").rowCount() > 0


def test_window_accepts_a_custom_design(qt_app) -> None:
    design = edited_design(wheel_teeth=100)
    window = MainWindow(design)
    assert window.result.geometry.wheel.teeth == 100
    assert window.canvas.layout.wheel.geometry.teeth == 100
    assert window.input_panel.values()["gear_pair.wheel_teeth"] == "100"


def test_calculate_shows_the_edited_design(qt_app) -> None:
    window = MainWindow()
    window.input_panel.set_text("gear_pair.wheel_teeth", "100")

    window.calculate()
    settle(qt_app, window)

    assert window.result.design.gear_pair.wheel_teeth == 100
    assert window.canvas.layout.wheel.geometry.teeth == 100
    assert "144.917" not in status(window)


def test_an_invalid_form_is_not_calculated(qt_app) -> None:
    window = MainWindow()
    window.input_panel.set_text("gear_pair.module_mm", "abc")
    window.input_panel.calculate_button.click()

    assert window.result.design.gear_pair.module_mm == DEFAULT_GEAR_PAIR.module_mm
    assert window.input_panel.error_text().startswith("模数 m (mm)")


def test_calculate_key_works_while_the_parameter_panel_is_hidden(qt_app) -> None:
    window = MainWindow()
    window.show()
    window.parameters_action.setChecked(False)
    qt_app.processEvents()
    window.input_panel.set_text("gear_pair.wheel_teeth", "101")

    QTest.keyClick(window, Qt.Key.Key_F5)
    settle(qt_app, window)

    assert window.result.design.gear_pair.wheel_teeth == 101


def test_a_failure_of_one_field_opens_the_parameter_panel(qt_app) -> None:
    window = MainWindow()
    window.parameters_action.setChecked(False)
    failure = DesignFailure(
        "strength check", ValidationError("pinion_teeth", "not_positive", {"number": 0})
    )

    window.show_failure(failure)

    assert window.dock.isVisibleTo(window)
    assert "必须大于 0" in window.input_panel.error_text()
    assert "gear_pair.pinion_teeth" in window.input_panel.invalid_paths()


def test_a_failure_without_a_field_is_shown_in_the_results(qt_app) -> None:
    window = MainWindow()

    window.show_failure(DesignFailure("forces", RuntimeError("knot")))

    assert window.result is None
    assert window.tabs.currentIndex() == 1
    assert window.results_panel.verdict_label.text() == VERDICT_ERROR
    assert "受力分析失败" in window.results_panel.remedies_label.text()
    assert "knot" in window.results_panel.remedies_label.text()
    assert "疲劳校核通过" not in status(window)


def test_a_pair_that_cannot_be_drawn_keeps_the_results(qt_app) -> None:
    window = MainWindow()
    result = replace(window.result, layout=None, drawing_error="undercut tooth")

    window._set_result(result)

    assert window.drawing_error_label.isVisibleTo(window)
    assert "undercut tooth" in window.drawing_error_label.text()
    assert window.results_panel.table("geometry").rowCount() > 0


# -- navigation -----------------------------------------------------------


def test_results_and_drawing_tabs_are_reachable(qt_app) -> None:
    window = MainWindow()
    window.show_results("bending")
    assert window.tabs.currentIndex() == 1
    assert window.results_action.isChecked()
    assert not window.drawing_action.isChecked()
    current = window.results_panel.tabs
    assert current.tabText(current.currentIndex()) == "齿根弯曲疲劳"

    window.show_drawing()
    assert window.tabs.currentIndex() == 0
    assert window.drawing_action.isChecked()


def test_view_menu_actions_switch_the_tabs(qt_app) -> None:
    window = MainWindow()
    window.results_action.trigger()
    assert window.tabs.currentIndex() == 1
    window.drawing_action.trigger()
    assert window.tabs.currentIndex() == 0


def test_parameter_panel_can_be_hidden_and_shown(qt_app) -> None:
    window = MainWindow()
    window.show()
    window.parameters_action.setChecked(False)
    qt_app.processEvents()
    assert not window.dock.isVisible()

    window.parameters_action.setChecked(True)
    qt_app.processEvents()
    assert window.dock.isVisible()


def test_reset_to_assignment_restores_the_values_and_the_result(qt_app) -> None:
    window = MainWindow(edited_design(wheel_teeth=100))
    window.input_panel.set_text("gear_pair.module_mm", "3")
    window.calculate()
    settle(qt_app, window)

    window.reset_to_assignment()
    settle(qt_app, window)

    assert window.input_panel.values()["gear_pair.module_mm"] == "2"
    assert window.result.design.gear_pair == DEFAULT_GEAR_PAIR
    assert "144.917" in status(window)


# -- animation ------------------------------------------------------------


def test_animation_starts_paused_at_real_time(qt_app) -> None:
    window = MainWindow()
    assert not window.is_animating
    assert window.play_button.text() == "播放"
    assert window.timer.interval() == FRAME_INTERVAL_MS
    assert window.speed_combo.currentData() == pytest.approx(1.0)


def test_play_and_pause_toggle_the_timer(qt_app) -> None:
    window = MainWindow()
    window.play()
    assert window.is_animating
    assert window.play_button.text() == "暂停"
    window.play()  # idempotent while running
    assert window.is_animating
    window.pause()
    assert not window.is_animating
    assert window.play_button.text() == "播放"


def test_tick_advances_the_rotation_and_redraws(qt_app) -> None:
    window = MainWindow()
    window.play()
    window._last_tick_s = time.perf_counter() - 0.2
    window._on_frame()
    window.pause()

    angle = window.motion.pinion_rotation_rad
    assert 0.0 < angle < 0.5
    assert window.layout.pinion.rotation_rad == pytest.approx(angle)
    assert "小齿轮转角" in status(window)


def test_reset_returns_to_the_drawing_pose(qt_app) -> None:
    window = MainWindow()
    window.play()
    window._last_tick_s = time.perf_counter() - 0.2
    window._on_frame()

    window.reset_animation()

    assert not window.is_animating
    assert window.motion.pinion_rotation_rad == 0.0
    assert window.layout.pinion.rotation_rad == pytest.approx(0.0)
    assert "θ₁ =    0.0°" in status(window)


def test_speed_combo_changes_the_motion_speed(qt_app) -> None:
    window = MainWindow()
    window.speed_combo.setCurrentIndex(window.speed_combo.findData(2.0))
    assert window.motion.speed == pytest.approx(2.0)

    window.set_speed(0.5)

    assert window.motion.speed == pytest.approx(0.5)
    assert window.speed_combo.currentData() == pytest.approx(0.5)


def test_a_new_design_keeps_the_animation_settings(qt_app) -> None:
    window = MainWindow()
    window.set_speed(2.0)
    window.play()
    window._last_tick_s = time.perf_counter() - 0.2
    window._on_frame()
    window.pause()
    angle = window.motion.pinion_rotation_rad
    window.input_panel.set_text("gear_pair.wheel_teeth", "100")

    window.calculate()
    settle(qt_app, window)

    assert window.motion.speed == pytest.approx(2.0)
    assert window.motion.pinion_rotation_rad == pytest.approx(angle, abs=1e-6)
    assert window.layout.pinion.rotation_rad == pytest.approx(angle, abs=1e-6)
    assert not window.is_animating


def test_a_new_design_does_not_stop_a_running_animation(qt_app) -> None:
    window = MainWindow()
    window.play()
    window.input_panel.set_text("gear_pair.wheel_teeth", "100")

    window.calculate()
    settle(qt_app, window)
    window.pause()

    assert window.layout.wheel.geometry.teeth == 100
    assert window.layout.pinion.rotation_rad == pytest.approx(window.motion.pinion_rotation_rad)


# -- background calculation ------------------------------------------------


def test_a_run_does_not_block_the_window(qt_app, monkeypatch) -> None:
    import src.app.design_worker as worker_module

    real_run = worker_module.run_design
    ticks = []

    def slow_run(design, options=None, **kwargs):
        time.sleep(0.3)
        return real_run(design, options, **kwargs)

    monkeypatch.setattr(worker_module, "run_design", slow_run)
    window = MainWindow()
    window.input_panel.set_text("gear_pair.wheel_teeth", "100")
    QTimer.singleShot(0, lambda: ticks.append(1))

    window.calculate()
    qt_app.processEvents()

    assert ticks, "the event loop ran while the design was being calculated"
    assert window.is_calculating
    assert not window.calculate_action.isEnabled()
    assert "正在计算" in status(window)
    assert window.result.design.gear_pair.wheel_teeth == 109
    settle(qt_app, window)
    assert window.result.design.gear_pair.wheel_teeth == 100
    assert window.calculate_action.isEnabled()
    assert "疲劳校核通过" in status(window)


def test_requests_made_while_a_run_is_busy_are_coalesced(qt_app, monkeypatch) -> None:
    import src.app.design_worker as worker_module

    real_run = worker_module.run_design
    runs = []

    def counting_run(design, options=None, **kwargs):
        runs.append(design.gear_pair.wheel_teeth)
        time.sleep(0.05)
        return real_run(design, options, **kwargs)

    monkeypatch.setattr(worker_module, "run_design", counting_run)
    window = MainWindow()
    window.input_panel.set_text("gear_pair.wheel_teeth", "100")
    window.calculate()
    window.input_panel.set_text("gear_pair.wheel_teeth", "101")
    window.calculate()
    window.input_panel.set_text("gear_pair.wheel_teeth", "102")
    window.calculate()
    settle(qt_app, window)

    assert runs == [100, 102], "the first run finishes, the middle one is skipped"
    assert window.result.design.gear_pair.wheel_teeth == 102


def test_closing_the_window_waits_for_the_run(qt_app, monkeypatch) -> None:
    import src.app.design_worker as worker_module

    real_run = worker_module.run_design

    def slow_run(design, options=None, **kwargs):
        time.sleep(0.3)
        return real_run(design, options, **kwargs)

    monkeypatch.setattr(worker_module, "run_design", slow_run)
    window = MainWindow()
    window.input_panel.set_text("gear_pair.wheel_teeth", "100")
    window.calculate()
    qt_app.processEvents()

    window.close()
    qt_app.processEvents()

    assert window._worker is None


def test_main_exports_the_assignment_without_a_window(qt_app, plain_dir) -> None:
    from src import main as entry

    for stream in (sys.stdout, sys.stderr):
        assert entry.main(["--export", str(plain_dir)]) == 0
    names = sorted(path.name for path in plain_dir.iterdir())
    assert names == ["drawing.png", "results.csv"]
    assert (plain_dir / "results.csv").read_bytes()[:3] == b"\xef\xbb\xbf"
    assert (plain_dir / "drawing.png").read_bytes().startswith(b"\x89PNG")


def test_main_reports_a_failed_assignment_on_stderr(monkeypatch, capsys, plain_dir) -> None:
    from src import main as entry

    def fail(*args, **kwargs):
        raise DesignFailure(
            "geometry", ValidationError("module_mm", "not_positive", {"number": 0})
        )

    monkeypatch.setattr(entry, "run_design", fail)
    assert entry.main(["--export", str(plain_dir)]) == 1
    assert "几何计算失败" in capsys.readouterr().err
    assert list(plain_dir.iterdir()) == []


def test_main_rejects_an_unknown_option(capsys) -> None:
    from src import main as entry

    assert entry.main(["--bogus"]) == 2
    assert entry.main(["--export"]) == 2
    assert capsys.readouterr().err.count(entry.USAGE) == 2


def test_main_starts_and_quits(qt_app) -> None:
    from src import main as entry

    QTimer.singleShot(0, qt_app.quit)
    assert entry.main([]) == 0
    for widget in qt_app.topLevelWidgets():
        widget.close()
