"""Time-parameterised meshing motion of a spur gear pair.

The motion is pure kinematics: the pinion turns at a constant angular speed and
the wheel follows by rolling without slip, so ``θ₁/θ₂ = z₂/z₁`` and the meshing
phase stays fixed.  The geometry is never rebuilt here; callers ask for the
layout at the current angle and redraw only the profiles.
"""

from __future__ import annotations

import math

from src.data.errors import ValidationError
from src.data.validation import non_negative, positive
from src.viz.placement import MeshingLayout, meshing_layout

#: One pinion revolution per four seconds at speed 1.0.
BASE_ANGULAR_SPEED_RAD_S = math.pi / 2.0


class MeshingMotion:
    """Pinion angle as a function of time and the matching pair layout.

    ``θ₂ = φ − θ₁·z₁/z₂`` keeps the wheel phase φ that the layout module
    chose, so the teeth stay in the same tooth/space relation at every frame.
    The pinion angle is not wrapped: wrapping it at 2π would advance the wheel
    by a non-integer number of pitches and break the mesh.
    """

    def __init__(
        self,
        layout: MeshingLayout,
        *,
        base_angular_speed_rad_s: float = BASE_ANGULAR_SPEED_RAD_S,
        speed: float = 1.0,
    ) -> None:
        if not isinstance(layout, MeshingLayout):
            raise ValidationError(
                "layout",
                "wrong_type",
                {"expected": "MeshingLayout", "actual": type(layout).__name__},
            )
        self._layout = layout
        self._profiles = (layout.pinion.profile, layout.wheel.profile)
        self._wheel_phase_rad = layout.wheel_phase_rad
        self._base_angular_speed_rad_s = positive(
            "base_angular_speed_rad_s", base_angular_speed_rad_s
        )
        self._speed = positive("speed", speed)
        self._angle_rad = 0.0

    # -- state ------------------------------------------------------------

    @property
    def pinion_rotation_rad(self) -> float:
        """Accumulated pinion rotation in radians."""
        return self._angle_rad

    @property
    def wheel_rotation_rad(self) -> float:
        """Wheel rotation in radians, phase included."""
        return self._wheel_phase_rad - self._angle_rad * self.pinion_to_wheel_ratio

    @property
    def pinion_to_wheel_ratio(self) -> float:
        """Angle ratio ``θ₂/θ₁ = z₁/z₂`` (the reciprocal of *ratio*)."""
        return self._layout.pair.pinion.teeth / self._layout.pair.wheel.teeth

    @property
    def pinion_rotation_deg(self) -> float:
        """Pinion rotation folded into ``[0, 360)`` for display."""
        return math.degrees(self._angle_rad) % 360.0

    @property
    def ratio(self) -> float:
        """Angular speed ratio ``u = ω₁/ω₂ = z₂/z₁``."""
        return self._layout.pair.wheel.teeth / self._layout.pair.pinion.teeth

    @property
    def base_angular_speed_rad_s(self) -> float:
        return self._base_angular_speed_rad_s

    @property
    def speed(self) -> float:
        return self._speed

    @speed.setter
    def speed(self, value: float) -> None:
        self._speed = positive("speed", value)

    @property
    def angular_speed_rad_s(self) -> float:
        """Pinion angular speed after the speed multiplier."""
        return self._base_angular_speed_rad_s * self._speed

    # -- motion -----------------------------------------------------------

    def advance(self, dt_s: float) -> float:
        """Advance by *dt_s* seconds and return the new pinion angle."""
        seconds = non_negative("dt_s", dt_s)
        self._angle_rad += self.angular_speed_rad_s * seconds
        return self._angle_rad

    def reset(self) -> None:
        self._angle_rad = 0.0

    def current_layout(self) -> MeshingLayout:
        """Layout with the profiles rotated to the current angle."""
        return meshing_layout(
            self._layout.pair,
            profiles=self._profiles,
            pinion_rotation_rad=self._angle_rad,
        )


__all__ = ["BASE_ANGULAR_SPEED_RAD_S", "MeshingMotion"]
