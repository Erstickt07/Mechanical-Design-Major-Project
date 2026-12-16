"""Qt canvas embedding the mesh drawing for the application window."""

from __future__ import annotations

import os

# Matplotlib's Qt backend prefers PyQt6 when both bindings are installed, and
# mixing two bindings in one process crashes.  The application is built on
# PySide6, so select it before the backend module is imported.
os.environ["QT_API"] = "pyside6"

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from PySide6.QtWidgets import QWidget  # noqa: E402

from src.data.errors import ValidationError  # noqa: E402
from src.data.validation import finite_number  # noqa: E402
from src.viz.drawing import (  # noqa: E402
    DEFAULT_DRAWING_OPTIONS,
    DrawingOptions,
    draw_gear_pair,
    update_gear_pair,
)
from src.viz.placement import MeshingLayout, meshing_layout  # noqa: E402


class GearDrawingCanvas(FigureCanvasQTAgg):
    """Qt widget showing one meshing layout.

    The canvas never recalculates the gear geometry: it only redraws the layout
    it is given.  Repaints are requested with :meth:`draw_idle`, so a redraw
    cannot block the Qt event loop.
    """

    def __init__(
        self,
        layout: MeshingLayout | None = None,
        options: DrawingOptions = DEFAULT_DRAWING_OPTIONS,
        parent: QWidget | None = None,
    ) -> None:
        figure = Figure(
            figsize=options.figure_size_inches,
            dpi=options.dpi,
            layout="constrained",
        )
        super().__init__(figure)
        self.setParent(parent)
        self.setMinimumSize(520, 400)
        self._options = options
        self._layout: MeshingLayout | None = None
        if layout is not None:
            self.set_layout(layout)

    @property
    def layout(self) -> MeshingLayout | None:
        """Layout currently shown, or ``None`` for an empty canvas."""
        return self._layout

    def set_layout(self, layout: MeshingLayout) -> None:
        """Show *layout* and queue a repaint."""
        if not isinstance(layout, MeshingLayout):
            raise ValidationError(
                "layout",
                "wrong_type",
                {"expected": "MeshingLayout", "actual": type(layout).__name__},
            )
        self._layout = layout
        self._redraw()

    def set_rotation(self, angle_rad: float) -> MeshingLayout:
        """Turn the pinion to *angle_rad* and update the two outlines.

        The wheel follows from the meshing phase, so this is one frame of the
        animation: no artist is recreated and the geometry is not recomputed.
        Returns the layout that is now displayed.
        """
        if self._layout is None:
            raise ValidationError("layout", "canvas_no_layout")
        angle = finite_number("angle_rad", angle_rad)
        layout = meshing_layout(
            self._layout.pair,
            profiles=(self._layout.pinion.profile, self._layout.wheel.profile),
            pinion_rotation_rad=angle,
        )
        update_gear_pair(self.figure.axes[0], layout)
        self._layout = layout
        self.draw_idle()
        return layout

    def _redraw(self) -> None:
        self.figure.clear()
        if self._layout is None:
            return
        axes = self.figure.add_subplot(111)
        draw_gear_pair(axes, self._layout, self._options)
        self.draw_idle()


__all__ = ["GearDrawingCanvas"]
