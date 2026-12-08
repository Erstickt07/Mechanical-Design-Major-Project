"""Application entry point."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from src.app.main_window import MainWindow


def main(argv: list[str] | None = None) -> int:
    """Start the GUI and return the Qt event-loop exit code."""
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    window = MainWindow()
    window.show()
    return int(app.exec())


if __name__ == "__main__":
    raise SystemExit(main())
