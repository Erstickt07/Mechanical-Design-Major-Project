"""Run a design in a worker thread so that the window stays responsive."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QWidget

from src.app.design_run import run_design
from src.core import StrengthOptions
from src.data import GearDesignInput

__all__ = ["DesignWorker"]


class DesignWorker(QThread):
    """Thread that calculates one design.

    ``done`` carries the :class:`DesignResult`, or the exception that ended
    the run.  It is emitted before ``finished``, so a slot connected to
    ``done`` always sees a thread that is still running.
    """

    done = Signal(object)

    def __init__(
        self,
        design: GearDesignInput,
        options: StrengthOptions | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.design = design
        self.options = options

    def run(self) -> None:  # noqa: D102 - QThread override
        try:
            outcome: object = run_design(self.design, self.options)
        except Exception as exc:  # reported to the window, never lost in a thread
            outcome = exc
        self.done.emit(outcome)
