"""Forces acting on a spur gear pair (textbook 10-4, nominal load).

The pinion is the driver.  Its nominal torque follows from the rated power
and speed,

    T1 = 9.55e6 P / n1                  [N*mm]  (P in kW, n1 in r/min),

and the tooth flanks transmit it through the normal force along the line of
action.  That normal force is fixed by the torque and the *base* circle,

    Fn = 2 T1 / db1 = 2 T1 / (d1 cos(alpha)),

so it does not depend on the profile shift at all.  What does depend on the
shift is the angle at which ``Fn`` is resolved into a tangential and a radial
component, and the result is needed in two different forms:

Reference circle (textbook nominal load, used by the strength formulas)
    Ft = 2 T1 / d1,   Fr = Ft tan(alpha),   Fn = Ft / cos(alpha)
    These are the values of the hand calculation.  The strength coefficients
    of GB/T 3480 and the textbook (``KA Ft / b`` for ``Kalpha``, ``phi_d =
    b / d1``, ``ZH`` with ``cos(alpha)`` and ``sin(alpha')``, ``YFa``/``YSa``
    with ``cos(alpha)``) are all derived with this ``Ft`` and ``d1``, so the
    strength module (#6) must consume exactly these values.

Working circle (actual components, used for shafts, bearings and drawing)
    F't = 2 T1 / d'1 = Fn cos(alpha'),   F'r = F't tan(alpha') = Fn sin(alpha')
    The line of action really makes the *working* pressure angle ``alpha'``
    with the common tangent at the pitch point, so these are the physically
    correct components.  They are what the GUI annotates and what the shaft
    and bearing analysis uses.  Their difference from the reference values is
    about ``1 - cos(alpha') / cos(alpha)`` for ``F't`` (1.3 % for the
    assignment pair, ``alpha' = 21.99 deg``) and ``tan(alpha) / tan(alpha')``
    for ``Fr`` (9 %).

Both forms share the same ``Fn``.  For a standard pair (``x1 = x2 = 0``)
``alpha' = alpha`` and ``d'1 = d1``, so the two sets coincide.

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
  and points against the driving flank.  For the working components this is
  the true line of action (tangent to both base circles); the reference
  components are the textbook free-body diagram, which resolves the same
  ``Fn`` at the reference pressure angle.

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
    "ForceComponents",
    "ForceVector",
    "MeshForces",
    "tangential_force",
    "radial_force",
    "normal_force",
    "mesh_forces",
]

#: Unit vector ``(x, y)`` in the layout frame, dimensions in newtons.
ForceVector = tuple[float, float]

#: Pitch circle on which the tangential/radial components are resolved.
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


def _unit_vectors(
    ft: float, fr: float, fn: float, clockwise: bool
) -> tuple[ForceVector, ForceVector, ForceVector, ForceVector, ForceVector, ForceVector]:
    # ``s`` is +1 when the tangential force on the pinion points to +y
    # (clockwise pinion: the load opposes its rotation).
    s = 1.0 if clockwise else -1.0
    tangential: ForceVector = (0.0, s)
    radial: ForceVector = (-1.0, 0.0)
    normal: ForceVector = (-fr / fn, s * ft / fn)

    def reaction(vector: ForceVector) -> ForceVector:
        # ``+ 0.0`` turns a ``-0.0`` component into ``0.0``.
        return (-vector[0] + 0.0, -vector[1] + 0.0)

    return (
        tangential,
        radial,
        normal,
        reaction(tangential),
        reaction(radial),
        reaction(normal),
    )


@dataclass(frozen=True, slots=True)
class ForceComponents:
    """Tangential/radial components of one normal force on one pitch circle.

    ``*_on_pinion`` / ``*_on_wheel`` are unit vectors of the forces acting
    *on* that gear at the pitch point; the two sets are equal and opposite.
    """

    #: Tangential force ``Ft`` in N.
    tangential_n: float
    #: Radial force ``Fr`` in N.
    radial_n: float
    #: Normal force ``Fn`` in N (the same for both circles).
    normal_n: float
    #: Pitch circle the components are resolved on, in mm (``d1`` or ``d'1``).
    pitch_diameter_mm: float
    #: Pressure angle used for the resolution, in radians (``alpha`` or ``alpha'``).
    pressure_angle_rad: float
    #: Pitch point ``(x, y)`` in mm: on the ``+x`` axis at the pinion's working radius.
    pitch_point_mm: tuple[float, float]
    #: ``True`` when the pinion turns clockwise seen from ``+z``.
    pinion_clockwise: bool
    tangential_on_pinion: ForceVector
    radial_on_pinion: ForceVector
    normal_on_pinion: ForceVector
    tangential_on_wheel: ForceVector
    radial_on_wheel: ForceVector
    normal_on_wheel: ForceVector

    @property
    def line_of_action_angle_deg(self) -> float:
        """Direction of the normal force on the pinion, measured from ``+x``."""
        nx, ny = self.normal_on_pinion
        return degrees(atan2(ny, nx))

    def as_dict(self) -> dict[str, object]:
        """Plain-data view for the GUI, the report and the simulation."""
        return {
            "tangential_n": self.tangential_n,
            "radial_n": self.radial_n,
            "normal_n": self.normal_n,
            "pitch_diameter_mm": self.pitch_diameter_mm,
            "pressure_angle_deg": degrees(self.pressure_angle_rad),
            "pitch_point_mm": self.pitch_point_mm,
            "pinion_clockwise": self.pinion_clockwise,
            "tangential_on_pinion": self.tangential_on_pinion,
            "radial_on_pinion": self.radial_on_pinion,
            "normal_on_pinion": self.normal_on_pinion,
            "tangential_on_wheel": self.tangential_on_wheel,
            "radial_on_wheel": self.radial_on_wheel,
            "normal_on_wheel": self.normal_on_wheel,
            "line_of_action_angle_deg": self.line_of_action_angle_deg,
        }


@dataclass(frozen=True, slots=True)
class MeshForces:
    """Nominal tooth forces of a pair on both pitch circles.

    ``reference`` carries the textbook values (``d1``, ``alpha``) for the
    strength formulas; ``working`` carries the actual components (``d'1``,
    ``alpha'``) for shafts, bearings and drawing.  Both resolve the same
    ``normal_n``.
    """

    #: Nominal pinion torque ``T1`` in N*mm.
    pinion_torque_nmm: float
    #: Wheel torque ``T2 = T1 u`` in N*mm (no losses).
    wheel_torque_nmm: float
    #: Pinion speed ``n1`` in r/min.
    pinion_speed_rpm: float
    #: ``True`` when the pinion turns clockwise seen from ``+z``.
    pinion_clockwise: bool
    reference: ForceComponents
    working: ForceComponents

    @property
    def normal_n(self) -> float:
        """Normal force ``Fn = 2 T1 / db1`` in N; identical on both circles."""
        return self.reference.normal_n

    @property
    def tangential_n(self) -> float:
        """Textbook tangential force ``Ft = 2 T1 / d1`` in N (see ``working`` for ``F't``)."""
        return self.reference.tangential_n

    @property
    def radial_n(self) -> float:
        """Textbook radial force ``Fr = Ft tan(alpha)`` in N (see ``working`` for ``F'r``)."""
        return self.reference.radial_n

    def components(self, circle: Circle) -> ForceComponents:
        """Return the component set of ``circle`` (``"reference"`` or ``"working"``)."""
        if circle == "reference":
            return self.reference
        if circle == "working":
            return self.working
        raise ValidationError("circle", "circle_unknown", {"value": circle})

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

    def as_dict(self) -> dict[str, object]:
        """Plain-data view for the GUI, the report and the simulation.

        The flat ``tangential_n`` / ``radial_n`` / ``normal_n`` keys are the
        textbook (reference circle) values; ``reference`` and ``working`` hold
        the complete component sets.
        """
        return {
            "pinion_torque_nmm": self.pinion_torque_nmm,
            "wheel_torque_nmm": self.wheel_torque_nmm,
            "pinion_speed_rpm": self.pinion_speed_rpm,
            "wheel_speed_rpm": self.wheel_speed_rpm,
            "transmission_ratio": self.transmission_ratio,
            "pinion_clockwise": self.pinion_clockwise,
            "tangential_n": self.tangential_n,
            "radial_n": self.radial_n,
            "normal_n": self.normal_n,
            "reference": self.reference.as_dict(),
            "working": self.working.as_dict(),
        }


def mesh_forces(
    pair: GearPairGeometry | GearPairParameters,
    operating: OperatingConditions,
    *,
    pinion_clockwise: bool = True,
) -> MeshForces:
    """Compute the nominal tooth forces of ``pair`` for ``operating`` conditions.

    ``pair`` may be a :class:`GearPairGeometry` or plain
    :class:`GearPairParameters`, in which case the geometry is derived.
    ``pinion_clockwise`` only affects the direction vectors, not magnitudes.
    """
    if not isinstance(pair, (GearPairGeometry, GearPairParameters)):
        raise ValidationError(
            "pair",
            "wrong_type",
            {
                "expected": "GearPairGeometry or GearPairParameters",
                "actual": type(pair).__name__,
            },
        )
    if not isinstance(operating, OperatingConditions):
        raise ValidationError(
            "operating",
            "wrong_type",
            {"expected": "OperatingConditions", "actual": type(operating).__name__},
        )

    geometry = pair if isinstance(pair, GearPairGeometry) else gear_pair_geometry(pair)
    torque = operating.nominal_torque_nmm
    pinion = geometry.pinion
    pitch_point = (pinion.working_pitch_diameter_mm / 2.0, 0.0)

    def resolve(diameter: float, alpha: float) -> ForceComponents:
        ft = tangential_force(torque, diameter)
        fr = radial_force(ft, alpha)
        fn = normal_force(ft, alpha)
        vectors = _unit_vectors(ft, fr, fn, pinion_clockwise)
        return ForceComponents(
            tangential_n=ft,
            radial_n=fr,
            normal_n=fn,
            pitch_diameter_mm=diameter,
            pressure_angle_rad=alpha,
            pitch_point_mm=pitch_point,
            pinion_clockwise=bool(pinion_clockwise),
            tangential_on_pinion=vectors[0],
            radial_on_pinion=vectors[1],
            normal_on_pinion=vectors[2],
            tangential_on_wheel=vectors[3],
            radial_on_wheel=vectors[4],
            normal_on_wheel=vectors[5],
        )

    return MeshForces(
        pinion_torque_nmm=torque,
        wheel_torque_nmm=torque * geometry.transmission_ratio,
        pinion_speed_rpm=operating.pinion_speed_rpm,
        pinion_clockwise=bool(pinion_clockwise),
        reference=resolve(pinion.reference_diameter_mm, geometry.parameters.pressure_angle_rad),
        working=resolve(pinion.working_pitch_diameter_mm, geometry.working_pressure_angle_rad),
    )
