"""Parameter input form of the application window.

The panel edits the dotted paths of :mod:`src.app.parameters`; it holds no
rule of its own.  Every edit is checked against the data model and each
offending field is marked with the model's message, so an invalid value is
visible before a calculation is started.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from PySide6.QtCore import Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.app.parameters import (
    FIELD_SPECS,
    SECTIONS,
    FieldError,
    FieldSpec,
    collect_errors,
    design_values,
)
from src.core import StrengthOptions
from src.data import GearDesignInput, default_design_input

__all__ = ["InputPanel", "format_value"]

#: Colour of an invalid editor border and of the error text.
ERROR_COLOR = "#b3261e"

#: Stylesheet of the panel; the ``invalid`` property is set on an editor
#: whose value breaks a rule of the data model.
PANEL_STYLESHEET = f"""
QLineEdit[invalid="true"] {{
    border: 1px solid {ERROR_COLOR};
}}
QLabel[level="error"] {{
    color: {ERROR_COLOR};
}}
"""


def format_value(value: object) -> str:
    """Text shown in an editor for a plain *value*."""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.10g}"
    return str(value)


class InputPanel(QWidget):
    """Form with one editor per parameter of the design.

    ``values_changed`` is emitted on every edit and ``calculate_requested``
    by the *Calculate* button and its shortcut.
    """

    values_changed = Signal()
    calculate_requested = Signal()

    def __init__(
        self,
        design: GearDesignInput | None = None,
        options: StrengthOptions | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("input-panel")
        self.setStyleSheet(PANEL_STYLESHEET)
        if design is None:
            design = default_design_input()

        self._editors: dict[str, QWidget] = {}
        self._error_labels: dict[str, QLabel] = {}
        self._live_errors: tuple[FieldError, ...] = ()
        self._run_errors: tuple[FieldError, ...] = ()

        heading = QLabel("Parameters", self)
        heading.setObjectName("panel-heading")
        self.message_label = QLabel(self)
        self.message_label.setObjectName("form-message")
        self.message_label.setProperty("level", "error")
        self.message_label.setWordWrap(True)
        self.message_label.setVisible(False)

        self.calculate_button = QPushButton("Calculate", self)
        self.calculate_button.setObjectName("calculate-button")
        self.calculate_button.clicked.connect(self.calculate_requested)
        # F5 belongs to the window, so that it also works while the panel is
        # hidden; Return starts a calculation from any editor of the form.
        for key in ("Return", "Enter"):
            QShortcut(QKeySequence(key), self, self.calculate_requested)
        self.reset_button = QPushButton("Reset to assignment", self)
        self.reset_button.setObjectName("reset-button")
        self.reset_button.clicked.connect(self.reset)

        buttons = QHBoxLayout()
        buttons.addWidget(self.calculate_button)
        buttons.addWidget(self.reset_button)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.addWidget(heading)
        outer.addWidget(self.message_label)
        outer.addWidget(self._build_form())
        outer.addLayout(buttons)

        self.set_design(design, options)

    # -- construction -----------------------------------------------------

    def _build_form(self) -> QWidget:
        scroll = QScrollArea(self)
        scroll.setObjectName("form-scroll")
        scroll.setWidgetResizable(True)
        body = QWidget(scroll)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        for section in SECTIONS:
            layout.addWidget(self._build_section(section, body))
        layout.addStretch(1)
        scroll.setWidget(body)
        return scroll

    def _build_section(self, section: str, parent: QWidget) -> QWidget:
        box = QGroupBox(section, parent)
        box.setObjectName(f"section-{section.lower().replace(' ', '-')}")
        form = QFormLayout(box)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        for spec in FIELD_SPECS:
            if spec.section != section:
                continue
            editor = self._build_editor(spec, box)
            error_label = QLabel(box)
            error_label.setObjectName(f"{spec.path}.error")
            error_label.setProperty("level", "error")
            error_label.setWordWrap(True)
            error_label.setVisible(False)
            self._editors[spec.path] = editor
            self._error_labels[spec.path] = error_label
            form.addRow(spec.label, self._stack(editor, error_label, box))
        return box

    def _build_editor(self, spec: FieldSpec, parent: QWidget) -> QWidget:
        if spec.choices is not None:
            editor = QComboBox(parent)
            for label, value in spec.choices:
                editor.addItem(label, value)
            editor.currentIndexChanged.connect(self._on_edited)
        elif spec.kind is bool:
            editor = QCheckBox(parent)
            editor.toggled.connect(self._on_edited)
        else:
            editor = QLineEdit(parent)
            editor.textChanged.connect(self._on_edited)
        editor.setObjectName(spec.path)
        return editor

    @staticmethod
    def _stack(editor: QWidget, error_label: QLabel, parent: QWidget) -> QWidget:
        """Column holding the editor above its message, keeping the rows aligned."""
        column = QWidget(parent)
        column_layout = QVBoxLayout(column)
        column_layout.setContentsMargins(0, 0, 0, 0)
        column_layout.setSpacing(2)
        column_layout.addWidget(editor)
        column_layout.addWidget(error_label)
        return column

    # -- values -----------------------------------------------------------

    def values(self) -> dict[str, object]:
        """Return the plain value of every field, invalid text included."""
        return {
            path: self._read(self._editors[path]) for path in self._editors
        }

    def set_values(self, values: Mapping[str, object]) -> None:
        """Show *values* without emitting :attr:`values_changed`."""
        for path, editor in self._editors.items():
            editor.blockSignals(True)
            try:
                self._write(editor, values[path])
            finally:
                editor.blockSignals(False)
        self._refresh()

    def set_design(
        self,
        design: GearDesignInput,
        options: StrengthOptions | None = None,
    ) -> None:
        """Show a validated *design* and its check *options*."""
        self.set_values(design_values(design, options))

    def reset(self) -> None:
        """Return every field to the assignment values."""
        self.set_design(default_design_input())
        self.values_changed.emit()

    def editor(self, path: str) -> QWidget:
        """Return the editor of the field at *path*."""
        return self._editors[path]

    def set_text(self, path: str, text: str) -> None:
        """Type *text* into a text field as the user would."""
        self._editors[path].setText(text)  # type: ignore[attr-defined]

    @staticmethod
    def _read(editor: QWidget) -> object:
        if isinstance(editor, QComboBox):
            return editor.currentData()
        if isinstance(editor, QCheckBox):
            return editor.isChecked()
        return editor.text()

    @staticmethod
    def _write(editor: QWidget, value: object) -> None:
        if isinstance(editor, QComboBox):
            index = editor.findData(value)
            if index < 0:
                # A value outside the choices (a design from a script) is
                # shown as it is, so nothing is changed behind the user's back.
                editor.addItem(format_value(value), value)
                index = editor.count() - 1
            editor.setCurrentIndex(index)
        elif isinstance(editor, QCheckBox):
            editor.setChecked(bool(value))
        else:
            editor.setText(format_value(value))

    # -- validation -------------------------------------------------------

    def _on_edited(self, *args: object) -> None:
        # Messages of a finished run describe values that are no longer shown.
        self._run_errors = ()
        self._live_errors = collect_errors(self.values())
        self._refresh()
        self.values_changed.emit()

    def set_run_errors(self, errors: Sequence[FieldError]) -> None:
        """Show *errors* reported by a calculation run next to the live ones."""
        self._run_errors = tuple(errors)
        self._refresh()

    def invalid_paths(self) -> tuple[str, ...]:
        """Paths of the fields that currently show an error."""
        return tuple(path for path, label in self._error_labels.items() if not label.isHidden())

    def error_text(self) -> str:
        """Every message of the form, one per line; empty when it is valid."""
        return self.message_label.text()

    def _refresh(self) -> None:
        errors = (*self._live_errors, *self._run_errors)
        by_path: dict[str, FieldError] = {}
        for error in errors:
            if error.path is not None and error.path not in by_path:
                by_path[error.path] = error
        for path, label in self._error_labels.items():
            error = by_path.get(path)
            label.setText(error.message if error else "")
            label.setVisible(error is not None)
            editor = self._editors[path]
            editor.setProperty("invalid", error is not None)
            editor.setToolTip(str(error) if error is not None else "")
            # Re-apply the stylesheet now that the property has changed.
            editor.style().unpolish(editor)
            editor.style().polish(editor)
        text = "\n".join(str(error) for error in errors)
        self.message_label.setText(text)
        self.message_label.setVisible(bool(text))
        self.calculate_button.setEnabled(not errors)
