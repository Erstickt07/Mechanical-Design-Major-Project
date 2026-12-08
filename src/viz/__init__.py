"""Drawing and meshing-visualisation layer built on the calculation core."""

from __future__ import annotations

from src.viz.drawing import (
    DEFAULT_DRAWING_OPTIONS,
    DrawingOptions,
    draw_gear_pair,
    gear_pair_figure,
)
from src.viz.placement import (
    GearPlacement,
    MeshingLayout,
    meshing_layout,
    meshing_phase_rad,
)

__all__ = [
    "DEFAULT_DRAWING_OPTIONS",
    "DrawingOptions",
    "GearPlacement",
    "MeshingLayout",
    "draw_gear_pair",
    "gear_pair_figure",
    "meshing_layout",
    "meshing_phase_rad",
]
