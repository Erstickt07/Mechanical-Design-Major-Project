"""Export of one design to files: the results in CSV, the drawing in PNG.

The module is free of Qt.  The CSV holds the same rows as the results
page of the window, one line per value, and the parameters of the form
before them, so the file is a complete record of the design.  The file is
written as UTF-8 with a byte order mark, which lets Excel open the
Chinese text without choosing an encoding.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from pathlib import Path

from src.app.design_run import DesignResult
from src.app.messages import display_value
from src.app.parameters import FIELD_SPECS, design_values
from src.app.result_tables import ResultTable, result_tables
from src.viz.drawing import DEFAULT_DRAWING_OPTIONS, DrawingOptions, gear_pair_figure
from src.viz.placement import MeshingLayout

__all__ = [
    "CSV_HEADERS",
    "EXPORT_DPI",
    "format_number",
    "results_csv",
    "result_tables_with_input",
    "save_drawing",
    "write_results_csv",
]

#: Column headings of the CSV file.
CSV_HEADERS: tuple[str, ...] = ("类别", "项目", "对象", "数值")

#: Resolution of the exported drawing in dots per inch.  The window shows
#: the same figure at 100 dpi; the export has the same content in twice
#: the number of pixels, so it stays sharp when printed.
EXPORT_DPI = 200


def format_number(value: object) -> str:
    """Return *value* as text for a file: full precision, no trailing zeros."""
    if isinstance(value, bool):
        return "是" if value else "否"
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return str(value)
    text = f"{value:.10g}"
    return {"inf": "inf", "-inf": "-inf", "nan": "nan"}.get(text, text)


def result_tables_with_input(result: DesignResult) -> tuple[ResultTable, ...]:
    """Return the tables of the CSV: the input parameters, the results, the verdict."""
    values = design_values(result.design, result.options)
    parameters = tuple(
        (spec.label, (display_value(spec.path, values[spec.path]),))
        for spec in FIELD_SPECS
    )
    report = result.strength
    verdict_rows: list[tuple[str, tuple[object, ...]]] = [
        ("齿面接触疲劳校核", ("通过" if report.contact.satisfied else "不通过",)),
    ]
    for item in report.bending:
        label = "小齿轮" if item.gear == "pinion" else "大齿轮"
        verdict_rows.append(
            (f"{label}齿根弯曲疲劳校核", ("通过" if item.satisfied else "不通过",))
        )
    verdict_rows.extend(("调整建议", (text,)) for text in report.remedies(language="zh"))
    return (
        ResultTable("parameters", "设计参数", ("项目", "数值"), parameters),
        *result_tables(result),
        ResultTable("verdict", "校核结论", ("项目", "数值"), tuple(verdict_rows)),
    )


def _lines(tables: Sequence[ResultTable]) -> list[list[str]]:
    lines: list[list[str]] = []
    for table in tables:
        for quantity, values in table.rows:
            names = table.headers[1:]
            if len(values) != len(names):
                raise ValueError(
                    f"table {table.name!r} has {len(names)} value columns "
                    f"but the row {quantity!r} has {len(values)} values"
                )
            lines.extend(
                [table.title, quantity, name, format_number(value)]
                for name, value in zip(names, values, strict=True)
            )
    return lines


def results_csv(result: DesignResult) -> str:
    """Return the whole design *result* as CSV text."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(CSV_HEADERS)
    writer.writerows(_lines(result_tables_with_input(result)))
    return buffer.getvalue()


def write_results_csv(result: DesignResult, path: str | Path) -> Path:
    """Write the CSV text of *result* to *path* and return it."""
    target = Path(path)
    target.write_bytes(results_csv(result).encode("utf-8-sig"))
    return target


def save_drawing(
    layout: MeshingLayout,
    path: str | Path,
    options: DrawingOptions = DEFAULT_DRAWING_OPTIONS,
    *,
    dpi: int = EXPORT_DPI,
) -> Path:
    """Draw *layout* as the window shows it and save it to *path* as PNG."""
    figure = gear_pair_figure(layout, options)
    try:
        figure.savefig(path, dpi=dpi)
    finally:
        figure.clear()
    return Path(path)
