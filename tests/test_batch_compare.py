"""Tests for batch stage processing and stage comparison."""
from __future__ import annotations

import threading

import numpy as np
import pandas as pd

from conftest import COL, RESID_SUFFIX, make_frame, make_record
from core.batch import batch_missing, batch_outliers, batch_spline
from core.compare import compare_stages
from core.spline import SplineParams
from core.stats import StatsStore, describe_group
from models.records import Registry


def _registry(n: int = 3, rows: int = 120) -> Registry:
    registry = Registry("t")
    for i in range(n):
        registry.add(make_record(make_frame(rows, seed=i), f"s{i}.csv", stage="F"))
    return registry


# ---------------------------------------------------------------- batch
def test_batch_outliers_creates_lineage():
    registry = _registry()
    created, report, replaced = batch_outliers(registry, "IQR", 1.5)
    assert len(created) == 3
    assert replaced == []
    for child in created:
        assert child.stage == "Fo"
        assert child.parent in registry
        assert child.df.shape == child.parent.df.shape
    assert COL["removed"] in report.columns
    assert report[COL["removed"]].sum() >= 0
    assert len(registry.by_stage("Fo")) == 3


def test_batch_outliers_replaces_previous():
    registry = _registry(2)
    batch_outliers(registry, "IQR", 1.5)
    created, report, replaced = batch_outliers(registry, "MAD", 3.5)
    assert len(replaced) == 2
    assert len(registry.by_stage("Fo")) == 2
    assert set(report[COL["method"]]) == {"MAD"}


def test_batch_outliers_cancel_stops():
    registry = _registry(5)
    event = threading.Event()
    event.set()
    created, report, replaced = batch_outliers(registry, "IQR", 1.5,
                                               cancel_event=event)
    assert created == []


def test_batch_missing_from_F_gives_Fm():
    registry = _registry(2)
    created, report, replaced = batch_missing(
        registry, "F", "среднее по колонке", "по столбцу", 0, 0.0
    )
    assert len(created) == 2
    for child in created:
        assert child.stage == "Fm"
        assert child.parent.stage == "F"
    assert report[COL["left"]].sum() >= 0
    assert (report[COL["filled"]] >= 0).all()


def test_batch_missing_from_Fo_gives_Fom():
    registry = _registry(2)
    batch_outliers(registry, "IQR", 1.5)
    created, report, _ = batch_missing(
        registry, "Fo", "медиана по колонке", "по столбцу", 0, 0.0
    )
    assert all(c.stage == "Fom" for c in created)
    assert all(c.parent.stage == "Fo" for c in created)


def test_batch_missing_drop_mode_removes_rows():
    registry = Registry("t")
    frame = make_frame(100, seed=4)
    registry.add(make_record(frame, "d.csv", stage="F"))
    created, report, _ = batch_missing(
        registry, "F", "", "", 0, 0.0, drop_mode="any"
    )
    assert len(created[0].df) <= len(frame)
    assert created[0].df.isna().sum().sum() == 0
    assert str(report[COL["method"]].iloc[0]).startswith("drop")


def test_batch_spline_requires_valid_axis():
    registry = _registry(1)
    source = registry.by_stage("F")[0]
    per_file = {source.full_name: {"x_column": "nope", "columns": ["temp"]}}
    created, report, replaced, warnings, fits = batch_spline(
        registry, per_file, SplineParams()
    )
    assert created == []
    assert warnings
    assert report.empty


def test_batch_spline_creates_fo_and_fits():
    registry = _registry(2)
    per_file = {}
    for source in registry.by_stage("F"):
        per_file[source.full_name] = {
            "x_column": "timestamp",
            "columns": ["temp", "wind"],
        }
    params = SplineParams(criterion="Z-Score", threshold=3.0)
    created, report, replaced, warnings, fits = batch_spline(
        registry, per_file, params, passes=1
    )
    assert len(created) == 2
    assert set(fits) == {r.full_name for r in registry.by_stage("F")}
    assert COL["edge"] in report.columns
    for fit in fits.values():
        assert COL["axis"] in fit.columns
        assert any(c.endswith(RESID_SUFFIX) for c in fit.columns)


def test_batch_spline_passes_two_still_runs():
    registry = _registry(1)
    source = registry.by_stage("F")[0]
    per_file = {source.full_name: {"x_column": "timestamp",
                                   "columns": ["temp"]}}
    created, report, _, warnings, fits = batch_spline(
        registry, per_file, SplineParams(criterion="Z-Score", threshold=3.0),
        passes=2,
    )
    assert len(created) == 1
    assert len(fits) == 1


# ---------------------------------------------------------------- compare
def test_compare_autocomputes_missing_snapshots():
    registry = _registry(2)
    batch_outliers(registry, "IQR", 1.5)
    store = StatsStore()
    comparison, excluded, warnings = compare_stages(registry, store, "F", "Fo")
    assert not comparison.empty
    assert store.get("F") is not None
    assert store.get("Fo") is not None


def test_compare_only_common_columns():
    registry = Registry("t")
    source = make_record(pd.DataFrame({"a": np.arange(50.0),
                                       "b": np.arange(50.0)}),
                         "x.csv", stage="F")
    child = make_record(pd.DataFrame({"a": np.arange(50.0),
                                      "c": np.arange(50.0)}),
                        "x.csv", stage="Fo", parent=source)
    registry.extend([source, child])
    store = StatsStore()
    store.put("F", describe_group(registry, "F"))
    store.put("Fo", describe_group(registry, "Fo"))
    comparison, excluded, warnings = compare_stages(registry, store, "F", "Fo")
    assert set(comparison[COL["column"]]) == {"a"}
    excluded_columns = set(excluded[COL["column"]])
    assert excluded_columns == {"b", "c"}


def test_compare_warns_on_orientation_mismatch():
    registry = Registry("t")
    source = make_record(make_frame(60), "y.csv", stage="F")
    child = make_record(make_frame(60), "y.csv", stage="Fo", parent=source)
    child.transposed = True
    registry.extend([source, child])
    comparison, excluded, warnings = compare_stages(
        registry, StatsStore(), "F", "Fo"
    )
    assert comparison.empty
    assert any("orientation" in w for w in warnings)


def test_compare_delta_and_percent():
    registry = Registry("t")
    frame = make_frame(200, seed=2)
    source = make_record(frame, "z.csv", stage="F")
    registry.add(source)
    batch_outliers(registry, "IQR", 1.5)
    store = StatsStore()
    comparison, excluded, warnings = compare_stages(registry, store, "F", "Fo")
    count_rows = comparison[comparison[COL["indicator"]] == "count"]
    assert not count_rows.empty
    assert (count_rows[COL["delta"]] <= 0).all()
    kurt_rows = comparison[comparison[COL["indicator"]] == COL["kurt"]]
    assert not kurt_rows.empty


def test_compare_same_stage_warns():
    registry = _registry(1)
    comparison, excluded, warnings = compare_stages(
        registry, StatsStore(), "F", "F"
    )
    assert not comparison.empty or warnings


def test_compare_empty_registry_reports_missing_snapshots():
    registry = Registry("t")
    comparison, excluded, warnings = compare_stages(registry, StatsStore(),
                                                    "F", "Fo")
    assert comparison.empty
    assert len(warnings) >= 1
