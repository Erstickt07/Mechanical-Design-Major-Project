"""Results panel of the application window."""

from dataclasses import replace

from PySide6.QtCore import Qt

from src.app.design_run import run_design
from src.app.results_panel import VERDICT_FAIL, VERDICT_OK, ResultsPanel
from src.core.strength import StrengthOptions
from src.data.defaults import DEFAULT_GEAR_PAIR, default_design_input

USER = Qt.ItemDataRole.UserRole


def row_labels(panel, name):
    """Return the quantity text of every row of the table called *name*."""
    table = panel.table(name)
    return [table.item(row, 0).text() for row in range(table.rowCount())]


def table_values(panel, name):
    """Return the raw values of the data columns of the table called *name*."""
    table = panel.table(name)
    return [
        [table.item(row, column).data(USER) for column in range(1, table.columnCount())]
        for row in range(table.rowCount())
    ]


def named_values(panel, name):
    """Return ``{quantity: values}`` of the table called *name*."""
    return dict(zip(row_labels(panel, name), table_values(panel, name), strict=True))


def test_default_result_fills_every_table(qt_app):
    panel = ResultsPanel()
    result = run_design(default_design_input())

    panel.show_result(result)

    assert panel.isEnabled()
    assert "144.917" in panel.heading_label.text()
    assert "z₁ = 34" in panel.heading_label.text()
    assert panel.verdict_label.text() == VERDICT_OK
    assert panel.verdict_label.property("level") == "ok"
    assert not panel.remedies_label.isVisibleTo(panel)

    geometry = named_values(panel, "geometry")
    assert geometry["Teeth z"] == [DEFAULT_GEAR_PAIR.pinion_teeth, DEFAULT_GEAR_PAIR.wheel_teeth]
    assert geometry["Reference diameter d (mm)"] == [
        result.geometry.pinion.reference_diameter_mm,
        result.geometry.wheel.reference_diameter_mm,
    ]
    assert geometry["Tip tooth thickness s_a (mm)"] == [
        result.geometry.pinion.tip_tooth_thickness_mm,
        result.geometry.wheel.tip_tooth_thickness_mm,
    ]

    pair = named_values(panel, "pair")
    assert pair["Working centre distance a′ (mm)"] == [result.geometry.center_distance_mm]
    assert pair["Contact ratio ε_α"] == [result.geometry.contact_ratio]

    forces = named_values(panel, "forces")
    assert forces["Tangential force F_t (N)"] == [
        result.forces.reference.tangential_n,
        result.forces.working.tangential_n,
    ]
    torques = named_values(panel, "torque")
    assert torques["Pinion torque T₁ (N·m)"] == [result.forces.pinion_torque_nmm / 1000.0]

    bending = named_values(panel, "bending")
    assert bending["Bending stress σ_F (MPa)"] == [
        result.strength.pinion_bending.stress_mpa,
        result.strength.wheel_bending.stress_mpa,
    ]
    assert bending["Verdict"] == ["Pass", "Pass"]

    contact = named_values(panel, "contact")
    assert contact["Contact stress σ_H (MPa)"] == [result.strength.contact.stress_mpa]
    assert contact["Governing gear"] == [result.strength.contact.governing_gear]
    assert contact["Verdict"] == ["Pass"]

    loads = named_values(panel, "load-factors")
    assert loads["Dynamic factor K_V"] == [result.strength.load_factors.dynamic]


def test_numbers_are_shown_with_their_raw_value(qt_app):
    panel = ResultsPanel()
    result = run_design(default_design_input())

    panel.show_result(result)

    cell = panel.table("geometry").item(2, 1)
    assert cell.text() == "68"
    assert cell.data(USER) == result.geometry.pinion.reference_diameter_mm
    assert not (cell.flags() & Qt.ItemFlag.ItemIsEditable)


def test_stress_cycles_are_shown_in_scientific_notation(qt_app):
    panel = ResultsPanel()
    result = run_design(default_design_input())

    panel.show_result(result)

    cycles = panel.table("bending").item(row_labels(panel, "bending").index("Stress cycles N"), 1)
    assert cycles.text() == f"{result.strength.pinion_bending.stress_cycles:.4e}"
    assert cycles.data(USER) == result.strength.pinion_bending.stress_cycles


def test_failed_contact_check_shows_the_verdict_and_remedies(qt_app):
    panel = ResultsPanel()
    options = replace(StrengthOptions(), contact_safety_factor=1.2)

    panel.show_result(run_design(default_design_input(), options))

    assert panel.verdict_label.text() == VERDICT_FAIL
    assert panel.verdict_label.property("level") == "fail"
    assert panel.remedies_label.isVisibleTo(panel)
    assert panel.remedies_label.text().startswith("• Contact fatigue fails")
    assert named_values(panel, "contact")["Verdict"] == ["Fail"]
    assert named_values(panel, "bending")["Verdict"] == ["Pass", "Pass"]


def test_failed_bending_check_marks_each_gear(qt_app):
    design = default_design_input()
    design = replace(
        design,
        operating_conditions=replace(design.operating_conditions, power_kw=60.0),
    )
    panel = ResultsPanel()

    panel.show_result(run_design(design))

    assert named_values(panel, "bending")["Verdict"] == ["Fail", "Fail"]
    remedies = run_design(design).strength.remedies()
    assert panel.remedies_label.text().count("\n") + 1 == len(remedies)


def test_clear_empties_the_tables(qt_app):
    panel = ResultsPanel()
    panel.show_result(run_design(default_design_input()))

    panel.clear()

    assert panel.heading_label.text() == "No design calculated"
    assert panel.table("geometry").rowCount() == 0
    assert not panel.isEnabled()


def test_show_table_switches_to_the_tab_holding_the_table(qt_app):
    panel = ResultsPanel()

    panel.show_table("bending")

    assert panel.tabs.tabText(panel.tabs.currentIndex()) == "Bending"
    assert panel.table("bending").isVisibleTo(panel.tabs.currentWidget())
