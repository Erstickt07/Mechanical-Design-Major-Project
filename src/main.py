"""Application entry point: the window, or an export of the assignment design."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from src.app.design_run import DesignFailure, run_design
from src.app.export import save_drawing, write_results_csv
from src.app.main_window import MainWindow
from src.app.messages import describe_failure
from src.data import default_design_input

USAGE = "用法：python -m src.main [--export 目录]"


def _report(message: str, stream) -> None:
    """Print *message*; a windowed executable has no standard streams."""
    if stream is not None:
        print(message, file=stream)


def export_assignment(target: Path) -> int:
    """Write the results and the drawing of the assignment design to *target*.

    Return 0, or 1 when the design cannot be calculated.
    """
    try:
        result = run_design(default_design_input())
    except DesignFailure as error:
        _report(describe_failure(error), sys.stderr)
        return 1
    target.mkdir(parents=True, exist_ok=True)
    _report(str(write_results_csv(result, target / "results.csv")), sys.stdout)
    _report(str(save_drawing(result.layout, target / "drawing.png")), sys.stdout)
    return 0


def main(argv: list[str] | None = None) -> int:
    """Start the GUI, or run the command given on the command line."""
    args = sys.argv[1:] if argv is None else list(argv)
    if args[:1] == ["--export"]:
        if len(args) != 2:
            _report(USAGE, sys.stderr)
            return 2
        return export_assignment(Path(args[1]))
    if args:
        _report(USAGE, sys.stderr)
        return 2
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    window = MainWindow()
    window.show()
    return int(app.exec())


if __name__ == "__main__":
    raise SystemExit(main())
