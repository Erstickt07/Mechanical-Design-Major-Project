"""Result views of the application window: geometry, forces and strength.

The panel only formats a :class:`~src.app.design_run.DesignResult`; every
number comes from the calculation kernel.  Each cell keeps its raw value in
``Qt.UserRole`` so tests and the export can read it back.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import degrees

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

VERDICT_OK = "All checks pass"
VERDICT_FAIL = "A fatigue check fails"
VERDICT_ERROR = "The design could not be calculated"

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
        ("Teeth z", (pinion.teeth, wheel.teeth)),
        ("Profile shift x", (pinion.profile_shift, wheel.profile_shift)),
        ("Reference diameter d (mm)", (pinion.reference_diameter_mm, wheel.reference_diameter_mm)),
        ("Base diameter d_b (mm)", (pinion.base_diameter_mm, wheel.base_diameter_mm)),
        ("Tip diameter d_a (mm)", (pinion.tip_diameter_mm, wheel.tip_diameter_mm)),
        ("Root diameter d_f (mm)", (pinion.root_diameter_mm, wheel.root_diameter_mm)),
        ("Addendum h_a (mm)", (pinion.addendum_mm, wheel.addendum_mm)),
        ("Dedendum h_f (mm)", (pinion.dedendum_mm, wheel.dedendum_mm)),
        ("Reference tooth thickness s (mm)", (pinion.tooth_thickness_mm, wheel.tooth_thickness_mm)),
        (
            "Working pitch diameter d′ (mm)",
            (pinion.working_pitch_diameter_mm, wheel.working_pitch_diameter_mm),
        ),
        (
            "Working tooth thickness s′ (mm)",
            (pinion.working_tooth_thickness_mm, wheel.working_tooth_thickness_mm),
        ),
        (
            "Tip tooth thickness s_a (mm)",
            (pinion.tip_tooth_thickness_mm, wheel.tip_tooth_thickness_mm),
        ),
    ]


def _pair_rows(result: DesignResult) -> list[Row]:
    geometry, pair = result.geometry, result.design.gear_pair
    return [
        ("Transmission ratio u = z₂ / z₁", (geometry.transmission_ratio,)),
        ("Standard centre distance a (mm)", (geometry.standard_center_distance_mm,)),
        ("Working centre distance a′ (mm)", (geometry.center_distance_mm,)),
        (
            "Working pressure angle α′ (°)",
            (degrees(geometry.working_pressure_angle_rad),),
        ),
        ("Centre distance change factor y₀", (geometry.center_distance_change_factor,)),
        ("Addendum reduction factor Δy", (geometry.addendum_reduction_factor,)),
        ("Contact ratio ε_α", (geometry.contact_ratio,)),
        ("Working circular pitch p′ (mm)", (geometry.working_circular_pitch_mm,)),
        ("Radial clearance c (mm)", (geometry.radial_clearance_mm,)),
        ("Face width b = min(b₁, b₂) (mm)", (pair.pinion_face_width_mm, pair.wheel_face_width_mm)),
    ]


def _force_rows(result: DesignResult) -> list[Row]:
    forces: MeshForces = result.forces
    reference, working = forces.reference, forces.working
    return [
        ("Tangential force F_t (N)", (reference.tangential_n, working.tangential_n)),
        ("Radial force F_r (N)", (reference.radial_n, working.radial_n)),
        ("Normal force F_n (N)", (reference.normal_n, working.normal_n)),
        ("Pitch diameter (mm)", (reference.pitch_diameter_mm, working.pitch_diameter_mm)),
        (
            "Pressure angle (°)",
            (degrees(reference.pressure_angle_rad), degrees(working.pressure_angle_rad)),
        ),
    ]


def _torque_rows(result: DesignResult) -> list[Row]:
    forces: MeshForces = result.forces
    return [
        ("Pinion torque T₁ (N·m)", (forces.pinion_torque_nmm / 1000.0,)),
        ("Wheel torque T₂ (N·m)", (forces.wheel_torque_nmm / 1000.0,)),
        ("Pinion speed n₁ (r/min)", (forces.pinion_speed_rpm,)),
        ("Wheel speed n₂ (r/min)", (forces.wheel_speed_rpm,)),
    ]


def _verdict(passed: bool) -> str:
    return "Pass" if passed else "Fail"


def _bending_rows(result: DesignResult) -> list[Row]:
    rows: list[Row] = []
    pinion, wheel = result.strength.bending
    for label, attribute in (
        ("Teeth z", "teeth"),
        ("Profile shift x", "profile_shift"),
        ("Tooth form factor Y_Fa", "y_fa"),
        ("Stress correction factor Y_Sa", "y_sa"),
        ("Contact ratio factor Y_ε", "y_epsilon"),
        ("Stress cycles N", "stress_cycles"),
        ("Life factor K_FN", "life_factor"),
        ("Fatigue limit σ_Flim (MPa)", "fatigue_limit_mpa"),
        ("Safety factor S_F", "safety_factor"),
        ("Allowable stress [σ_F] (MPa)", "allowable_mpa"),
        ("Bending stress σ_F (MPa)", "stress_mpa"),
        ("Margin [σ_F] − σ_F (MPa)", "margin_mpa"),
    ):
        rows.append((label, (getattr(pinion, attribute), getattr(wheel, attribute))))
    rows.append(
        ("Utilisation σ_F / [σ_F] (%)", (100.0 * pinion.utilisation, 100.0 * wheel.utilisation))
    )
    rows.append(("Verdict", (_verdict(pinion.satisfied), _verdict(wheel.satisfied))))
    return rows


def _contact_rows(result: DesignResult) -> list[Row]:
    contact = result.strength.contact
    return [
        ("Zone factor Z_H", (contact.z_h,)),
        ("Elastic coefficient Z_E (MPa^½)", (contact.z_e,)),
        ("Contact ratio factor Z_ε", (contact.z_epsilon,)),
        ("Contact stress σ_H (MPa)", (contact.stress_mpa,)),
        ("Allowable stress, pinion [σ_H]₁ (MPa)", (contact.allowable_mpa[0],)),
        ("Allowable stress, wheel [σ_H]₂ (MPa)", (contact.allowable_mpa[1],)),
        ("Governing gear", (contact.governing_gear,)),
        ("Margin [σ_H] − σ_H (MPa)", (contact.margin_mpa,)),
        ("Utilisation σ_H / [σ_H] (%)", (100.0 * contact.utilisation,)),
        ("Verdict", (_verdict(contact.satisfied),)),
    ]


def _load_rows(result: DesignResult) -> list[Row]:
    report, factors = result.strength, result.strength.load_factors
    return [
        ("Application factor K_A", (factors.application,)),
        ("Dynamic factor K_V", (factors.dynamic,)),
        ("Transverse load factor K_Hα = K_Fα", (factors.contact_transverse,)),
        ("Face load factor K_Hβ", (factors.contact_face,)),
        ("Face load factor K_Fβ", (factors.bending_face,)),
        ("Pitch-line velocity v (m/s)", (report.pitch_line_velocity_m_s,)),
        ("Width ratio φ_d = b / d₁", (report.phi_d,)),
        ("Width over tooth height b / h", (report.width_over_height,)),
    ]


class ResultsPanel(QWidget):
    """Tables and verdicts of one design, one tab per group of results."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("results-panel")
        self.setStyleSheet(LEVEL_STYLESHEET)

        self.heading_label = QLabel("No design calculated", self)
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
        self.geometry_table = self._add_tab("geometry", "Geometry", ("Quantity", "Pinion", "Wheel"))
        self.pair_table = self._add_tab("pair", "Pair", ("Quantity", "Value"))
        self.forces_table = self._add_tab(
            "forces", "Forces", ("Quantity", "Reference circle", "Working pitch circle")
        )
        self.torque_table = self._add_tab("torque", "Torques", ("Quantity", "Value"))
        self.bending_table = self._add_tab("bending", "Bending", ("Quantity", "Pinion", "Wheel"))
        self.contact_table = self._add_tab("contact", "Contact", ("Quantity", "Value"))
        self.load_table = self._add_tab("load-factors", "Load factors", ("Quantity", "Value"))
        self.tabs.setTabToolTip(self.tabs.indexOf(self.geometry_table), "Geometry of each gear")
        self.tabs.setTabToolTip(self.tabs.indexOf(self.pair_table), "Geometry of the pair")
        self.tabs.setTabToolTip(self.tabs.indexOf(self.forces_table), "Tooth forces")
        self.tabs.setTabToolTip(self.tabs.indexOf(self.torque_table), "Torques and speeds")
        self.tabs.setTabToolTip(self.tabs.indexOf(self.bending_table), "Tooth-root bending fatigue")
        tooltips = {
            self.contact_table: "Tooth-flank contact fatigue",
            self.load_table: "Load factors of the check",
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
            f"m = {_cell(pair.module_mm).text()} mm, z₁ = {pair.pinion_teeth}, "
            f"z₂ = {pair.wheel_teeth}, a′ = {result.geometry.center_distance_mm:.3f} mm"
        )
        report = result.strength
        self._set_level("ok" if report.satisfied else "fail")
        self.verdict_label.setText(VERDICT_OK if report.satisfied else VERDICT_FAIL)
        remedies = report.remedies()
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
        self.heading_label.setText("No design calculated")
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
        self.heading_label.setText("No design calculated")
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
