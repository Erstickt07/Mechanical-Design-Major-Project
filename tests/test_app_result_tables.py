"""Tests for the rows shared by the results page and the CSV export."""

from __future__ import annotations

from src.app.design_run import run_design
from src.app.result_tables import EMPTY_TABLES, result_tables
from src.data import default_design_input


def test_the_tables_follow_the_page_in_order() -> None:
    tables = result_tables(run_design(default_design_input(), with_drawing=False))
    assert tuple(table.name for table in tables) == tuple(
        table.name for table in EMPTY_TABLES
    )
    for table, empty in zip(tables, EMPTY_TABLES, strict=True):
        assert (table.title, table.headers) == (empty.title, empty.headers)
        assert table.rows
        assert all(len(values) == len(table.headers) - 1 for _, values in table.rows)


def test_the_rows_carry_the_raw_values_of_the_kernel() -> None:
    result = run_design(default_design_input(), with_drawing=False)
    tables = {table.name: table.rows for table in result_tables(result)}
    rows = dict(tables["pair"])
    assert rows["实际中心距 a′ (mm)"] == (result.geometry.center_distance_mm,)
    assert rows["重合度 ε_α"] == (result.geometry.contact_ratio,)
    geometry = dict(tables["geometry"])
    assert geometry["齿数 z"] == (
        result.geometry.pinion.teeth,
        result.geometry.wheel.teeth,
    )
