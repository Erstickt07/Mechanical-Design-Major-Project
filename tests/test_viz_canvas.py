"""Unit tests for the Qt canvas embedding of the drawing."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("PySide6")

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from src.core import gear_pair_geometry  # noqa: E402
from src.data import DEFAULT_GEAR_PAIR, ValidationError  # noqa: E402
from src.viz.canvas import GearDrawingCanvas  # noqa: E402
from src.viz.placement import meshing_layout  # noqa: E402

ASSIGNMENT_PAIR = gear_pair_geometry(DEFAULT_GEAR_PAIR)


@pytest.fixture(scope="module")
def qapp():
    application = QApplication.instance() or QApplication([])
    yield application


@pytest.fixture(scope="module")
def layout():
    return meshing_layout(ASSIGNMENT_PAIR)


def _polygons(canvas: GearDrawingCanvas) -> list[Polygon]:
    return [p for p in canvas.figure.axes[0].patches if isinstance(p, Polygon)]


def test_canvas_is_a_qt_widget(qapp, layout) -> None:
    canvas = GearDrawingCanvas(layout)
    assert isinstance(canvas, FigureCanvasQTAgg)
    assert canvas.layout is layout
    assert canvas.figure is not None
    assert len(canvas.figure.axes) == 1
    assert canvas.minimumWidth() == 520
    assert canvas.minimumHeight() == 400


def test_canvas_starts_empty(qapp) -> None:
    canvas = GearDrawingCanvas()
    assert canvas.layout is None
    assert canvas.figure.axes == []


def test_set_layout_draws_and_shows(qapp, layout) -> None:
    canvas = GearDrawingCanvas()
    canvas.set_layout(layout)

    assert canvas.layout is layout
    assert len(canvas.figure.axes) == 1
    assert len(_polygons(canvas)) == 2

    canvas.resize(640, 480)
    canvas.show()
    qapp.processEvents()
    assert canvas.isVisible()
    assert (canvas.width(), canvas.height()) == (640, 480)
    canvas.close()


def test_set_layout_replaces_the_previous_geometry(qapp, layout) -> None:
    canvas = GearDrawingCanvas(layout)
    rotated = meshing_layout(ASSIGNMENT_PAIR, pinion_rotation_rad=0.25)
    canvas.set_layout(rotated)

    assert canvas.layout is rotated
    assert len(canvas.figure.axes) == 1
    polygons = _polygons(canvas)
    assert len(polygons) == 2
    assert np.allclose(polygons[0].get_xy()[:-1], rotated.pinion.points_mm)
    assert np.allclose(polygons[1].get_xy()[:-1], rotated.wheel.points_mm)


def test_canvas_can_have_a_parent_widget(qapp, layout) -> None:
    parent = QWidget()
    canvas = GearDrawingCanvas(layout, parent=parent)
    assert canvas.parent() is parent


def test_set_layout_rejects_non_layout(qapp) -> None:
    canvas = GearDrawingCanvas()
    with pytest.raises(ValidationError, match="layout"):
        canvas.set_layout(object())  # type: ignore[arg-type]
