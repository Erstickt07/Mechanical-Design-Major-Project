"""Application shell that hosts the gear-pair drawing."""

from __future__ import annotations

from PySide6.QtWidgets import QMainWindow, QWidget

from src.core import gear_pair_geometry
from src.data import DEFAULT_GEAR_PAIR
from src.viz.canvas import GearDrawingCanvas
from src.viz.placement import MeshingLayout, meshing_layout


def default_layout() -> MeshingLayout:
    """Build the layout of the design assignment pair."""
    return meshing_layout(gear_pair_geometry(DEFAULT_GEAR_PAIR))


class MainWindow(QMainWindow):
    """Window whose central widget is the gear-pair canvas."""

    def __init__(
        self,
        layout: MeshingLayout | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Spur Gear Pair")
        self.resize(1100, 720)

        self.canvas = GearDrawingCanvas(layout or default_layout(), parent=self)
        self.setCentralWidget(self.canvas)
        centre_distance = self.canvas.layout.center_distance_mm
        self.statusBar().showMessage(
            f"Centre distance a′ = {centre_distance:.3f} mm"
        )


__all__ = ["MainWindow", "default_layout"]
