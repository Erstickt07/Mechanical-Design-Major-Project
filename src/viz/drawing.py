"""Matplotlib rendering of a meshing spur gear pair.

The renderer consumes a :class:`~src.viz.placement.MeshingLayout` and never
recomputes the geometry: the outlines are the sampled profiles, and every
circle radius and the centre distance come from the geometry objects.  That
keeps the drawing and the strength calculations on one set of numbers.

The figure is built without ``pyplot`` so it can be embedded in a Qt canvas,
saved from a headless process or rendered in a test without touching a global
figure manager.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from matplotlib import rcParams
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.font_manager import fontManager
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Polygon

from src.data.errors import ValidationError
from src.viz.placement import GearPlacement, MeshingLayout

#: Fonts with Chinese glyphs, tried in order; the first installed one is put
#: before the default fonts, so a character it lacks still falls back.
CHINESE_FONTS: tuple[str, ...] = (
    "Microsoft YaHei",
    "SimHei",
    "PingFang SC",
    "Noto Sans CJK SC",
    "Source Han Sans SC",
)
_FONT_READY = False

#: Colours follow a simple engineering-drawing convention: the part outline is
#: dark, construction circles are lighter and each circle family keeps its own
#: colour so the legend can be read at a glance.
_OUTLINE_COLOR = "#0f172a"
_FACE_COLOR = "#e2e8f0"
_TIP_COLOR = "#0f172a"
_ROOT_COLOR = "#64748b"
_REFERENCE_COLOR = "#1d4ed8"
_BASE_COLOR = "#b45309"
_WORKING_COLOR = "#0f766e"
_DIMENSION_COLOR = "#111827"
_MESH_COLOR = "#dc2626"
_TEXT_COLOR = "#334155"

_TIP_STYLE = {"linestyle": "-", "linewidth": 1.4}
_ROOT_STYLE = {"linestyle": "-", "linewidth": 0.8}
_REFERENCE_STYLE = {"linestyle": "-.", "linewidth": 0.9}
_BASE_STYLE = {"linestyle": "--", "linewidth": 0.9}
_WORKING_STYLE = {"linestyle": (0, (5, 2)), "linewidth": 1.0}

#: Artist ids used by :func:`update_gear_pair` to find the outlines.  The
#: inset carries its own copies so animation can refresh both views.
_MAIN_PROFILE_GIDS = ("pinion-profile", "wheel-profile")
_INSET_PROFILE_GIDS = ("pinion-profile-inset", "wheel-profile-inset")
_PROFILE_GIDS = _MAIN_PROFILE_GIDS + _INSET_PROFILE_GIDS

#: Default position and size of the mesh-point detail view, in axes fractions.
_MESH_ZOOM_BOUNDS = (0.56, 0.73, 0.42, 0.24)
#: Extra head-room above the wheel so the detail view cannot cover a tooth.
_MESH_ZOOM_HEADROOM_FACTOR = 1.20


@dataclass(frozen=True, slots=True)
class DrawingOptions:
    """Switches and formatting for :func:`draw_gear_pair`."""

    figure_size_inches: tuple[float, float] = (10.0, 7.0)
    dpi: int = 100
    title: str | None = None
    #: Construction circles are switched off in the default main view; the
    #: switches stay available for a future detail/zoom view.
    show_tip_circles: bool = False
    show_root_circles: bool = False
    show_reference_circles: bool = False
    show_base_circles: bool = False
    show_working_circles: bool = False
    show_center_marks: bool = True
    show_center_distance: bool = True
    show_mesh_point: bool = True
    #: Add a detail view around the pitch point.  The main view keeps its
    #: circles hidden; the inset is the only place where they are shown.
    show_mesh_zoom: bool = True
    #: Magnification of the detail view relative to the main view.  A value of
    #: 4 means one millimetre in the main view becomes four on screen.
    mesh_zoom_factor: float = 4.0
    #: Optional width of the detail view in millimetres.  When omitted the
    #: width follows from :attr:`mesh_zoom_factor`; the height is half of it.
    mesh_zoom_window_mm: float | None = None
    #: ``(left, bottom, width, height)`` of the detail view in axes fractions.
    mesh_zoom_bounds: tuple[float, float, float, float] = _MESH_ZOOM_BOUNDS
    #: Show the ``z``/``x`` parameter labels (the gear names are not drawn).
    show_gear_labels: bool = True
    show_legend: bool = True
    length_decimals: int = 3
    font_size: float = 10.0


DEFAULT_DRAWING_OPTIONS = DrawingOptions()


def draw_gear_pair(
    axes: Axes,
    layout: MeshingLayout,
    options: DrawingOptions = DEFAULT_DRAWING_OPTIONS,
) -> Axes:
    """Draw *layout* on *axes* and return the axes.

    The view is set to equal aspect so a circle stays a circle; both gears,
    their construction circles, the centre distance and the pitch point are
    placed in millimetres.
    """
    _require_layout(layout)
    _use_chinese_font()
    pinion = layout.pinion
    wheel = layout.wheel

    for role, placement in (("pinion", pinion), ("wheel", wheel)):
        axes.add_patch(
            Polygon(
                placement.points_mm,
                closed=True,
                facecolor=_FACE_COLOR,
                edgecolor=_OUTLINE_COLOR,
                linewidth=1.0,
                joinstyle="round",
                zorder=1,
                gid=f"{role}-profile",
            )
        )
        _draw_circles(axes, placement, options)

    if options.show_center_marks:
        _draw_center_marks(axes, layout, options)
    if options.show_gear_labels:
        _draw_gear_labels(axes, layout, options)
    if options.show_center_distance:
        _draw_center_distance(axes, layout, options)
    if options.show_mesh_point:
        _draw_mesh_point(axes, layout, options)

    _set_view(axes, layout, options)
    axes.set_aspect("equal", adjustable="box")
    axes.set_axis_off()
    title = options.title if options.title is not None else _default_title(layout)
    if title:
        axes.set_title(title, fontsize=options.font_size + 2.0, color=_OUTLINE_COLOR)

    if options.show_mesh_zoom:
        _draw_mesh_zoom(axes, layout, options)

    if options.show_legend:
        handles = _legend_handles(options)
        if handles:
            axes.legend(
                handles=handles,
                loc="center left",
                bbox_to_anchor=(1.01, 0.5),
                framealpha=0.95,
                fontsize=options.font_size - 1.0,
            )
    return axes


def gear_pair_figure(
    layout: MeshingLayout,
    options: DrawingOptions = DEFAULT_DRAWING_OPTIONS,
) -> Figure:
    """Return a standalone figure with the gear pair drawn on one axes."""
    figure = Figure(
        figsize=options.figure_size_inches,
        dpi=options.dpi,
        layout="constrained",
    )
    axes = figure.add_subplot(111)
    draw_gear_pair(axes, layout, options)
    return figure


def update_gear_pair(axes: Axes, layout: MeshingLayout) -> None:
    """Move the two profile outlines of an existing drawing to *layout*.

    Only the outlines change: circles, centre marks, labels, the dimension and
    the pitch point are fixed by the geometry, so an animation frame can reuse
    the artists instead of rebuilding the axes.
    """
    _require_layout(layout)
    outlines = {
        patch.get_gid(): patch
        for owner in (axes, *axes.child_axes)
        for patch in owner.patches
        if isinstance(patch, Polygon) and patch.get_gid() in _PROFILE_GIDS
    }
    missing = sorted(set(_MAIN_PROFILE_GIDS) - set(outlines))
    if missing:
        raise ValueError(
            f"axes do not contain a gear-pair drawing (missing {missing})"
        )
    for gid, placement in zip(
        _MAIN_PROFILE_GIDS,
        (layout.pinion, layout.wheel),
        strict=True,
    ):
        outlines[gid].set_xy(placement.points_mm)
    for gid, placement in zip(
        _INSET_PROFILE_GIDS,
        (layout.pinion, layout.wheel),
        strict=True,
    ):
        if gid in outlines:
            outlines[gid].set_xy(placement.points_mm)


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------


def _draw_circles(axes: Axes, placement: GearPlacement, options: DrawingOptions) -> None:
    geometry = placement.geometry
    center = placement.center_mm
    circles = (
        ("tip", geometry.tip_diameter_mm, _TIP_STYLE, _TIP_COLOR, options.show_tip_circles),
        ("root", geometry.root_diameter_mm, _ROOT_STYLE, _ROOT_COLOR, options.show_root_circles),
        (
            "reference",
            geometry.reference_diameter_mm,
            _REFERENCE_STYLE,
            _REFERENCE_COLOR,
            options.show_reference_circles,
        ),
        ("base", geometry.base_diameter_mm, _BASE_STYLE, _BASE_COLOR, options.show_base_circles),
        (
            "working",
            geometry.working_pitch_diameter_mm,
            _WORKING_STYLE,
            _WORKING_COLOR,
            options.show_working_circles,
        ),
    )
    for _role, diameter, style, color, visible in circles:
        if not visible:
            continue
        axes.add_patch(
            Circle(
                center,
                diameter / 2.0,
                fill=False,
                edgecolor=color,
                zorder=2,
                **style,
            )
        )


def _draw_center_marks(axes: Axes, layout: MeshingLayout, options: DrawingOptions) -> None:
    half = 0.02 * layout.center_distance_mm
    # Chinese fonts have no subscript digits and matplotlib does not fall
    # back to another font for them, so subscripts are typeset as mathtext.
    labels = ("$O_1$", "$O_2$")
    for placement, label in zip((layout.pinion, layout.wheel), labels, strict=True):
        x, y = placement.center_mm
        axes.plot(
            (x - half, x + half),
            (y, y),
            color=_DIMENSION_COLOR,
            linewidth=0.7,
            linestyle="-.",
            zorder=4,
        )
        axes.plot(
            (x, x),
            (y - half, y + half),
            color=_DIMENSION_COLOR,
            linewidth=0.7,
            linestyle="-.",
            zorder=4,
        )
        axes.text(
            x + half,
            y - half,
            label,
            fontsize=options.font_size,
            color=_TEXT_COLOR,
            ha="left",
            va="top",
            zorder=6,
        )


def _draw_gear_labels(axes: Axes, layout: MeshingLayout, options: DrawingOptions) -> None:
    for placement, symbol in (
        (layout.pinion, "_1"),
        (layout.wheel, "_2"),
    ):
        geometry = placement.geometry
        shift = geometry.profile_shift
        text = f"$z{symbol}$ = {geometry.teeth}\n$x{symbol}$ = {shift:+.3f}"
        axes.text(
            placement.center_mm[0],
            placement.center_mm[1] - 0.55 * placement.tip_radius_mm,
            text,
            fontsize=options.font_size - 1.0,
            color=_TEXT_COLOR,
            ha="center",
            va="center",
            zorder=6,
        )


def _draw_center_distance(axes: Axes, layout: MeshingLayout, options: DrawingOptions) -> None:
    pinion_radius = layout.pinion.tip_radius_mm
    wheel_radius = layout.wheel.tip_radius_mm
    distance = layout.center_distance_mm
    span = distance + pinion_radius + wheel_radius
    margin = 0.06 * span

    dimension_y = -max(pinion_radius, wheel_radius) - margin - 0.10 * span
    start_y = -max(pinion_radius, wheel_radius) - 0.01 * span
    end_y = dimension_y - 0.015 * span

    for x in (0.0, distance):
        axes.plot(
            (x, x),
            (start_y, end_y),
            color=_DIMENSION_COLOR,
            linewidth=0.7,
            zorder=4,
        )
    axes.annotate(
        "",
        xy=(distance, dimension_y),
        xytext=(0.0, dimension_y),
        arrowprops={
            "arrowstyle": "<|-|>",
            "color": _DIMENSION_COLOR,
            "linewidth": 0.8,
            "mutation_scale": 8.0,
        },
        zorder=5,
    )
    axes.text(
        distance / 2.0,
        dimension_y + 0.015 * span,
        f"中心距 a′ = {_format_length(distance, options)} mm",
        fontsize=options.font_size,
        color=_DIMENSION_COLOR,
        ha="center",
        va="bottom",
        zorder=6,
    )


def _draw_mesh_point(axes: Axes, layout: MeshingLayout, options: DrawingOptions) -> None:
    x, y = layout.pitch_point_mm
    axes.plot(
        (x,),
        (y,),
        marker="o",
        markersize=5.5,
        markerfacecolor=_MESH_COLOR,
        markeredgecolor="white",
        markeredgewidth=0.8,
        linestyle="none",
        zorder=7,
    )
    offset = 0.06 * layout.pinion.tip_radius_mm
    axes.annotate(
        "P",
        xy=(x, y),
        xytext=(x + offset, y + offset),
        fontsize=options.font_size,
        color=_MESH_COLOR,
        fontweight="bold",
        arrowprops={
            "arrowstyle": "-",
            "color": _MESH_COLOR,
            "linewidth": 0.7,
        },
        zorder=7,
    )


def _draw_mesh_zoom(
    axes: Axes,
    layout: MeshingLayout,
    options: DrawingOptions,
) -> None:
    """Draw the pitch-point detail view in the top-right corner.

    The main view deliberately hides every construction circle.  This inset is
    the one place where the five circle families are shown, together with both
    tooth outlines and the pitch point, so the mesh can still be checked.
    """
    bounds = options.mesh_zoom_bounds
    if len(bounds) != 4 or not all(0.0 <= value <= 1.0 for value in bounds):
        raise ValidationError(
            "mesh_zoom_bounds",
            "must be (left, bottom, width, height) in axes fractions",
        )
    if bounds[2] <= 0.0 or bounds[3] <= 0.0:
        raise ValidationError("mesh_zoom_bounds", "width and height must be positive")

    main_width = axes.get_xlim()[1] - axes.get_xlim()[0]
    if options.mesh_zoom_window_mm is None:
        if not options.mesh_zoom_factor > 0.0:
            raise ValidationError("mesh_zoom_factor", "must be positive")
        width_mm = main_width * bounds[2] / options.mesh_zoom_factor
    else:
        width_mm = options.mesh_zoom_window_mm
        if not width_mm > 0.0:
            raise ValidationError("mesh_zoom_window_mm", "must be positive")
    if not width_mm > 0.0:
        raise ValidationError("mesh_zoom_window_mm", "must be positive")
    height_mm = width_mm / 2.0

    inset = axes.inset_axes(bounds, zorder=20)
    inset.set_facecolor("white")
    inset.patch.set_alpha(1.0)

    detail_options = replace(
        options,
        show_tip_circles=True,
        show_root_circles=True,
        show_reference_circles=True,
        show_base_circles=True,
        show_working_circles=True,
        show_center_marks=False,
        show_center_distance=False,
        show_mesh_point=options.show_mesh_point,
        show_gear_labels=False,
        show_legend=False,
        show_mesh_zoom=False,
        title=None,
        font_size=max(9.0, options.font_size - 0.5),
    )
    for role, placement in (("pinion", layout.pinion), ("wheel", layout.wheel)):
        inset.add_patch(
            Polygon(
                placement.points_mm,
                closed=True,
                facecolor=_FACE_COLOR,
                edgecolor=_OUTLINE_COLOR,
                linewidth=0.8,
                joinstyle="round",
                zorder=1,
                gid=f"{role}-profile-inset",
            )
        )
        _draw_circles(inset, placement, detail_options)
    _draw_mesh_point(inset, layout, detail_options)

    point_x, point_y = layout.pitch_point_mm
    inset.set_xlim(point_x - width_mm / 2.0, point_x + width_mm / 2.0)
    inset.set_ylim(point_y - height_mm / 2.0, point_y + height_mm / 2.0)
    inset.set_aspect("equal", adjustable="box")
    inset.set_xticks([])
    inset.set_yticks([])
    inset.tick_params(length=0.0, labelbottom=False, labelleft=False)
    for spine in inset.spines.values():
        spine.set_color(_DIMENSION_COLOR)
        spine.set_linewidth(0.8)
    inset.set_title(
        "节点 P 局部放大",
        fontsize=max(9.0, options.font_size - 0.5),
        color=_DIMENSION_COLOR,
        pad=4.0,
    )
    inset.legend(
        handles=_mesh_zoom_legend_handles(),
        loc="upper center",
        bbox_to_anchor=(0.5, -0.06),
        ncol=5,
        frameon=False,
        fontsize=6.5,
        handlelength=1.2,
        columnspacing=0.8,
        handletextpad=0.3,
        borderaxespad=0.0,
    )


def _mesh_zoom_legend_handles() -> list[Line2D]:
    entries = (
        ("$d_a$", _TIP_STYLE, _TIP_COLOR),
        ("$d_f$", _ROOT_STYLE, _ROOT_COLOR),
        ("$d$", _REFERENCE_STYLE, _REFERENCE_COLOR),
        ("$d_b$", _BASE_STYLE, _BASE_COLOR),
        ("$d'$", _WORKING_STYLE, _WORKING_COLOR),
    )
    return [
        Line2D([], [], color=color, label=label, **style)
        for label, style, color in entries
    ]


def _set_view(
    axes: Axes,
    layout: MeshingLayout,
    options: DrawingOptions = DEFAULT_DRAWING_OPTIONS,
) -> None:
    pinion_radius = layout.pinion.tip_radius_mm
    wheel_radius = layout.wheel.tip_radius_mm
    distance = layout.center_distance_mm
    span = distance + pinion_radius + wheel_radius
    margin = 0.06 * span

    x_low = -pinion_radius - margin
    x_high = distance + wheel_radius + margin
    y_high = max(pinion_radius, wheel_radius) + margin
    if options.show_mesh_zoom:
        # The inset sits in the top-right corner; reserve a band above the
        # largest tip circle so it never covers a tooth.
        y_high += _MESH_ZOOM_HEADROOM_FACTOR * max(pinion_radius, wheel_radius)
    dimension_y = -max(pinion_radius, wheel_radius) - margin - 0.10 * span
    y_low = dimension_y - 0.08 * span
    axes.set_xlim(x_low, x_high)
    axes.set_ylim(y_low, y_high)


def _legend_handles(options: DrawingOptions) -> list[Line2D]:
    entries = (
        ("齿顶圆 $d_a$", _TIP_STYLE, _TIP_COLOR, options.show_tip_circles),
        ("齿根圆 $d_f$", _ROOT_STYLE, _ROOT_COLOR, options.show_root_circles),
        (
            "分度圆 $d$",
            _REFERENCE_STYLE,
            _REFERENCE_COLOR,
            options.show_reference_circles,
        ),
        ("基圆 $d_b$", _BASE_STYLE, _BASE_COLOR, options.show_base_circles),
        (
            "节圆 $d'$",
            _WORKING_STYLE,
            _WORKING_COLOR,
            options.show_working_circles,
        ),
    )
    handles = [
        Line2D([], [], color=color, label=label, **style)
        for label, style, color, visible in entries
        if visible
    ]
    if options.show_mesh_point:
        handles.append(
            Line2D(
                [],
                [],
                linestyle="none",
                marker="o",
                markersize=5.5,
                markerfacecolor=_MESH_COLOR,
                markeredgecolor="white",
                label="节点 $P$",
            )
        )
    return handles


def _default_title(layout: MeshingLayout) -> str:
    parameters = layout.pair.parameters
    return (
        f"直齿轮副（m = {parameters.module_mm:g} mm，"
        f"α = {parameters.pressure_angle_deg:g}°，"
        f"$z_1$ = {parameters.pinion_teeth}，$z_2$ = {parameters.wheel_teeth}）"
    )


def _use_chinese_font() -> None:
    """Put an installed Chinese font first, once per process.

    Matplotlib draws a missing glyph as an empty box.  The labels are Chinese,
    so a font with those glyphs is searched once and placed before the default
    sans-serif fonts; symbols such as ``α`` or ``′`` still fall back.
    """
    global _FONT_READY
    if _FONT_READY:
        return
    _FONT_READY = True
    installed = {font.name for font in fontManager.ttflist}
    available = [name for name in CHINESE_FONTS if name in installed]
    if available:
        current = list(rcParams["font.sans-serif"])
        rcParams["font.sans-serif"] = available + [
            name for name in current if name not in available
        ]


def _format_length(value: float, options: DrawingOptions) -> str:
    return f"{value:.{options.length_decimals}f}"


def _require_layout(layout: object) -> None:
    if not isinstance(layout, MeshingLayout):
        raise ValidationError(
            "layout",
            f"must be a MeshingLayout; got {type(layout).__name__}",
        )
