"""Result views of the application window: geometry, forces and strength.

The panel only formats a :class:`~src.app.design_run.DesignResult`; every
number comes from the calculation kernel.  Each cell keeps its raw value in
``Qt.UserRole`` so tests and the export can read it back.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import degrees, sqrt

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.app.design_run import DesignResult
from src.core.forces import MeshForces

__all__ = ["ResultsPanel"]

#: Chinese names of the gears in the bending items of the report.
GEAR_LABELS: dict[str, str] = {"pinion": "小齿轮", "wheel": "大齿轮"}

VERDICT_OK = "疲劳校核通过"
VERDICT_FAIL = "疲劳校核不通过"
VERDICT_ERROR = "该设计无法计算"

LEVEL_STYLESHEET = """
QLabel[level="ok"] { color: #1e7d32; font-weight: bold; }
QLabel[level="fail"] { color: #b3261e; font-weight: bold; }
"""

#: A table row: ``(quantity, raw values...)``.
Row = tuple[str, tuple[object, ...]]


def _cell(value: object, digits: int = 3) -> QTableWidgetItem:
    """Table item showing *value* and keeping it as data."""
    if isinstance(value, str):
        text = value
    elif isinstance(value, int) and not isinstance(value, bool):
        text = str(value)
    elif value is None:
        text = "—"
    elif value >= 1.0e6 or 0 < abs(value) < 1.0e-3:
        text = f"{value:.4e}"
    else:
        text = f"{value:.{digits}f}".rstrip("0").rstrip(".") or "0"
    item = QTableWidgetItem(text)
    item.setData(Qt.ItemDataRole.UserRole, value)
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    return item


def make_table(name: str, headers: Sequence[str], rows: Sequence[Row]) -> QTableWidget:
    """Return a read-only table of *rows* under *headers*."""
    table = QTableWidget(len(rows), len(headers))
    table.setObjectName(name)
    table.setHorizontalHeaderLabels(list(headers))
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    for row, (quantity, values) in enumerate(rows):
        table.setItem(row, 0, QTableWidgetItem(quantity))
        for column, value in enumerate(values, start=1):
            table.setItem(row, column, _cell(value))
    table.resizeColumnsToContents()
    return table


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
        ("齿宽 b = min(b₁, b₂) (mm)", (pair.pinion_face_width_mm, pair.wheel_face_width_mm)),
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


def _remedies(report: object) -> tuple[str, ...]:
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


class ResultsPanel(QWidget):
    """Tables and verdicts of one design, one tab per group of results."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("results-panel")
        self.setStyleSheet(LEVEL_STYLESHEET)

        self.heading_label = QLabel("尚未计算", self)
        self.heading_label.setObjectName("results-heading")
        self.verdict_label = QLabel(self)
        self.verdict_label.setObjectName("verdict-label")
        self.verdict_label.setWordWrap(True)
        self.remedies_label = QLabel(self)
        self.remedies_label.setObjectName("remedies-label")
        self.remedies_label.setWordWrap(True)
        self.remedies_label.setVisible(False)

        self.tabs = QTabWidget(self)
        self.tabs.setObjectName("results-tabs")
        self.geometry_table = self._add_tab(
            "geometry", "齿轮几何参数", ("项目", "小齿轮", "大齿轮")
        )
        self.pair_table = self._add_tab("pair", "啮合参数", ("项目", "数值"))
        self.forces_table = self._add_tab(
            "forces", "受力分析", ("项目", "分度圆", "节圆")
        )
        self.torque_table = self._add_tab("torque", "转矩与转速", ("项目", "数值"))
        self.bending_table = self._add_tab("bending", "齿根弯曲疲劳", ("项目", "小齿轮", "大齿轮"))
        self.contact_table = self._add_tab("contact", "齿面接触疲劳", ("项目", "数值"))
        self.load_table = self._add_tab("load-factors", "载荷系数", ("项目", "数值"))
        self.tabs.setTabToolTip(self.tabs.indexOf(self.geometry_table), "两个齿轮的几何尺寸")
        self.tabs.setTabToolTip(self.tabs.indexOf(self.pair_table), "齿轮副的啮合几何")
        self.tabs.setTabToolTip(self.tabs.indexOf(self.forces_table), "轮齿受力")
        self.tabs.setTabToolTip(self.tabs.indexOf(self.torque_table), "转矩与转速")
        self.tabs.setTabToolTip(self.tabs.indexOf(self.bending_table), "齿根弯曲疲劳强度校核")
        tooltips = {
            self.contact_table: "齿面接触疲劳强度校核",
            self.load_table: "强度校核用的各载荷系数",
        }
        for table, text in tooltips.items():
            self.tabs.setTabToolTip(self.tabs.indexOf(table), text)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(self.heading_label)
        layout.addWidget(self.verdict_label)
        layout.addWidget(self.remedies_label)
        layout.addWidget(self.tabs, stretch=1)
        self.clear()

    def _add_tab(self, name: str, title: str, headers: Sequence[str]) -> QTableWidget:
        """Add a tab holding a table called *name* and return the table."""
        page = QWidget(self)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(page)
        scroll.setWidgetResizable(True)
        scroll.setObjectName(f"{name}-scroll")
        table = make_table(f"{name}-table", headers, ())
        table.setMinimumWidth(table.columnWidth(0) + 480)
        scroll.setWidget(table)
        page_layout.addWidget(scroll)
        self.tabs.addTab(page, title)
        return table

    def table(self, name: str) -> QTableWidget:
        """Return the table called *name*, for example ``"geometry"``."""
        return self.findChild(QTableWidget, f"{name}-table")

    @staticmethod
    def fill(table: QTableWidget, rows: Sequence[Row]) -> None:
        """Replace the *rows* of a table created by :func:`make_table`."""
        table.setRowCount(len(rows))
        for row, (quantity, values) in enumerate(rows):
            table.setItem(row, 0, QTableWidgetItem(quantity))
            for column, value in enumerate(values, start=1):
                table.setItem(row, column, _cell(value))
        table.resizeColumnsToContents()

    def show_result(self, result: DesignResult) -> None:
        """Fill every table with *result* and show the verdict."""
        pair = result.design.gear_pair
        self.heading_label.setText(
            f"m = {_cell(pair.module_mm).text()} mm，z₁ = {pair.pinion_teeth}，"
            f"z₂ = {pair.wheel_teeth}，a′ = {result.geometry.center_distance_mm:.3f} mm"
        )
        report = result.strength
        self._set_level("ok" if report.satisfied else "fail")
        self.verdict_label.setText(VERDICT_OK if report.satisfied else VERDICT_FAIL)
        remedies = _remedies(report)
        self.remedies_label.setText("\n".join(f"• {text}" for text in remedies))
        self.remedies_label.setVisible(bool(remedies))

        self.fill(self.geometry_table, _gear_rows(result))
        self.fill(self.pair_table, _pair_rows(result))
        self.fill(self.forces_table, _force_rows(result))
        self.fill(self.torque_table, _torque_rows(result))
        self.fill(self.bending_table, _bending_rows(result))
        self.fill(self.contact_table, _contact_rows(result))
        self.fill(self.load_table, _load_rows(result))
        self.setEnabled(True)

    def show_failure(self, message: str) -> None:
        """Show why the calculation stopped instead of a result."""
        self.clear()
        self.heading_label.setText("尚未计算")
        self._set_level("fail")
        self.verdict_label.setText(VERDICT_ERROR)
        self.remedies_label.setText(message)
        self.remedies_label.setVisible(bool(message))
        self.setEnabled(True)

    def _set_level(self, level: str) -> None:
        """Restyle the verdict label after its *level* changed."""
        self.verdict_label.setProperty("level", level)
        self.verdict_label.style().unpolish(self.verdict_label)
        self.verdict_label.style().polish(self.verdict_label)

    def clear(self) -> None:
        """Empty every table and hide the verdict."""
        self.heading_label.setText("尚未计算")
        self.verdict_label.setText("")
        self.remedies_label.setText("")
        self.remedies_label.setVisible(False)
        for name in (
            "geometry",
            "pair",
            "forces",
            "torque",
            "bending",
            "contact",
            "load-factors",
        ):
            self.table(name).setRowCount(0)
        self.setEnabled(False)

    # -- navigation -------------------------------------------------------

    def show_table(self, name: str) -> None:
        """Switch to the tab that holds the table called *name*."""
        scroll = self.findChild(QScrollArea, f"{name}-scroll")
        self.tabs.setCurrentIndex(self.tabs.indexOf(scroll.parentWidget()))
