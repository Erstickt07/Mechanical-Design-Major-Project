"""Unit tests for the Qt canvas embedding of the drawing."""

from __future__ import annotations

import math

import numpy as np
import pytest

pytest.importorskip("PySide6")

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg  # noqa: E402
from matplotlib.patches import Circle, Polygon  # noqa: E402
from PySide6.QtWidgets import QWidget  # noqa: E402

from src.core import gear_pair_geometry  # noqa: E402
from src.data import DEFAULT_GEAR_PAIR, ValidationError  # noqa: E402
from src.viz.canvas import GearDrawingCanvas  # noqa: E402
from src.viz.placement import meshing_layout  # noqa: E402

ASSIGNMENT_PAIR = gear_pair_geometry(DEFAULT_GEAR_PAIR)


@pytest.fixture(scope="module")
def layout():
    return meshing_layout(ASSIGNMENT_PAIR)


def _polygons(canvas: GearDrawingCanvas) -> list[Polygon]:
    return [p for p in canvas.figure.axes[0].patches if isinstance(p, Polygon)]


def _circles(canvas: GearDrawingCanvas) -> list[Circle]:
    return [p for p in canvas.figure.axes[0].patches if type(p) is Circle]


def test_canvas_is_a_qt_widget(qt_app, layout) -> None:
    canvas = GearDrawingCanvas(layout)
    assert isinstance(canvas, FigureCanvasQTAgg)
    assert canvas.layout is layout
    assert canvas.figure is not None
    assert len(canvas.figure.axes) == 1
    assert canvas.minimumWidth() == 520
    assert canvas.minimumHeight() == 400


def test_canvas_starts_empty(qt_app) -> None:
    canvas = GearDrawingCanvas()
    assert canvas.layout is None
    assert canvas.figure.axes == []


def test_set_layout_draws_and_shows(qt_app, layout) -> None:
    canvas = GearDrawingCanvas()
    canvas.set_layout(layout)

    assert canvas.layout is layout
    assert len(canvas.figure.axes) == 1
    assert len(_polygons(canvas)) == 2

    canvas.resize(640, 480)
    canvas.show()
    qt_app.processEvents()
    assert canvas.isVisible()
    assert (canvas.width(), canvas.height()) == (640, 480)
    canvas.close()


def test_set_layout_replaces_the_previous_geometry(qt_app, layout) -> None:
    canvas = GearDrawingCanvas(layout)
    rotated = meshing_layout(ASSIGNMENT_PAIR, pinion_rotation_rad=0.25)
    canvas.set_layout(rotated)

    assert canvas.layout is rotated
    assert len(canvas.figure.axes) == 1
    polygons = _polygons(canvas)
    assert len(polygons) == 2
    assert np.allclose(polygons[0].get_xy()[:-1], rotated.pinion.points_mm)
    assert np.allclose(polygons[1].get_xy()[:-1], rotated.wheel.points_mm)


def test_canvas_can_have_a_parent_widget(qt_app, layout) -> None:
    parent = QWidget()
    canvas = GearDrawingCanvas(layout, parent=parent)
    assert canvas.parent() is parent


def test_set_rotation_updates_the_outlines(qt_app, layout) -> None:
    canvas = GearDrawingCanvas(layout)
    circles = _circles(canvas)

    rotated = canvas.set_rotation(0.5)

    assert canvas.layout is rotated
    assert rotated.pinion_rotation_rad == pytest.approx(0.5)
    assert rotated.wheel.rotation_rad == pytest.approx(
        layout.wheel_phase_rad - 0.5 * 34 / 109
    )
    polygons = _polygons(canvas)
    assert np.allclose(polygons[0].get_xy()[:-1], rotated.pinion.points_mm)
    assert np.allclose(polygons[1].get_xy()[:-1], rotated.wheel.points_mm)
    assert len(canvas.figure.axes) == 1
    assert _circles(canvas) == circles


def test_set_rotation_requires_a_layout(qt_app) -> None:
    canvas = GearDrawingCanvas()
    with pytest.raises(ValidationError, match="layout"):
        canvas.set_rotation(0.1)


def test_set_rotation_rejects_non_finite_angles(qt_app, layout) -> None:
    canvas = GearDrawingCanvas(layout)
    with pytest.raises(ValidationError, match="angle_rad"):
        canvas.set_rotation(math.inf)


def test_set_layout_rejects_non_layout(qt_app) -> None:
    canvas = GearDrawingCanvas()
    with pytest.raises(ValidationError, match="layout"):
        canvas.set_layout(object())  # type: ignore[arg-type]


def _limits(canvas: GearDrawingCanvas) -> tuple[float, float, float, float]:
    x0, x1 = canvas.figure.axes[0].get_xlim()
    y0, y1 = canvas.figure.axes[0].get_ylim()
    return x0, x1, y0, y1


def test_zoom_scales_the_view_and_reset_restores_it(qt_app, layout) -> None:
    canvas = GearDrawingCanvas(layout)
    home = _limits(canvas)
    assert not canvas.is_zoomed

    canvas.zoom(0.5)
    x0, x1, y0, y1 = _limits(canvas)
    assert x1 - x0 == pytest.approx((home[1] - home[0]) / 2)
    assert y1 - y0 == pytest.approx((home[3] - home[2]) / 2)
    # Without a centre the view keeps its own centre.
    assert (x0 + x1) / 2 == pytest.approx((home[0] + home[1]) / 2)
    assert (y0 + y1) / 2 == pytest.approx((home[2] + home[3]) / 2)
    assert canvas.is_zoomed

    canvas.zoom(GearDrawingCanvas.ZOOM_STEP, (x1, y1))
    nx0, nx1, _, _ = _limits(canvas)
    assert (nx1 - nx0) > (x1 - x0)
    assert (nx0 + nx1) / 2 > (x0 + x1) / 2

    canvas.reset_view()
    assert _limits(canvas) == pytest.approx(home)
    assert not canvas.is_zoomed


def test_zoom_keeps_the_view_while_the_gear_turns(qt_app, layout) -> None:
    canvas = GearDrawingCanvas(layout)
    canvas.zoom(0.25, (0.0, 0.0))
    zoomed = _limits(canvas)
    canvas.set_rotation(0.5)
    assert _limits(canvas) == pytest.approx(zoomed)
    # A new drawing starts from its complete view.
    canvas.set_layout(meshing_layout(ASSIGNMENT_PAIR, pinion_rotation_rad=0.5))
    assert not canvas.is_zoomed


def test_wheel_event_zooms_one_step_about_the_pointer(qt_app, layout) -> None:
    canvas = GearDrawingCanvas(layout)
    canvas.resize(640, 480)
    canvas.show()
    qt_app.processEvents()
    home = _limits(canvas)
    centre = ((home[0] + home[1]) / 2, (home[2] + home[3]) / 2)

    canvas._on_scroll(_ScrollEvent(canvas, centre, step=1.0))
    x0, x1, y0, y1 = _limits(canvas)
    assert x1 - x0 == pytest.approx((home[1] - home[0]) / GearDrawingCanvas.ZOOM_STEP)
    # The point under the pointer stays fixed.
    assert (x0 + x1) / 2 == pytest.approx(centre[0])
    assert (y0 + y1) / 2 == pytest.approx(centre[1])

    canvas._on_scroll(_ScrollEvent(canvas, centre, step=-1.0))
    assert _limits(canvas) == pytest.approx(home)
    canvas.close()


def test_zoom_is_bounded_and_needs_a_layout(qt_app, layout) -> None:
    canvas = GearDrawingCanvas(layout)
    home = _limits(canvas)
    for _ in range(200):
        canvas.zoom(0.1)
    small = _limits(canvas)
    assert small[1] - small[0] >= (home[1] - home[0]) * GearDrawingCanvas.MIN_VIEW_FRACTION
    for _ in range(50):
        canvas.zoom(10.0)
    wide = _limits(canvas)
    assert wide[1] - wide[0] <= (home[1] - home[0]) * GearDrawingCanvas.MAX_VIEW_SCALE
    canvas.reset_view()
    for factor in (-1.0, 0.0, math.nan, math.inf):
        with pytest.raises(ValidationError, match="factor"):
            canvas.zoom(factor)
    assert _limits(canvas) == pytest.approx(home)

    empty = GearDrawingCanvas()
    with pytest.raises(ValidationError, match="layout"):
        empty.zoom(0.5)
    empty.reset_view()
    assert not empty.is_zoomed


class _ScrollEvent:
    """Stand-in for a matplotlib scroll event with the attributes used."""

    def __init__(self, canvas, xy, step: float) -> None:
        self.xdata, self.ydata = xy
        self.step = step
