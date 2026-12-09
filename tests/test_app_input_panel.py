"""Tests for the parameter input panel."""

from __future__ import annotations

from dataclasses import replace

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QCheckBox, QComboBox, QGroupBox, QLineEdit

from src.app.input_panel import InputPanel
from src.app.parameters import SECTIONS, FieldError, build_design, design_values
from src.core import StrengthOptions
from src.data import default_design_input


def make_panel(qt_app) -> InputPanel:
    panel = InputPanel()
    panel.show()
    qt_app.processEvents()
    return panel


def test_panel_edits_every_registered_field(qt_app) -> None:
    panel = InputPanel()
    editors = panel.findChildren(QLineEdit) + panel.findChildren(QComboBox)
    editors += panel.findChildren(QCheckBox)
    names = {editor.objectName() for editor in editors}
    assert names == set(design_values(default_design_input()))
    assert panel.calculate_button.text() == "计算"
    assert panel.calculate_button.shortcut().isEmpty()


def test_panel_shows_the_assignment_and_builds_it_back(qt_app) -> None:
    panel = make_panel(qt_app)
    assert set(panel.values()) == set(design_values(default_design_input()))
    assert panel.editor("gear_pair.module_mm").text() == "2"
    design, options = build_design(panel.values())
    assert design.gear_pair == default_design_input().gear_pair
    assert options.load_condition == "uniform"
    assert panel.error_text() == ""
    assert panel.invalid_paths() == ()
    assert panel.message_label.isHidden()
    assert panel.message_label.text() == ""


def test_typing_a_value_emits_and_marks_invalid_fields(qt_app) -> None:
    panel = make_panel(qt_app)
    changes: list[int] = []
    panel.values_changed.connect(lambda: changes.append(1))

    panel.set_text("gear_pair.module_mm", "2.5")
    assert changes == [1]
    assert panel.values()["gear_pair.module_mm"] == "2.5"
    assert panel.error_text() == ""
    assert panel.calculate_button.isEnabled()

    panel.set_text("gear_pair.module_mm", "abc")
    panel.set_text("gear_pair.pinion_teeth", "-3")
    assert changes == [1, 1, 1]
    assert panel.invalid_paths() == (
        "gear_pair.module_mm",
        "gear_pair.pinion_teeth",
    )
    assert "模数 m (mm): 必须是数字，当前为“abc”" in panel.error_text()
    assert panel.editor("gear_pair.module_mm").property("invalid") is True
    assert panel.editor("gear_pair.module_mm").toolTip()
    assert not panel.editor("gear_pair.wheel_teeth").property("invalid")
    assert not panel.message_label.isHidden()
    assert not panel.calculate_button.isEnabled()


def test_choices_and_checkboxes_round_trip(qt_app) -> None:
    panel = make_panel(qt_app)
    combo = panel.editor("options.load_condition")
    assert isinstance(combo, QComboBox)
    combo.setCurrentIndex(combo.findData("heavy_impact"))
    check = panel.editor("options.speed_increasing")
    assert isinstance(check, QCheckBox)
    check.setChecked(True)
    assert panel.values()["options.load_condition"] == "heavy_impact"
    assert panel.values()["options.speed_increasing"] is True
    assert panel.error_text() == ""

    panel.set_design(default_design_input())
    assert combo.currentData() == "uniform"
    assert not check.isChecked()


def test_material_and_heat_treatment_are_chosen_from_lists(qt_app) -> None:
    panel = make_panel(qt_app)
    material = panel.editor("pinion_material.name")
    treatment = panel.editor("pinion_material.heat_treatment")
    assert isinstance(material, QComboBox) and isinstance(treatment, QComboBox)
    material.setCurrentIndex(material.findData("V_alloy_steel"))
    treatment.setCurrentIndex(treatment.findData("氮化"))
    panel.set_text("pinion_material.hardness_hbs", "300")
    assert panel.error_text() == ""
    design, _ = build_design(panel.values())
    assert design.pinion_material.name == "V_alloy_steel"
    assert design.pinion_material.heat_treatment == "氮化"
    assert design.pinion_material.hardness_hbs == pytest.approx(300.0)
    assert isinstance(panel.editor("pinion_material.hardness_hbs"), QLineEdit)


def test_a_value_outside_the_choices_is_kept_as_entered(qt_app) -> None:
    panel = make_panel(qt_app)
    design = default_design_input()
    design = replace(
        design, wheel_material=replace(design.wheel_material, name="42CrMo")
    )
    panel.set_design(design)
    material = panel.editor("wheel_material.name")
    assert panel.values()["wheel_material.name"] == "42CrMo"
    assert "42CrMo" in material.itemText(material.currentIndex())


def test_run_errors_are_shown_until_the_form_is_edited(qt_app) -> None:
    panel = make_panel(qt_app)
    panel.set_run_errors(
        (FieldError("gear_pair.pinion_profile_shift", "pinion_profile_shift", "pointed tip"),)
    )
    assert panel.invalid_paths() == ("gear_pair.pinion_profile_shift",)
    assert panel.error_text() == "小齿轮变位系数 x₁: pointed tip"
    assert not panel.calculate_button.isEnabled()

    panel.set_text("gear_pair.pinion_profile_shift", "0.4")
    assert panel.invalid_paths() == ()
    assert panel.error_text() == ""
    assert panel.calculate_button.isEnabled()


def test_an_unattributed_run_error_only_fills_the_banner(qt_app) -> None:
    panel = make_panel(qt_app)
    panel.set_run_errors((FieldError(None, "profile", "root fillet does not fit"),))
    assert panel.invalid_paths() == ()
    assert panel.error_text() == "profile: root fillet does not fit"
    panel.set_run_errors(())
    assert panel.error_text() == ""


def test_reset_restores_the_assignment(qt_app) -> None:
    panel = make_panel(qt_app)
    assignment = panel.values()
    changes: list[int] = []
    panel.values_changed.connect(lambda: changes.append(1))
    panel.set_text("gear_pair.module_mm", "3")
    panel.set_design(default_design_input(), StrengthOptions())  # no signal
    assert changes == [1]

    panel.set_text("gear_pair.module_mm", "3")
    panel.reset_button.click()
    assert changes == [1, 1, 1]
    assert panel.values() == assignment


def test_calculate_button_requests_a_calculation(qt_app) -> None:
    panel = make_panel(qt_app)
    requests: list[int] = []
    panel.calculate_requested.connect(lambda: requests.append(1))
    panel.calculate_button.click()
    assert requests == [1]


def test_the_form_is_shown_in_chinese_with_ascii_object_names(qt_app) -> None:
    panel = make_panel(qt_app)

    assert panel.findChild(QGroupBox, "section-gear-pair").title() == "齿轮副基本参数"
    assert panel.findChild(QGroupBox, "section-strength-check").title() == "强度校核参数"
    assert {box.title() for box in panel.findChildren(QGroupBox)} == set(SECTIONS)
    assert panel.calculate_button.text() == "计算"
    assert panel.reset_button.text() == "恢复课程设计默认值"
    # The identifiers of the fields stay ASCII, so tests and scripts can find them.
    assert all(path.isascii() for path in design_values(default_design_input()))
