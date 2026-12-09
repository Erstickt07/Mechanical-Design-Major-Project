"""Rows of the result tables, shared by the window and the CSV export.

The module is free of Qt, so :func:`result_tables` can run on a worker
thread or in a test without a display.  Every number comes from the
calculation kernel; the window only formats a row into table cells and
the export writes the same rows to a file.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from math import degrees, sqrt

from src.app.design_run import DesignResult
from src.core.forces import MeshForces

#: Chinese names of the gears in the bending items of the report.
GEAR_LABELS: dict[str, str] = {"pinion": "小齿轮", "wheel": "大齿轮"}

__all__ = ["EMPTY_TABLES", "ResultTable", "Row", "remedies", "result_tables"]

#: A table row: ``(quantity, raw values...)``.
Row = tuple[str, tuple[object, ...]]


@dataclass(frozen=True, slots=True)
class ResultTable:
    """One table of the results page."""

    #: Short name, also used in the object names of the window.
    name: str
    title: str
    headers: tuple[str, ...]
    rows: tuple[Row, ...]


def _gear_rows(result: DesignResult) -> list[Row]:
    pinion, wheel = result.geometry.pinion, result.geometry.wheel
    return [
        ("齿数 z", (pinion.teeth, wheel.teeth)),
        ("变位系数 x", (pinion.profile_shift, wheel.profile_shift)),
        ("分度圆直径 d (mm)", (pinion.reference_diameter_mm, wheel.reference_diameter_mm)),
        ("基圆直径 d_b (mm)", (pinion.base_diameter_mm, wheel.base_diameter_mm)),
        ("齿顶圆直径 d_a (mm)", (pinion.tip_diameter_mm, wheel.tip_diameter_mm)),
        ("齿根圆直径 d_f (mm)", (pinion.root_diameter_mm, wheel.root_diameter_mm)),
        ("齿顶高 h_a (mm)", (pinion.addendum_mm, wheel.addendum_mm)),
        ("齿根高 h_f (mm)", (pinion.dedendum_mm, wheel.dedendum_mm)),
        ("分度圆齿厚 s (mm)", (pinion.tooth_thickness_mm, wheel.tooth_thickness_mm)),
        (
            "节圆直径 d′ (mm)",
            (pinion.working_pitch_diameter_mm, wheel.working_pitch_diameter_mm),
        ),
        (
            "节圆齿厚 s′ (mm)",
            (pinion.working_tooth_thickness_mm, wheel.working_tooth_thickness_mm),
        ),
        (
            "齿顶圆齿厚 s_a (mm)",
            (pinion.tip_tooth_thickness_mm, wheel.tip_tooth_thickness_mm),
        ),
    ]


def _pair_rows(result: DesignResult) -> list[Row]:
    geometry, pair = result.geometry, result.design.gear_pair
    return [
        ("传动比 u = z₂ / z₁", (geometry.transmission_ratio,)),
        ("标准中心距 a (mm)", (geometry.standard_center_distance_mm,)),
        ("实际中心距 a′ (mm)", (geometry.center_distance_mm,)),
        (
            "啮合角 α′ (°)",
            (degrees(geometry.working_pressure_angle_rad),),
        ),
        ("中心距变动系数 y₀", (geometry.center_distance_change_factor,)),
        ("齿顶高降低系数 Δy", (geometry.addendum_reduction_factor,)),
        ("重合度 ε_α", (geometry.contact_ratio,)),
        ("节圆齿距 p′ (mm)", (geometry.working_circular_pitch_mm,)),
        ("顶隙 c (mm)", (geometry.radial_clearance_mm,)),
        ("小齿轮齿宽 b₁ (mm)", (pair.pinion_face_width_mm,)),
        ("大齿轮齿宽 b₂ (mm)", (pair.wheel_face_width_mm,)),
    ]


def _force_rows(result: DesignResult) -> list[Row]:
    forces: MeshForces = result.forces
    reference, working = forces.reference, forces.working
    return [
        ("切向力 F_t (N)", (reference.tangential_n, working.tangential_n)),
        ("径向力 F_r (N)", (reference.radial_n, working.radial_n)),
        ("法向力 F_n (N)", (reference.normal_n, working.normal_n)),
        ("圆周力计算所用直径 (mm)", (reference.pitch_diameter_mm, working.pitch_diameter_mm)),
        (
            "压力角 (°)",
            (degrees(reference.pressure_angle_rad), degrees(working.pressure_angle_rad)),
        ),
    ]


def _torque_rows(result: DesignResult) -> list[Row]:
    forces: MeshForces = result.forces
    return [
        ("小齿轮转矩 T₁ (N·m)", (forces.pinion_torque_nmm / 1000.0,)),
        ("大齿轮转矩 T₂ (N·m)", (forces.wheel_torque_nmm / 1000.0,)),
        ("小齿轮转速 n₁ (r/min)", (forces.pinion_speed_rpm,)),
        ("大齿轮转速 n₂ (r/min)", (forces.wheel_speed_rpm,)),
    ]

def remedies(report) -> tuple[str, ...]:
    """Suggested changes for every failed check, in Chinese.

    The wording follows :meth:`~src.core.strength.StrengthReport.remedies`
    and uses the same first estimates, which hold the load factors and the
    allowable stresses fixed.
    """
    suggestions: list[str] = []
    contact = report.contact
    if not contact.satisfied:
        # With ``b = phi_d d1`` the contact stress scales as ``d1^(-3/2)``.
        diameter = report.forces.pitch_diameter_mm
        grown = diameter * contact.utilisation ** (2.0 / 3.0)
        suggestions.append(
            "齿面接触疲劳强度不足：改用 σ_Hlim 更高的材料或热处理、加大齿宽或增大直径；"
            f"按当前齿宽系数，分度圆直径应从 {diameter:.2f} mm 增大到约 {grown:.2f} mm。"
        )
    for item in report.bending:
        if item.satisfied:
            continue
        # ``sigma_F`` scales as ``m^(-2)`` (``F_t`` and ``b m`` both follow ``m``).
        factor = sqrt(item.utilisation)
        suggestions.append(
            f"{GEAR_LABELS.get(item.gear, item.gear)}齿根弯曲疲劳强度不足"
            f"（σ_F = {item.stress_mpa:.1f} MPa > [σ_F] = {item.allowable_mpa:.1f} MPa）："
            "增大模数或齿宽、采用正变位，或改用 σ_Flim 更高的材料；"
            f"按当前齿数，模数应增大到约原来的 {factor:.3f} 倍。"
        )
    return tuple(suggestions)


def _verdict(passed: bool) -> str:
    return "通过" if passed else "不通过"


def _bending_rows(result: DesignResult) -> list[Row]:
    rows: list[Row] = []
    pinion, wheel = result.strength.bending
    for label, attribute in (
        ("齿数 z", "teeth"),
        ("变位系数 x", "profile_shift"),
        ("齿形系数 Y_Fa", "y_fa"),
        ("应力修正系数 Y_Sa", "y_sa"),
        ("重合度系数 Y_ε", "y_epsilon"),
        ("应力循环次数 N", "stress_cycles"),
        ("寿命系数 K_FN", "life_factor"),
        ("弯曲疲劳极限 σ_Flim (MPa)", "fatigue_limit_mpa"),
        ("计算安全系数 S_F", "safety_factor"),
        ("许用弯曲应力 [σ_F] (MPa)", "allowable_mpa"),
        ("齿根弯曲应力 σ_F (MPa)", "stress_mpa"),
        ("安全裕度 [σ_F] − σ_F (MPa)", "margin_mpa"),
    ):
        rows.append((label, (getattr(pinion, attribute), getattr(wheel, attribute))))
    rows.append(
        ("应力利用率 σ_F / [σ_F] (%)", (100.0 * pinion.utilisation, 100.0 * wheel.utilisation))
    )
    rows.append(("结论", (_verdict(pinion.satisfied), _verdict(wheel.satisfied))))
    return rows


def _contact_rows(result: DesignResult) -> list[Row]:
    contact = result.strength.contact
    return [
        ("区域系数 Z_H", (contact.z_h,)),
        ("弹性系数 Z_E (MPa^1/2)", (contact.z_e,)),
        ("重合度系数 Z_ε", (contact.z_epsilon,)),
        ("齿面接触应力 σ_H (MPa)", (contact.stress_mpa,)),
        ("许用接触应力（小齿轮）[σ_H]₁ (MPa)", (contact.allowable_mpa[0],)),
        ("许用接触应力（大齿轮）[σ_H]₂ (MPa)", (contact.allowable_mpa[1],)),
        ("控制齿轮（许用应力较小者）", (contact.governing_gear,)),
        ("安全裕度 [σ_H] − σ_H (MPa)", (contact.margin_mpa,)),
        ("应力利用率 σ_H / [σ_H] (%)", (100.0 * contact.utilisation,)),
        ("结论", (_verdict(contact.satisfied),)),
    ]


def _load_rows(result: DesignResult) -> list[Row]:
    report, factors = result.strength, result.strength.load_factors
    return [
        ("使用系数 K_A", (factors.application,)),
        ("动载系数 K_V", (factors.dynamic,)),
        ("齿间载荷分配系数 K_Hα = K_Fα", (factors.contact_transverse,)),
        ("齿向载荷分布系数 K_Hβ", (factors.contact_face,)),
        ("齿向载荷分布系数 K_Fβ", (factors.bending_face,)),
        ("分度圆周速度 v (m/s)", (report.pitch_line_velocity_m_s,)),
        ("齿宽系数 φ_d = b / d₁", (report.phi_d,)),
        ("齿宽与齿高之比 b / h", (report.width_over_height,)),
    ]

#: Tables in display order: ``(name, title, headers, rows of a result)``.
_TABLE_SPECS: tuple[tuple[str, str, tuple[str, ...], Callable[[DesignResult], list[Row]]], ...] = (
    ("geometry", "齿轮几何参数", ("项目", "小齿轮", "大齿轮"), _gear_rows),
    ("pair", "啮合参数", ("项目", "数值"), _pair_rows),
    ("forces", "受力分析", ("项目", "分度圆", "节圆"), _force_rows),
    ("torque", "转矩与转速", ("项目", "数值"), _torque_rows),
    ("bending", "齿根弯曲疲劳", ("项目", "小齿轮", "大齿轮"), _bending_rows),
    ("contact", "齿面接触疲劳", ("项目", "数值"), _contact_rows),
    ("load-factors", "载荷系数", ("项目", "数值"), _load_rows),
)


#: The empty tables in display order, as the window builds its tabs.
EMPTY_TABLES: tuple[ResultTable, ...] = tuple(
    ResultTable(name, title, headers, ()) for name, title, headers, _ in _TABLE_SPECS
)


def result_tables(result: DesignResult) -> tuple[ResultTable, ...]:
    """Return every table of the results page filled with *result*."""
    return tuple(
        ResultTable(name, title, headers, tuple(rows(result)))
        for name, title, headers, rows in _TABLE_SPECS
    )
