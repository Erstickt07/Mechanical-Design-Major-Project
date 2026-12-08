"""Forces acting on a spur gear pair (textbook 10-4, nominal load).

The pinion is the driver.  Its nominal torque follows from the rated power
and speed,

    T1 = 9.55e6 P / n1                  [N*mm]  (P in kW, n1 in r/min),

and the tooth flank transmits it at the working pitch circle.  The tangential
force is obtained from the torque, the radial force from the pressure angle
and the normal force as their resultant:

    Ft = 2 T1 / d'1                     tangential (circumferential) force
    Fr = Ft tan(alpha')                 radial force, towards the gear centre
    Fn = Ft / cos(alpha')               normal force, along the line of action

The forces are taken on the *working* pitch circle ``d'1 = d1 cos(alpha) /
cos(alpha')`` because that is where the tooth flanks actually roll on each
other; for a standard pair (``x1 = x2 = 0``) it is identical with the
reference circle ``d1`` and ``alpha' = alpha``, which gives the textbook form
``Ft = 2 T1 / d1``, ``Fr = Ft tan(alpha)``.  Pass ``circle="reference"`` to
evaluate the textbook form on a profile-shifted pair as well.

Directions
----------
The layout follows :mod:`src.core.profile`: the pinion centre is the origin,
the wheel centre lies on ``+x`` at the centre distance and the pitch point is
on the ``+x`` axis.  All directions are unit vectors ``(x, y)`` in this
frame, seen from ``+z``.

* The radial force on a gear always points to that gear's own centre, so it
  presses the pinion towards ``-x`` and the wheel towards ``+x``.
* The pinion is the driver, so the mesh force on it opposes its rotation
  (the load it has to overcome), while the reaction on the driven wheel acts
  in the direction the wheel turns.
* The normal force is the resultant of both; it lies on the line of action
  and points against the driving flank.

``pinion_clockwise`` selects the rotation sense of the pinion.  The default
``True`` places the pitch-point velocity of the pinion towards ``-y``, so the
tangential force on the pinion points to ``+y``.  The magnitudes do not
depend on the rotation sense, only the directions do.

The wheel torque ``T2 = T1 u`` neglects friction losses, as the textbook does.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import atan2, cos, degrees, tan
from typing import Literal

from src.data.errors import ValidationError
from src.data.models import GearPairParameters, OperatingConditions

from .geometry import GearPairGeometry, gear_pair_geometry

__all__ = [
    "Circle",
    "ForceVector",
    "MeshForces",
    "tangential_force",
    "radial_force",
    "normal_force",
    "mesh_forces",
]

#: Unit vector ``(x, y)`` in the layout frame, dimensions in newtons.
ForceVector = tuple[float, float]

#: Pitch circle on which the forces are evaluated.
Circle = Literal["working", "reference"]


def tangential_force(torque_nmm: float, diameter_mm: float) -> float:
    """Tangential force ``Ft = 2 T / d`` in N from a torque in N*mm."""
    return 2.0 * torque_nmm / diameter_mm


def radial_force(tangential_n: float, pressure_angle_rad: float) -> float:
    """Radial force ``Fr = Ft tan(alpha)`` in N."""
    return tangential_n * tan(pressure_angle_rad)


def normal_force(tangential_n: float, pressure_angle_rad: float) -> float:
    """Normal force ``Fn = Ft / cos(alpha)`` in N."""
    return tangential_n / cos(pressure_angle_rad)


@dataclass(frozen=True, slots=True)
class MeshForces:
    """Nominal tooth forces of a pair with explicit directions.

    ``*_on_pinion`` / ``*_on_wheel`` are the force vectors acting *on* that
    gear at the pitch point; the two sets are equal and opposite.  The
    ``*_n`` fields are the magnitudes shared by both gears.
    """

    #: Nominal pinion torque ``T1`` in N*mm.
    pinion_torque_nmm: float
    #: Wheel torque ``T2 = T1 u`` in N*mm (no losses).
    wheel_torque_nmm: float
    #: Tangential force ``Ft`` in N.
    tangential_n: float
    #: Radial force ``Fr`` in N.
    radial_n: float
    #: Normal force ``Fn`` in N.
    normal_n: float
    #: Diameter on which ``Ft`` was evaluated, in mm (``d'1`` or ``d1``).
    pitch_diameter_mm: float
    #: Pressure angle used for ``Fr`` and ``Fn``, in radians (``alpha'`` or ``alpha``).
    pressure_angle_rad: float
    #: Pitch point ``(x, y)`` in mm: on the ``+x`` axis at ``r'1``.
    pitch_point_mm: tuple[float, float]
    #: Pinion speed ``n1`` in r/min.
    pinion_speed_rpm: float
    #: ``True`` when the pinion turns clockwise seen from ``+z``.
    pinion_clockwise: bool
    tangential_on_pinion: ForceVector
    radial_on_pinion: ForceVector
    normal_on_pinion: ForceVector
    tangential_on_wheel: ForceVector
    radial_on_wheel: ForceVector
    normal_on_wheel: ForceVector

    @property
    def transmission_ratio(self) -> float:
        """Gear ratio ``u = z2 / z1``."""
        return self.wheel_torque_nmm / self.pinion_torque_nmm

    @property
    def wheel_speed_rpm(self) -> float:
        """Wheel speed ``n2 = n1 / u`` in r/min."""
        return self.pinion_speed_rpm / self.transmission_ratio

    @property
    def pinion_rotation_vector(self) -> tuple[float, float, float]:
        """Angular velocity direction ``(0, 0, ±1)``; ``+1`` is counter-clockwise."""
        return (0.0, 0.0, -1.0 if self.pinion_clockwise else 1.0)

    @property
    def wheel_rotation_vector(self) -> tuple[float, float, float]:
        """Angular velocity direction of the wheel; opposite to the pinion."""
        return (0.0, 0.0, 1.0 if self.pinion_clockwise else -1.0)

    @property
    def line_of_action_angle_deg(self) -> float:
        """Direction of the normal force on the pinion, measured from ``+x``."""
        nx, ny = self.normal_on_pinion
        return degrees(atan2(ny, nx))

    def as_dict(self) -> dict[str, object]:
        """Plain-data view for the GUI, the report and the simulation."""
        return {
            "pinion_torque_nmm": self.pinion_torque_nmm,
            "wheel_torque_nmm": self.wheel_torque_nmm,
            "tangential_n": self.tangential_n,
            "radial_n": self.radial_n,
            "normal_n": self.normal_n,
            "pitch_diameter_mm": self.pitch_diameter_mm,
            "pressure_angle_deg": degrees(self.pressure_angle_rad),
            "pitch_point_mm": self.pitch_point_mm,
            "pinion_speed_rpm": self.pinion_speed_rpm,
            "wheel_speed_rpm": self.wheel_speed_rpm,
            "transmission_ratio": self.transmission_ratio,
            "pinion_clockwise": self.pinion_clockwise,
            "tangential_on_pinion": self.tangential_on_pinion,
            "radial_on_pinion": self.radial_on_pinion,
            "normal_on_pinion": self.normal_on_pinion,
            "tangential_on_wheel": self.tangential_on_wheel,
            "radial_on_wheel": self.radial_on_wheel,
            "normal_on_wheel": self.normal_on_wheel,
            "line_of_action_angle_deg": self.line_of_action_angle_deg,
        }


def mesh_forces(
    pair: GearPairGeometry | GearPairParameters,
    operating: OperatingConditions,
    *,
    pinion_clockwise: bool = True,
    circle: Circle = "working",
) -> MeshForces:
    """Compute the nominal tooth forces of ``pair`` for ``operating`` conditions.

    ``pair`` may be a :class:`GearPairGeometry` or plain
    :class:`GearPairParameters`, in which case the geometry is derived.
    ``circle`` selects the working pitch circle (default, physically exact)
    or the reference circle with the reference pressure angle (textbook form).
    ``pinion_clockwise`` only affects the direction vectors, not magnitudes.
    """
    if not isinstance(pair, (GearPairGeometry, GearPairParameters)):
        raise ValidationError(
            "pair",
            f"must be a GearPairGeometry or GearPairParameters; got {type(pair).__name__}",
        )
    if not isinstance(operating, OperatingConditions):
        raise ValidationError(
            "operating",
            f"must be a OperatingConditions; got {type(operating).__name__}",
        )
    if circle not in ("working", "reference"):
        raise ValidationError("circle", f"must be 'working' or 'reference'; got {circle!r}")

    geometry = pair if isinstance(pair, GearPairGeometry) else gear_pair_geometry(pair)
    if circle == "working":
        diameter = geometry.pinion.working_pitch_diameter_mm
        alpha = geometry.working_pressure_angle_rad
    else:
        diameter = geometry.pinion.reference_diameter_mm
        alpha = geometry.parameters.pressure_angle_rad

    torque = operating.nominal_torque_nmm
    ft = tangential_force(torque, diameter)
    fr = radial_force(ft, alpha)
    fn = normal_force(ft, alpha)

    # Direction unit vectors.  ``s`` is +1 when the tangential force on the
    # pinion points to +y (clockwise pinion: load opposes its rotation).
    s = 1.0 if pinion_clockwise else -1.0
    tangential_pinion: ForceVector = (0.0, s)
    radial_pinion: ForceVector = (-1.0, 0.0)
    normal_pinion: ForceVector = (-(fr / fn), s * ft / fn)

    def reaction(vector: ForceVector) -> ForceVector:
        # ``+ 0.0`` turns a ``-0.0`` component into ``0.0``.
        return (-vector[0] + 0.0, -vector[1] + 0.0)

    return MeshForces(
        pinion_torque_nmm=torque,
        wheel_torque_nmm=torque * geometry.transmission_ratio,
        tangential_n=ft,
        radial_n=fr,
        normal_n=fn,
        pitch_diameter_mm=diameter,
        pressure_angle_rad=alpha,
        pitch_point_mm=(geometry.pinion.working_pitch_diameter_mm / 2.0, 0.0),
        pinion_speed_rpm=operating.pinion_speed_rpm,
        pinion_clockwise=bool(pinion_clockwise),
        tangential_on_pinion=tangential_pinion,
        radial_on_pinion=radial_pinion,
        normal_on_pinion=normal_pinion,
        tangential_on_wheel=reaction(tangential_pinion),
        radial_on_wheel=reaction(radial_pinion),
        normal_on_wheel=reaction(normal_pinion),
    )
