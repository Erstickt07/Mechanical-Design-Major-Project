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
        #: ``(x_limits, y_limits)`` of the complete drawing.
        self._home_limits: tuple[tuple[float, float], tuple[float, float]] | None = None
        self.mpl_connect("scroll_event", self._on_scroll)
        if layout is not None:
            self.set_layout(layout)

    #: View range change of one zoom step; the wheel turns one step per notch.
    ZOOM_STEP = 1.25
    #: Smallest view range, as a fraction of the complete drawing.
    MIN_VIEW_FRACTION = 1.0e-4
    #: Largest view range, as a multiple of the complete drawing.
    MAX_VIEW_SCALE = 50.0

    @property
    def layout(self) -> MeshingLayout | None:
        """Layout currently shown, or ``None`` for an empty canvas."""
        return self._layout

    @property
    def is_zoomed(self) -> bool:
        """Whether the view differs from the complete drawing."""
        if self._layout is None or self._home_limits is None:
            return False
        axes = self.figure.axes[0]
        return not (
            _close(axes.get_xlim(), self._home_limits[0])
            and _close(axes.get_ylim(), self._home_limits[1])
        )

    def zoom(self, factor: float, center: tuple[float, float] | None = None) -> None:
        """Scale the view by *factor* and queue a repaint.

        A factor below one enlarges.  The view stays centred on *center* (data
        coordinates) when given, otherwise on its own centre.  A zoom that
        would exceed :attr:`MIN_VIEW_FRACTION` or :attr:`MAX_VIEW_SCALE` is
        ignored, so the drawing cannot be lost.
        """
        if self._layout is None or self._home_limits is None:
            raise ValidationError("layout", "the canvas has no layout to zoom")
        factor = finite_number("factor", factor)
        if factor <= 0.0:
            raise ValidationError("factor", "must be positive")
        axes = self.figure.axes[0]
        (home_x0, home_x1), (home_y0, home_y1) = self._home_limits
        x0, x1 = axes.get_xlim()
        y0, y1 = axes.get_ylim()
        width = (x1 - x0) * factor
        height = (y1 - y0) * factor
        home_width = home_x1 - home_x0
        if not (
            home_width * self.MIN_VIEW_FRACTION <= width <= home_width * self.MAX_VIEW_SCALE
        ):
            return
        center_x = (x0 + x1) / 2.0 if center is None else center[0]
        center_y = (y0 + y1) / 2.0 if center is None else center[1]
        axes.set_xlim(center_x - width / 2.0, center_x + width / 2.0)
        axes.set_ylim(center_y - height / 2.0, center_y + height / 2.0)
        self.draw_idle()

    def reset_view(self) -> None:
        """Show the complete drawing again."""
        if self._home_limits is None:
            return
        axes = self.figure.axes[0]
        axes.set_xlim(*self._home_limits[0])
        axes.set_ylim(*self._home_limits[1])
        self.draw_idle()

    def _on_scroll(self, event: object) -> None:
        """Zoom one step per wheel notch, about the pointer.

        *event* is a matplotlib ``scroll_event``; only its ``step``, ``xdata``
        and ``ydata`` attributes are read.
        """
        step = getattr(event, "step", 0)
        xdata = getattr(event, "xdata", None)
        ydata = getattr(event, "ydata", None)
        if not step or xdata is None or ydata is None:
            return
        # Scrolling up (a positive step, as for a wheel notch away from the
        # user) enlarges the drawing.
        factor = 1.0 / self.ZOOM_STEP if step > 0 else self.ZOOM_STEP
        self.zoom(factor, (xdata, ydata))

    def set_layout(self, layout: MeshingLayout) -> None:
        """Show *layout* and queue a repaint."""
        if not isinstance(layout, MeshingLayout):
            raise ValidationError(
                "layout",
                f"must be a MeshingLayout; got {type(layout).__name__}",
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
            raise ValidationError("layout", "the canvas has no layout to rotate")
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
        self._home_limits = None
        if self._layout is None:
            return
        axes = self.figure.add_subplot(111)
        draw_gear_pair(axes, self._layout, self._options)
        # A new drawing starts with its complete view.
        self._home_limits = (axes.get_xlim(), axes.get_ylim())
        self.draw_idle()


def _close(actual: tuple[float, ...], expected: tuple[float, ...]) -> bool:
    return all(abs(a - b) <= 1e-9 * max(1.0, abs(b)) for a, b in zip(actual, expected))


__all__ = ["GearDrawingCanvas"]
