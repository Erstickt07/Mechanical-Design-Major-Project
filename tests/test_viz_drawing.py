"""Unit tests for the Matplotlib drawing of a meshing gear pair."""

from __future__ import annotations

import io
import math

import numpy as np
import pytest
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Polygon

from src.core import gear_pair_geometry
from src.data import DEFAULT_GEAR_PAIR, ValidationError
from src.viz.drawing import (
    DrawingOptions,
    draw_gear_pair,
    gear_pair_figure,
    update_gear_pair,
)
from src.viz.placement import meshing_layout

ASSIGNMENT_PAIR = gear_pair_geometry(DEFAULT_GEAR_PAIR)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@pytest.fixture(scope="module")
def layout():
    return meshing_layout(ASSIGNMENT_PAIR)


@pytest.fixture()
def drawn(layout):
    figure = Figure(figsize=(10.0, 7.0), dpi=100)
    axes = figure.add_subplot(111)
    draw_gear_pair(axes, layout)
    return figure, axes


def _circles(axes) -> list[Circle]:
    return [patch for patch in axes.patches if type(patch) is Circle]


def _polygons(axes) -> list[Polygon]:
    return [patch for patch in axes.patches if isinstance(patch, Polygon)]


def _circle_radii(axes, center: tuple[float, float]) -> set[float]:
    return {
        circle.radius
        for circle in _circles(axes)
        if math.dist(circle.center, center) < 1e-9
    }


def _inset(axes):
    assert len(axes.child_axes) == 1
    return axes.child_axes[0]


# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------


def test_axes_are_equal_aspect_and_frameless(drawn) -> None:
    _, axes = drawn
    assert axes.get_aspect() == 1.0
    assert axes.axison is False
    assert axes.get_title().startswith("直齿轮副")


def test_profiles_are_the_layout_points(drawn, layout) -> None:
    _, axes = drawn
    polygons = _polygons(axes)
    assert len(polygons) == 2
    for polygon, placement in zip(polygons, (layout.pinion, layout.wheel), strict=True):
        vertices = polygon.get_xy()
        assert vertices.shape == (len(placement.points_mm) + 1, 2)
        assert np.allclose(vertices[:-1], placement.points_mm, atol=1e-12)
        assert np.allclose(vertices[-1], placement.points_mm[0], atol=1e-12)


def test_default_main_view_has_no_construction_circles(drawn) -> None:
    _, axes = drawn
    assert _circles(axes) == []


def test_mesh_zoom_shows_all_reference_circles_only_in_the_inset(drawn, layout) -> None:
    _, axes = drawn
    inset = _inset(axes)

    assert inset.get_title().startswith("节点 P 局部放大")
    assert _circles(axes) == []
    assert len(_circles(inset)) == 10
    assert len(_polygons(inset)) == 2
    for placement in (layout.pinion, layout.wheel):
        geometry = placement.geometry
        expected = [
            geometry.tip_diameter_mm / 2.0,
            geometry.root_diameter_mm / 2.0,
            geometry.reference_diameter_mm / 2.0,
            geometry.base_diameter_mm / 2.0,
            geometry.working_pitch_diameter_mm / 2.0,
        ]
        assert sorted(_circle_radii(inset, placement.center_mm)) == pytest.approx(
            sorted(expected),
            abs=1e-9,
        )

    markers = [line for line in inset.lines if line.get_marker() == "o"]
    assert len(markers) == 1
    assert np.allclose(markers[0].get_xdata(), [layout.pitch_point_mm[0]])
    assert np.allclose(markers[0].get_ydata(), [layout.pitch_point_mm[1]])
    assert "P" in [text.get_text() for text in inset.texts]
    assert inset.get_legend() is not None
    assert len(inset.get_legend().get_texts()) == 5


def test_mesh_zoom_inset_does_not_cover_the_wheel_or_legend(drawn, layout) -> None:
    figure, axes = drawn
    figure.canvas.draw()
    inset = _inset(axes)
    inset_box = inset.get_window_extent()
    wheel_top = axes.transData.transform(
        (layout.wheel.center_mm[0], layout.wheel.tip_radius_mm)
    )[1]
    assert inset_box.y0 > wheel_top

    legend = axes.get_legend()
    assert legend is not None
    assert inset_box.x1 < legend.get_window_extent().x0


def test_mesh_zoom_can_be_disabled(drawn) -> None:
    _, axes = drawn
    figure = Figure(figsize=(10.0, 7.0), dpi=100)
    plain = figure.add_subplot(111)
    draw_gear_pair(plain, meshing_layout(ASSIGNMENT_PAIR), DrawingOptions(show_mesh_zoom=False))
    assert plain.child_axes == []
    assert plain.get_ylim()[1] < axes.get_ylim()[1]


def test_update_gear_pair_refreshes_the_inset_too(drawn) -> None:
    _, axes = drawn
    inset = _inset(axes)
    rotated = meshing_layout(ASSIGNMENT_PAIR, pinion_rotation_rad=0.4)
    update_gear_pair(axes, rotated)
    outlines = {patch.get_gid(): patch for patch in _polygons(inset)}
    assert np.allclose(outlines["pinion-profile-inset"].get_xy()[:-1], rotated.pinion.points_mm)
    assert np.allclose(outlines["wheel-profile-inset"].get_xy()[:-1], rotated.wheel.points_mm)


def test_circle_radii_come_from_the_geometry_in_a_detail_view(layout) -> None:
    options = DrawingOptions(
        show_tip_circles=True,
        show_root_circles=True,
        show_reference_circles=True,
        show_base_circles=True,
        show_working_circles=True,
    )
    figure = Figure(figsize=(10.0, 7.0), dpi=100)
    axes = figure.add_subplot(111)
    draw_gear_pair(axes, layout, options)

    assert len(_circles(axes)) == 10
    for placement in (layout.pinion, layout.wheel):
        geometry = placement.geometry
        expected = [
            geometry.tip_diameter_mm / 2.0,
            geometry.root_diameter_mm / 2.0,
            geometry.reference_diameter_mm / 2.0,
            geometry.base_diameter_mm / 2.0,
            geometry.working_pitch_diameter_mm / 2.0,
        ]
        actual = sorted(_circle_radii(axes, placement.center_mm))
        assert actual == pytest.approx(sorted(expected), abs=1e-9)


def test_center_distance_is_dimensioned(drawn, layout) -> None:
    _, axes = drawn
    texts = [text.get_text() for text in axes.texts]
    distance = f"{layout.center_distance_mm:.3f}"
    assert any("a′ =" in text and distance in text for text in texts)
    parameter_labels = [text for text in texts if text.startswith("$z")]
    assert len(parameter_labels) == 2
    assert all("\n$x" in text for text in parameter_labels)


def test_gear_names_are_not_drawn(drawn) -> None:
    _, axes = drawn
    texts = [text.get_text() for text in axes.texts]
    assert not any("小齿轮" in text or "大齿轮" in text for text in texts)


def test_the_required_annotations_remain(drawn) -> None:
    _, axes = drawn
    texts = [text.get_text() for text in axes.texts]
    assert {"$O_1$", "$O_2$", "P"} <= set(texts)
    assert any("a′ =" in text for text in texts)


def test_chinese_labels_use_an_installed_chinese_font(drawn) -> None:
    from matplotlib import font_manager, rcParams, rcParamsDefault

    from src.viz.drawing import CHINESE_FONTS

    families = list(rcParams["font.sans-serif"])
    # An installed Chinese font comes first; the default fonts keep their
    # order behind it and catch every glyph the first one lacks.
    default = list(rcParamsDefault["font.sans-serif"])
    chinese = [name for name in families if name not in default]
    assert families[: len(chinese)] == chinese
    assert all(name in CHINESE_FONTS for name in chinese)
    assert [name for name in families if name in default] == default
    if not chinese:
        pytest.skip("no Chinese font is installed on this machine")
    path = font_manager.findfont(font_manager.FontProperties(family=families[:1]))
    glyphs = font_manager.get_font(path)
    assert all(glyphs.get_char_index(ord(char)) for char in "直齿轮副齿顶根分度基节节点小大中心距")


def test_no_subscript_characters_that_chinese_fonts_lack(drawn) -> None:
    # Matplotlib does not fall back to another font for a missing glyph and
    # the Chinese fonts have no subscript digits: they would be empty boxes.
    _, axes = drawn
    texts = [text.get_text() for text in axes.texts] + [axes.get_title()]
    legend = axes.get_legend()
    if legend is not None:
        texts += [text.get_text() for text in legend.get_texts()]
    for text in texts:
        assert not any("\u2070" <= char <= "\u209f" for char in text), text


def test_pitch_point_is_marked(drawn, layout) -> None:
    _, axes = drawn
    markers = [line for line in axes.lines if line.get_marker() == "o"]
    assert len(markers) == 1
    assert np.allclose(markers[0].get_xdata(), [layout.pitch_point_mm[0]])
    assert np.allclose(markers[0].get_ydata(), [layout.pitch_point_mm[1]])
    assert "P" in [text.get_text() for text in axes.texts]


def test_default_legend_only_lists_the_pitch_point(drawn) -> None:
    _, axes = drawn
    legend = axes.get_legend()
    assert legend is not None
    assert [text.get_text() for text in legend.get_texts()] == ["节点 $P$"]


def test_legend_lists_only_the_enabled_circle_families(layout) -> None:
    options = DrawingOptions(
        show_tip_circles=True,
        show_root_circles=True,
        show_reference_circles=True,
        show_base_circles=False,
        show_working_circles=True,
    )
    figure = Figure(figsize=(10.0, 7.0), dpi=100)
    axes = figure.add_subplot(111)
    draw_gear_pair(axes, layout, options)

    legend = axes.get_legend()
    assert legend is not None
    labels = [text.get_text() for text in legend.get_texts()]
    assert len(labels) == 5
    assert labels[-1] == "节点 $P$"
    for fragment in ("齿顶圆", "齿根圆", "分度圆", "节圆"):
        assert any(fragment in label for label in labels)
    assert not any("基圆" in label for label in labels)


def test_all_profile_points_are_inside_the_view(drawn, layout) -> None:
    _, axes = drawn
    x_low, x_high = axes.get_xlim()
    y_low, y_high = axes.get_ylim()
    for placement in (layout.pinion, layout.wheel):
        points = placement.points_mm
        assert points[:, 0].min() > x_low
        assert points[:, 0].max() < x_high
        assert points[:, 1].min() > y_low
        assert points[:, 1].max() < y_high


def test_update_gear_pair_moves_the_outlines_only(drawn) -> None:
    _, axes = drawn
    circles = _circles(axes)
    texts = list(axes.texts)

    rotated = meshing_layout(ASSIGNMENT_PAIR, pinion_rotation_rad=0.4)
    update_gear_pair(axes, rotated)

    polygons = _polygons(axes)
    assert np.allclose(polygons[0].get_xy()[:-1], rotated.pinion.points_mm)
    assert np.allclose(polygons[1].get_xy()[:-1], rotated.wheel.points_mm)
    assert _circles(axes) == circles
    assert list(axes.texts) == texts


def test_update_gear_pair_requires_a_drawn_pair() -> None:
    figure = Figure()
    axes = figure.add_subplot(111)
    with pytest.raises(ValueError, match="missing"):
        update_gear_pair(axes, meshing_layout(ASSIGNMENT_PAIR))


def test_update_gear_pair_rejects_non_layout(drawn) -> None:
    _, axes = drawn
    with pytest.raises(ValidationError, match="layout"):
        update_gear_pair(axes, object())  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Options
# ---------------------------------------------------------------------------


def test_can_hide_layers(layout) -> None:
    options = DrawingOptions(
        show_tip_circles=True,
        show_root_circles=True,
        show_reference_circles=True,
        show_base_circles=False,
        show_working_circles=True,
        show_mesh_point=False,
        show_center_distance=False,
        show_legend=False,
        title="Custom title",
    )
    figure = Figure(figsize=(8.0, 6.0), dpi=80)
    axes = figure.add_subplot(111)
    draw_gear_pair(axes, layout, options)

    assert len(_circles(axes)) == 8
    assert not [line for line in axes.lines if line.get_marker() == "o"]
    assert axes.get_legend() is None
    assert not any("a′ =" in text.get_text() for text in axes.texts)
    assert axes.get_title() == "Custom title"


def test_default_options_are_used_when_omitted(layout) -> None:
    figure = Figure(figsize=(10.0, 7.0), dpi=100)
    draw_gear_pair(figure.add_subplot(111), layout)
    assert _circles(figure.axes[0]) == []


# ---------------------------------------------------------------------------
# Figure and export
# ---------------------------------------------------------------------------


def test_figure_size_and_rendering(layout) -> None:
    figure = gear_pair_figure(layout)
    assert figure.get_size_inches() == pytest.approx((10.0, 7.0))
    assert len(figure.axes) == 1

    buffer = io.BytesIO()
    figure.savefig(buffer, dpi=100, format="png")
    data = buffer.getvalue()
    assert data.startswith(PNG_SIGNATURE)
    assert len(data) > 10_000


def test_rejects_non_layout() -> None:
    figure = Figure()
    with pytest.raises(ValidationError, match="layout"):
        draw_gear_pair(figure.add_subplot(111), object())  # type: ignore[arg-type]
