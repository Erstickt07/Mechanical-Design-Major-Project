"""Tests for the worker thread that keeps the window responsive."""

from __future__ import annotations

from src.app.design_run import DesignFailure
from src.app.design_worker import DesignWorker
from src.data import default_design_input


def test_worker_emits_the_result_of_a_successful_run(qt_app, monkeypatch) -> None:
    outcome = object()
    monkeypatch.setattr("src.app.design_worker.run_design", lambda *args, **kwargs: outcome)
    worker = DesignWorker(default_design_input())
    seen: list[object] = []
    worker.done.connect(seen.append)

    worker.run()

    assert seen == [outcome]


def test_worker_reports_a_failed_run_instead_of_losing_it(qt_app, monkeypatch) -> None:
    def fail(*args, **kwargs):
        raise DesignFailure("geometry", ValueError("module too small"))

    monkeypatch.setattr("src.app.design_worker.run_design", fail)
    worker = DesignWorker(default_design_input())
    seen: list[object] = []
    worker.done.connect(seen.append)

    worker.run()

    assert len(seen) == 1
    assert isinstance(seen[0], DesignFailure)
    assert seen[0].stage == "geometry"
