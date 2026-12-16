"""One calculation run from the validated input to everything the window shows.

:func:`run_design` is pure Python without Qt, so it can run on a worker
thread.  It chains the stages of the calculation kernel (geometry, forces,
strength check, drawing layout) and names the stage that fails, which lets
the window show a failed check in place of a frozen or half-updated view.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.app.messages import error_text
from src.app.parameters import path_for_field
from src.core import (
    GearPairGeometry,
    MeshForces,
    StrengthOptions,
    StrengthReport,
    gear_pair_geometry,
    gear_profiles,
    mesh_forces,
    strength_check,
)
from src.data import GearDesignInput, ValidationError
from src.viz.placement import MeshingLayout, meshing_layout

__all__ = ["DesignFailure", "DesignResult", "run_design"]


@dataclass(frozen=True, slots=True)
class DesignResult:
    """Everything the application window displays for one design."""

    design: GearDesignInput
    options: StrengthOptions
    geometry: GearPairGeometry
    forces: MeshForces
    strength: StrengthReport
    #: Layout of the drawing, or ``None`` when the profiles could not be
    #: generated; ``drawing_error`` then says why.
    layout: MeshingLayout | None
    drawing_error: str | None = None


class DesignFailure(Exception):
    """A stage of the calculation rejected the design."""

    def __init__(self, stage: str, error: Exception) -> None:
        self.stage = stage
        self.error = error
        super().__init__(f"{stage}: {error}")

    @property
    def field_path(self) -> str | None:
        """Form path of the field that caused the failure, if it can be attributed."""
        if isinstance(self.error, ValidationError):
            return path_for_field(self.error.field)
        return None


def run_design(
    design: GearDesignInput,
    options: StrengthOptions | None = None,
    *,
    with_drawing: bool = True,
) -> DesignResult:
    """Calculate *design* and return the geometry, forces, strength and drawing.

    ``with_drawing=False`` skips the profiles, which cost more than all the
    arithmetic together.  A profile that cannot be generated (for example an
    undercut tooth) does not discard the numerical results: the layout is
    ``None`` and ``drawing_error`` carries the reason.
    """
    stage = "geometry"
    try:
        geometry = gear_pair_geometry(design.gear_pair)
        stage = "forces"
        forces = mesh_forces(geometry, design.operating_conditions)
        stage = "strength check"
        strength = strength_check(design, geometry, options)
    except Exception as exc:  # the kernel raises ValidationError for bad input
        raise DesignFailure(stage, exc) from exc

    layout: MeshingLayout | None = None
    drawing_error: str | None = None
    if with_drawing:
        try:
            layout = meshing_layout(geometry, profiles=gear_profiles(geometry))
        except Exception as exc:
            drawing_error = error_text(exc)

    return DesignResult(
        design=design,
        options=StrengthOptions() if options is None else options,
        geometry=geometry,
        forces=forces,
        strength=strength,
        layout=layout,
        drawing_error=drawing_error,
    )
