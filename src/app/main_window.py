"""Application shell that hosts the gear-pair drawing and its animation."""

from __future__ import annotations

import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core import gear_pair_geometry
from src.data import DEFAULT_GEAR_PAIR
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


def default_layout() -> MeshingLayout:
    """Build the layout of the design assignment pair."""
    return meshing_layout(gear_pair_geometry(DEFAULT_GEAR_PAIR))


class MainWindow(QMainWindow):
    """Window with the gear-pair canvas and the animation controls."""

    def __init__(
        self,
        layout: MeshingLayout | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Spur Gear Pair")
        self.resize(1100, 720)

        self._layout = layout or default_layout()
        self.canvas = GearDrawingCanvas(self._layout, parent=self)
        self.motion = MeshingMotion(self._layout)

        central = QWidget(self)
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)
        central_layout.addWidget(self.canvas, stretch=1)
        central_layout.addWidget(self._build_controls(central))
        self.setCentralWidget(central)

        self._last_tick_s: float | None = None
        self.timer = QTimer(self)
        self.timer.setInterval(FRAME_INTERVAL_MS)
        self.timer.timeout.connect(self._on_frame)

        self._show_status()

    @property
    def layout(self) -> MeshingLayout:
        """Layout currently drawn in the canvas."""
        return self._layout

    @property
    def is_animating(self) -> bool:
        """Whether the animation timer is running."""
        return self.timer.isActive()

    def _build_controls(self, parent: QWidget) -> QWidget:
        controls = QWidget(parent)
        row = QHBoxLayout(controls)
        row.setContentsMargins(8, 4, 8, 4)

        self.play_button = QPushButton("Play", controls)
        self.play_button.clicked.connect(self.toggle_animation)
        self.reset_button = QPushButton("Reset", controls)
        self.reset_button.clicked.connect(self.reset_animation)

        self.speed_combo = QComboBox(controls)
        for label, factor in SPEED_CHOICES:
            self.speed_combo.addItem(label, factor)
        self.speed_combo.setCurrentIndex(
            [factor for _, factor in SPEED_CHOICES].index(1.0)
        )
        self.speed_combo.currentIndexChanged.connect(self._on_speed_changed)

        row.addWidget(self.play_button)
        row.addWidget(self.reset_button)
        row.addStretch(1)
        row.addWidget(QLabel("Speed", controls))
        row.addWidget(self.speed_combo)
        return controls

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
        self.play_button.setText("Pause")

    def pause(self) -> None:
        """Stop the animation and leave the pair where it is."""
        self.timer.stop()
        self._last_tick_s = None
        self.play_button.setText("Play")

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
        self.statusBar().showMessage(
            f"Centre distance a′ = {self._layout.center_distance_mm:.3f} mm"
            f"    Pinion rotation θ₁ = {self.motion.pinion_rotation_deg:6.1f}°"
        )

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt override
        self.pause()
        super().closeEvent(event)


__all__ = ["FRAME_INTERVAL_MS", "MainWindow", "SPEED_CHOICES", "default_layout"]
