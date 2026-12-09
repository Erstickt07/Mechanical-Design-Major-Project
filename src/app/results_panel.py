"""Result views of the application window: geometry, forces and strength.

The panel only formats a :class:`~src.app.design_run.DesignResult`; the rows
come from :mod:`src.app.result_tables`, so the window and the CSV export show
the same quantities.  Each cell keeps its raw value in ``Qt.UserRole`` so
tests can read it back.
"""

from __future__ import annotations

from collections.abc import Sequence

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
from src.app.result_tables import (
    EMPTY_TABLES,
    ResultTable,
    Row,
    remedies,
    result_tables,
)

__all__ = ["ResultsPanel"]

#: Tooltips of the tabs that differ from their title.
TOOLTIPS: dict[str, str] = {
    "geometry": "两个齿轮的几何尺寸",
    "pair": "齿轮副的啮合几何",
    "forces": "轮齿受力",
    "bending": "齿根弯曲疲劳强度校核",
    "contact": "齿面接触疲劳强度校核",
    "load-factors": "强度校核用的各载荷系数",
}

VERDICT_OK = "疲劳校核通过"
VERDICT_FAIL = "疲劳校核不通过"
VERDICT_ERROR = "该设计无法计算"

LEVEL_STYLESHEET = """
QLabel[level="ok"] { color: #1e7d32; font-weight: bold; }
QLabel[level="fail"] { color: #b3261e; font-weight: bold; }
"""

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
        self._tables: dict[str, QTableWidget] = {}
        for table in EMPTY_TABLES:
            self._tables[table.name] = self._add_tab(table)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(self.heading_label)
        layout.addWidget(self.verdict_label)
        layout.addWidget(self.remedies_label)
        layout.addWidget(self.tabs, stretch=1)
        self.clear()

    def _add_tab(self, spec: ResultTable) -> QTableWidget:
        """Add a tab holding the table described by *spec* and return the table."""
        name = spec.name
        page = QWidget(self)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(page)
        scroll.setWidgetResizable(True)
        scroll.setObjectName(f"{name}-scroll")
        table = make_table(f"{name}-table", spec.headers, ())
        table.setMinimumWidth(table.columnWidth(0) + 480)
        scroll.setWidget(table)
        page_layout.addWidget(scroll)
        index = self.tabs.addTab(page, spec.title)
        self.tabs.setTabToolTip(index, TOOLTIPS.get(name, spec.title))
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
        suggestions = remedies(report)
        self.remedies_label.setText("\n".join(f"• {text}" for text in suggestions))
        self.remedies_label.setVisible(bool(suggestions))

        for table in result_tables(result):
            self.fill(self._tables[table.name], table.rows)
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
        for table in self._tables.values():
            table.setRowCount(0)
        self.setEnabled(False)

    # -- navigation -------------------------------------------------------

    def show_table(self, name: str) -> None:
        """Switch to the tab that holds the table called *name*."""
        scroll = self.findChild(QScrollArea, f"{name}-scroll")
        self.tabs.setCurrentIndex(self.tabs.indexOf(scroll.parentWidget()))
