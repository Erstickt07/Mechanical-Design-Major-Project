"""Tests for the CSV and PNG export of one design."""

from __future__ import annotations

import csv
import io
import shutil
import tempfile
import uuid
from pathlib import Path

import pytest
from PIL import Image

from src.app.design_run import run_design
from src.app.export import (
    CSV_HEADERS,
    EXPORT_DPI,
    _lines,
    format_number,
    result_tables_with_input,
    results_csv,
    save_drawing,
    write_results_csv,
)
from src.app.parameters import FIELD_SPECS
from src.app.result_tables import ResultTable
from src.data import default_design_input
from src.viz.drawing import DEFAULT_DRAWING_OPTIONS, gear_pair_figure


@pytest.fixture(scope="module")
def result():
    return run_design(default_design_input())


@pytest.fixture
def out_dir():
    """An empty directory in the system temp folder, removed after the test.

    It is created with the default permissions, unlike ``out_dir``, whose
    private folder cannot be read back under some restricted sessions.
    """
    path = Path(tempfile.gettempdir()) / f"gear-export-{uuid.uuid4().hex}"
    path.mkdir()
    yield path
    shutil.rmtree(path)


def rows_of(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


def test_format_number_keeps_the_precision_and_drops_zeros() -> None:
    assert format_number(2.0) == "2"
    assert format_number(144.91666666666667) == "144.9166667"
    assert format_number(34) == "34"
    assert format_number(True) == "是"
    assert format_number(False) == "否"
    assert format_number("40Cr") == "40Cr"
    assert format_number(None) == ""
    assert format_number(float("nan")) == "nan"


def test_the_csv_starts_with_the_input_and_ends_with_the_verdict(result) -> None:
    lines = rows_of(results_csv(result))
    assert lines[0] == list(CSV_HEADERS)
    tables = result_tables_with_input(result)
    assert (tables[0].name, tables[-1].name) == ("parameters", "verdict")
    assert lines[1] == ["设计参数", FIELD_SPECS[0].label, "数值", format_number(2.0)]
    assert lines[-2][0] == "校核结论"
    verdicts = {line[1]: line[3] for line in lines if line[0] == "校核结论"}
    assert verdicts["齿面接触疲劳校核"] == (
        "通过" if result.strength.contact.satisfied else "不通过"
    )
    assert len(lines) == 1 + sum(
        len(values) for table in tables for _, values in table.rows
    )


def test_the_csv_holds_the_values_of_the_kernel(result) -> None:
    table = {(line[0], line[1], line[2]): line[3] for line in rows_of(results_csv(result))}
    distance = table[("啮合参数", "实际中心距 a′ (mm)", "数值")]
    assert float(distance) == pytest.approx(result.geometry.center_distance_mm, rel=1e-9)
    assert table[("齿轮几何参数", "齿数 z", "小齿轮")] == "34"
    assert table[("齿轮几何参数", "齿数 z", "大齿轮")] == "109"
    assert table[("受力分析", "切向力 F_t (N)", "分度圆")] == format_number(
        result.forces.reference.tangential_n
    )


def test_a_row_with_more_values_than_columns_is_an_error() -> None:
    table = ResultTable("bad", "坏表", ("项目", "数值"), (("一行", (1.0, 2.0)),))
    with pytest.raises(ValueError, match="row '一行' has 2 values"):
        _lines((table,))


def test_the_file_opens_in_excel_with_its_chinese_text(result, out_dir) -> None:
    target = write_results_csv(result, out_dir / "results.csv")
    raw = target.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert "实际中心距" in raw.decode("utf-8-sig")
    assert b"\r\n" in raw


def test_the_png_is_the_drawing_of_the_window(result, out_dir) -> None:
    target = save_drawing(result.layout, out_dir / "drawing.png")
    reference = io.BytesIO()
    gear_pair_figure(result.layout, DEFAULT_DRAWING_OPTIONS).savefig(
        reference, dpi=EXPORT_DPI
    )
    assert target.read_bytes() == reference.getvalue()
    with Image.open(target) as image:
        width, height = image.size
        assert (width, height) == (
            round(10.0 * EXPORT_DPI),
            round(7.0 * EXPORT_DPI),
        )
        assert image.convert("L").getextrema() == (0, 255)
