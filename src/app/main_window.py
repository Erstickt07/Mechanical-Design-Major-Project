"""Application window: parameter input, drawing, simulation and results."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, QTimer
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QComboBox,
    QDockWidget,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.app.design_run import DesignFailure, DesignResult, run_design
from src.app.design_worker import DesignWorker
from src.app.export import save_drawing, write_results_csv
from src.app.input_panel import InputPanel
from src.app.messages import describe_failure, error_text, translate_message
from src.app.parameters import FieldError, FormValidationError, build_design
from src.app.results_panel import ResultsPanel
from src.core import StrengthOptions, gear_pair_geometry
from src.data import DEFAULT_GEAR_PAIR, GearDesignInput, default_design_input
from src.viz.canvas import GearDrawingCanvas
from src.viz.motion import MeshingMotion
from src.viz.placement import MeshingLayout, meshing_layout

#: Timer period of the animation, in milliseconds.  A repaint of the full
#: drawing costs more than this period on a software renderer, so the timer
#: coalesces frames; the rotation itself is advanced by the elapsed wall
#: clock time, which keeps the animation at the physical speed.
FRAME_INTERVAL_MS = 40

#: Speed factors offered by the toolbar, as ``(label, factor)`` pairs.
SPEED_CHOICES = (
    ("0.25×", 0.25),
    ("0.5×", 0.5),
    ("1×", 1.0),
    ("2×", 2.0),
)

#: Suggested file names of the two exports.
CSV_FILE_NAME = "齿轮副计算结果.csv"
PNG_FILE_NAME = "齿轮副啮合图.png"

#: Titles of the central tabs.
DRAWING_TAB = "齿轮啮合演示"
RESULTS_TAB = "计算结果"


def default_layout() -> MeshingLayout:
    """Build the layout of the design assignment pair."""
    return meshing_layout(gear_pair_geometry(DEFAULT_GEAR_PAIR))


class MainWindow(QMainWindow):
    """Window with the parameter form, the drawing and the result tables.

    The *Calculate* button (F5) reads the form, runs the whole design and
    shows the result in every view.  An invalid form is marked in place by
    the input panel and is never calculated.
    """

    def __init__(
        self,
        design: GearDesignInput | None = None,
        options: StrengthOptions | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("直齿轮副设计")
        self.resize(1280, 800)
        if design is None:
            design = default_design_input()

        self._initial_result: DesignResult | None
        self._initial_failure: DesignFailure | None = None
        try:
            self._initial_result = run_design(design, options)
        except DesignFailure as failure:
            self._initial_result, self._initial_failure = None, failure
        if self._initial_result is not None and self._initial_result.layout is not None:
            self._initial_layout = self._initial_result.layout
        else:
            self._initial_layout = default_layout()

        self.input_panel = InputPanel(design, options, self)
        self.input_panel.calculate_requested.connect(self.calculate)
        self.input_panel.reset_button.clicked.connect(self.calculate)
        self.dock = QDockWidget("设计参数", self)
        self.dock.setObjectName("parameters-dock")
        self.dock.setWidget(self.input_panel)
        self.input_panel.setMaximumWidth(400)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.dock)

        self.results_panel = ResultsPanel(self)
        self.tabs = QTabWidget(self)
        self.tabs.setObjectName("view-tabs")
        self.tabs.addTab(self._build_drawing_page(self._initial_layout), DRAWING_TAB)
        self.tabs.addTab(self.results_panel, RESULTS_TAB)
        self.setCentralWidget(self.tabs)
        self._build_menus()

        self._last_tick_s: float | None = None
        self.timer = QTimer(self)
        self.timer.setInterval(FRAME_INTERVAL_MS)
        self.timer.timeout.connect(self._on_frame)

        self.result: DesignResult | None = None
        self.motion = MeshingMotion(self._initial_layout)
        self._worker: DesignWorker | None = None
        self._pending_run: tuple[GearDesignInput, StrengthOptions | None] | None = None
        if self._initial_result is not None:
            self._set_result(self._initial_result)
        else:
            self.show_failure(self._initial_failure)

    # -- construction -----------------------------------------------------

    def _build_drawing_page(self, layout: MeshingLayout) -> QWidget:
        """Central page with the canvas showing *layout* and the controls."""
        page = QWidget(self)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        self.drawing_error_label = QLabel(page)
        self.drawing_error_label.setObjectName("drawing-error")
        self.drawing_error_label.setProperty("level", "fail")
        self.drawing_error_label.setWordWrap(True)
        self.drawing_error_label.setVisible(False)
        self.canvas = GearDrawingCanvas(layout, parent=page)
        self._layout = layout
        page_layout.addWidget(self.drawing_error_label)
        page_layout.addWidget(self.canvas, stretch=1)
        page_layout.addWidget(self._build_controls(page))
        return page

    def _build_controls(self, parent: QWidget) -> QWidget:
        controls = QWidget(parent)
        row = QHBoxLayout(controls)
        row.setContentsMargins(8, 4, 8, 4)

        self.play_button = QPushButton("播放", controls)
        self.play_button.clicked.connect(self.toggle_animation)
        self.reset_button = QPushButton("复位", controls)
        self.reset_button.clicked.connect(self.reset_animation)

        self.speed_combo = QComboBox(controls)
        for label, factor in SPEED_CHOICES:
            self.speed_combo.addItem(label, factor)
        self.speed_combo.setCurrentIndex([factor for _, factor in SPEED_CHOICES].index(1.0))
        self.speed_combo.currentIndexChanged.connect(self._on_speed_changed)

        row.addWidget(self.play_button)
        row.addWidget(self.reset_button)
        row.addStretch(1)
        row.addWidget(QLabel("速度", controls))
        row.addWidget(self.speed_combo)
        return controls

    def _build_menus(self) -> None:
        """Add the File, Design and View menus."""
        file_menu = self.menuBar().addMenu("文件(&F)")
        self.export_csv_action = file_menu.addAction("导出计算结果 (CSV)…")
        self.export_csv_action.setObjectName("export-csv-action")
        self.export_csv_action.setShortcut(QKeySequence("Ctrl+E"))
        self.export_csv_action.triggered.connect(self.export_csv_dialog)
        self.export_png_action = file_menu.addAction("导出啮合图 (PNG)…")
        self.export_png_action.setObjectName("export-png-action")
        self.export_png_action.setShortcut(QKeySequence("Ctrl+Shift+E"))
        self.export_png_action.triggered.connect(self.export_png_dialog)
        file_menu.addSeparator()
        exit_action = file_menu.addAction("退出(&X)")
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.triggered.connect(self.close)

        design_menu = self.menuBar().addMenu("设计(&D)")
        self.calculate_action = design_menu.addAction("计算(&C)")
        self.calculate_action.setObjectName("calculate-action")
        self.calculate_action.setShortcut(QKeySequence("F5"))
        self.calculate_action.triggered.connect(self.calculate)
        self.reset_action = design_menu.addAction("恢复课程设计默认值(&R)")
        self.reset_action.setShortcut(QKeySequence("Ctrl+R"))
        self.reset_action.triggered.connect(self.reset_to_assignment)

        view_menu = self.menuBar().addMenu("视图(&V)")
        self.parameters_action = view_menu.addAction("参数面板(&P)")
        self.parameters_action.setCheckable(True)
        self.parameters_action.setChecked(True)
        self.parameters_action.setShortcut(QKeySequence("Alt+P"))
        self.parameters_action.toggled.connect(self.dock.setVisible)
        self.dock.visibilityChanged.connect(self.parameters_action.setChecked)
        view_menu.addSeparator()
        self.drawing_action = view_menu.addAction("齿轮啮合演示(&D)")
        self.drawing_action.setCheckable(True)
        self.drawing_action.setShortcut(QKeySequence("Ctrl+1"))
        self.results_action = view_menu.addAction("计算结果(&R)")
        self.results_action.setCheckable(True)
        self.results_action.setShortcut(QKeySequence("Ctrl+2"))
        for index, action in enumerate((self.drawing_action, self.results_action)):
            action.triggered.connect(lambda _checked, i=index: self.tabs.setCurrentIndex(i))
        self.tabs.currentChanged.connect(self._sync_view_actions)

    # -- calculation ------------------------------------------------------

    def calculate(self) -> None:
        """Read the form and calculate the design it describes.

        The run itself takes about a tenth of a second, nearly all of it
        in the tooth profiles of the drawing, so it goes to a worker
        thread.  While a run is in progress a new request replaces the
        waiting one and the result of the run is dropped when it is no
        longer wanted.
        """
        if self.input_panel.invalid_paths():
            return
        self.input_panel.set_run_errors(())
        try:
            design, options = build_design(self.input_panel.values())
        except Exception as exc:  # the model raises ValidationError
            self.show_failure(exc)
            return
        self.calculate_in_background(design, options)

    def calculate_in_background(
        self, design: GearDesignInput, options: StrengthOptions | None = None
    ) -> None:
        """Show the design described by *design* and *options* once it is calculated."""
        self._pending_run = (design, options)
        if self._worker is not None:
            self._show_busy()
            return
        pending, self._pending_run = self._pending_run, None
        self._show_busy()
        worker = DesignWorker(pending[0], pending[1], self)
        worker.done.connect(self._on_run_done)
        worker.finished.connect(self._on_run_finished)
        self._worker = worker
        worker.start()

    @property
    def is_calculating(self) -> bool:
        """Whether a design is being calculated or is waiting for a free worker."""
        return self._worker is not None or self._pending_run is not None

    def _show_busy(self) -> None:
        self.calculate_action.setEnabled(False)
        self.statusBar().showMessage("正在计算…")

    def _on_run_done(self, outcome: object) -> None:
        """Show the *outcome* of the current run unless a newer one is waiting."""
        if self.sender() is self._worker and self._pending_run is None:
            if isinstance(outcome, DesignResult):
                self._set_result(outcome)
            else:
                self.show_failure(outcome)

    def _on_run_finished(self) -> None:
        """Forget the thread that ended and start the run that is waiting, if any."""
        worker = self.sender()
        if worker is self._worker:
            self._worker = None
        worker.deleteLater()
        if self._pending_run is not None:
            self.calculate_in_background(*self._pending_run)
        else:
            self.calculate_action.setEnabled(True)
            self._show_status()

    def reset_to_assignment(self) -> None:
        """Return every parameter to the assignment values and recalculate."""
        self.input_panel.reset()
        self.calculate()

    def show_failure(self, error: Exception) -> None:
        """Mark the fields that caused *error*, or describe it in the results."""
        if isinstance(error, FormValidationError):
            self.input_panel.set_run_errors(error.errors)
            paths = {failed.path for failed in error.errors if failed.path}
        elif isinstance(error, DesignFailure) and error.field_path:
            message = translate_message(error_text(error.error))
            self.input_panel.set_run_errors((FieldError(error.field_path, "", message),))
            paths = {error.field_path}
        else:
            paths = set()
        if paths:
            self.dock.show()
            self.input_panel.setFocus()
            return
        self.result = None
        self._sync_export_actions()
        message = (
            describe_failure(error)
            if isinstance(error, DesignFailure)
            else translate_message(error_text(error))
        )
        self.results_panel.show_failure(message)
        self.show_results()
        self._show_status()

    def _set_result(self, result: DesignResult) -> None:
        """Show *result* in the results, the canvas and the status bar."""
        self.result = result
        self.results_panel.show_result(result)
        if result.layout is None:
            self.drawing_error_label.setText(
                f"无法绘制该齿轮副：{result.drawing_error}"
            )
            self.drawing_error_label.setVisible(True)
        else:
            self.drawing_error_label.setVisible(False)
            if self.canvas.layout is not result.layout:
                self.canvas.set_layout(result.layout)
                self._layout = result.layout
            speed = self.motion.speed
            angle = self.motion.pinion_rotation_rad
            self.motion = MeshingMotion(result.layout, speed=speed)
            self.motion.advance(angle / self.motion.angular_speed_rad_s)
            self._last_tick_s = None
            if self.is_animating or abs(angle) > 1e-12:
                self._render_frame()
        self._sync_export_actions()
        self._show_status()

    # -- export ------------------------------------------------------------

    def _sync_export_actions(self) -> None:
        """Allow the exports that the current result can provide."""
        result = self.result
        self.export_csv_action.setEnabled(result is not None)
        self.export_png_action.setEnabled(result is not None and result.layout is not None)

    @staticmethod
    def _choose_export_path(title: str, file_name: str, file_filter: str) -> Path | None:
        """Ask where to save a file called *file_name*; ``None`` when cancelled."""
        documents = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        )
        path, _ = QFileDialog.getSaveFileName(
            None, title, str(Path(documents) / file_name), file_filter
        )
        if not path:
            return None
        target = Path(path)
        suffix = Path(file_name).suffix
        if target.suffix.lower() != suffix:
            # Qt only appends the filter's suffix when the user leaves it out
            # on some platforms; the export always writes the chosen format.
            target = target.with_name(target.name + suffix)
        return target

    def export_csv_dialog(self) -> None:
        """Write the results of the current design to the file the user chooses."""
        target = self._choose_export_path("导出计算结果", CSV_FILE_NAME, "CSV 文件 (*.csv)")
        if target is not None and self.result is not None:
            result = self.result
            self._export("计算结果", target, lambda: write_results_csv(result, target))

    def export_png_dialog(self) -> None:
        """Write the drawing of the current design to the file the user chooses."""
        target = self._choose_export_path("导出啮合图", PNG_FILE_NAME, "PNG 图像 (*.png)")
        layout = None if self.result is None else self.result.layout
        if target is not None and layout is not None:
            self._export("啮合图", target, lambda: save_drawing(layout, target))

    def _export(self, what: str, target: Path, write: Callable[[], object]) -> None:
        """Run ``write`` and report on the status bar, or in a message box."""
        try:
            write()
        except OSError as error:
            QMessageBox.critical(self, "导出失败", f"无法写入文件：\n{target}\n\n{error}")
            return
        self.statusBar().showMessage(f"已导出{what}：{target}", 10000)

    # -- navigation -------------------------------------------------------

    def show_drawing(self) -> None:
        """Bring the drawing and simulation tab to the front."""
        self.tabs.setCurrentIndex(0)

    def show_results(self, table: str | None = None) -> None:
        """Bring the results tab to the front, at *table* when given."""
        self.tabs.setCurrentIndex(1)
        if table is not None:
            self.results_panel.show_table(table)

    def _sync_view_actions(self, index: int) -> None:
        self.drawing_action.setChecked(index == 0)
        self.results_action.setChecked(index == 1)

    # -- animation --------------------------------------------------------

    @property
    def layout(self) -> MeshingLayout:
        """Layout currently drawn in the canvas."""
        return self._layout

    @property
    def is_animating(self) -> bool:
        """Whether the animation timer is running."""
        return self.timer.isActive()

    def toggle_animation(self) -> None:
        """Start the animation if it is paused, pause it otherwise."""
        if self.is_animating:
            self.pause()
        else:
            self.play()

    def play(self) -> None:
        """Start the animation from the current rotation."""
        if self.is_animating:
            return
        self._last_tick_s = time.perf_counter()
        self.timer.start()
        self.play_button.setText("暂停")

    def pause(self) -> None:
        """Stop the animation and leave the pair where it is."""
        self.timer.stop()
        self._last_tick_s = None
        self.play_button.setText("播放")

    def reset_animation(self) -> None:
        """Stop the animation and return the pinion to its drawing pose."""
        self.pause()
        self.motion.reset()
        self._render_frame()

    def set_speed(self, factor: float) -> None:
        """Run the animation ``factor`` times faster or slower than real time."""
        self.motion.speed = factor
        index = self.speed_combo.findData(factor)
        if index >= 0:
            self.speed_combo.setCurrentIndex(index)

    def _on_speed_changed(self, index: int) -> None:
        self.motion.speed = float(self.speed_combo.itemData(index))

    def _on_frame(self) -> None:
        now = time.perf_counter()
        if self._last_tick_s is None:
            self._last_tick_s = now
            return
        elapsed_s = now - self._last_tick_s
        self._last_tick_s = now
        self.motion.advance(elapsed_s)
        self._render_frame()

    def _render_frame(self) -> None:
        self._layout = self.canvas.set_rotation(self.motion.pinion_rotation_rad)
        self._show_status()

    def _show_status(self) -> None:
        report = self.result.strength if self.result is not None else None
        verdict = ""
        if report is not None:
            verdict = "    疲劳校核通过" if report.satisfied else "    疲劳校核不通过"
        self.statusBar().showMessage(
            f"中心距 a′ = {self._layout.center_distance_mm:.3f} mm"
            f"    小齿轮转角 θ₁ = {self.motion.pinion_rotation_deg:6.1f}°{verdict}"
        )

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt override
        self.pause()
        self._pending_run = None
        if self._worker is not None:
            self._worker.wait()
        super().closeEvent(event)


__all__ = [
    "DRAWING_TAB",
    "FRAME_INTERVAL_MS",
    "RESULTS_TAB",
    "MainWindow",
    "SPEED_CHOICES",
    "default_layout",
]
