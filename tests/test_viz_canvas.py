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


def test_main_view_omits_names_and_circles_after_rotation(qt_app, layout) -> None:
    canvas = GearDrawingCanvas(layout)
    assert _circles(canvas) == []

    canvas.set_rotation(0.5)

    texts = [text.get_text() for text in canvas.figure.axes[0].texts]
    assert not any("小齿轮" in text or "大齿轮" in text for text in texts)
    assert _circles(canvas) == []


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
