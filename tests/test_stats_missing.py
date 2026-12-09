"""Tests for statistics, missing-value diagnostics and record models."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from conftest import COL, make_frame, make_record
from core.missing import analyze_record, analyze_registry, missing_mask
from core.stats import StatsStore, describe_group, describe_record
from models.records import Registry, TableRecord


# ---------------------------------------------------------------- records
def test_record_equality_does_not_raise():
    record = make_record(make_frame(20))
    other = make_record(make_frame(20))
    assert (record == other) is False or record != other
    assert record is record


def test_display_and_full_name(tmp_path: Path):
    record = TableRecord(source_path=tmp_path / "s" / "file.csv", sheet="Sheet1")
    assert record.display_name == "file.csv [Sheet1]"
    assert "Sheet1" in record.full_name


def test_flat_name_and_mirror(tmp_path: Path):
    root = tmp_path / "data"
    record = TableRecord(source_path=root / "region" / "2024" / "a.csv",
                         sheet="L1")
    assert record.flat_name(root) == "region_2024_a_L1.csv"
    assert record.mirror_relpath(root).as_posix() == "region/2024/a_L1.csv"


def test_registry_replace_or_add_returns_old():
    parent = make_record(make_frame(10), "p.csv", stage="F")
    registry = Registry("t")
    registry.add(parent)
    first = make_record(make_frame(10), "p.csv", stage="Fo", parent=parent)
    assert registry.replace_or_add(first) is None
    second = make_record(make_frame(10), "p.csv", stage="Fo", parent=parent)
    assert registry.replace_or_add(second) is first
    assert len(registry.by_stage("Fo")) == 1


def test_registry_descendants_cascade():
    root = make_record(make_frame(10), "r.csv", stage="F")
    fo = make_record(make_frame(10), "r.csv", stage="Fo", parent=root)
    fom = make_record(make_frame(10), "r.csv", stage="Fom", parent=fo)
    other = make_record(make_frame(10), "o.csv", stage="F")
    registry = Registry("t")
    registry.extend([root, fo, fom, other])
    assert set(id(r) for r in registry.descendants(root)) == {id(fo), id(fom)}
    assert registry.descendants(other) == []
    assert fom.root_record() is root


# ---------------------------------------------------------------- stats
def test_describe_numeric_fields_present():
    record = make_record(make_frame(150))
    df = describe_record(record)
    for name in ("count", "mean", "std", "min", "max", COL["median"],
                 COL["q25"], COL["q75"], COL["skew"], COL["kurt"]):
        assert name in df.columns
    temp_row = df[df[COL["column"]] == "temp"].iloc[0]
    assert temp_row[COL["dtype"]] == "numeric"


def test_describe_categorical_fields_present():
    record = make_record(make_frame(150))
    df = describe_record(record)
    status_row = df[df[COL["column"]] == "status"].iloc[0]
    assert status_row[COL["dtype"]] == "categorical"
    assert status_row["unique"] == 2
    assert not pd.isna(status_row["top"])


def test_describe_keeps_zero_mean():
    """A mean of exactly zero must not be dropped, only None may be."""
    df = pd.DataFrame({"x": [-1.0, 0.0, 1.0]})
    record = make_record(df)
    stats = describe_record(record)
    row = stats[stats[COL["column"]] == "x"].iloc[0]
    assert row[COL["mean"]] == pytest.approx(0.0)
    assert not pd.isna(row[COL["mean"]])


def test_describe_preserves_column_order():
    record = make_record(make_frame(50))
    df = describe_record(record)
    assert list(df[COL["column"]]) == [str(c) for c in record.df.columns]


def test_describe_empty_record():
    record = TableRecord(source_path=Path("x.csv"), df=pd.DataFrame())
    assert describe_record(record).empty


def test_describe_group_and_store():
    registry = Registry("t")
    registry.add(make_record(make_frame(60), "a.csv"))
    registry.add(make_record(make_frame(60), "b.csv"))
    snapshot = describe_group(registry, "F")
    store = StatsStore()
    store.put("F", snapshot)
    assert len(store.stages()) == 1
    combined = store.combined()
    assert combined[COL["source"]].nunique() == 2
    store.invalidate("F")
    assert store.get("F") is None


# ---------------------------------------------------------------- missing
def test_missing_mask_counts_nan_and_empty_strings():
    series = pd.Series(["a", "", None, "  ", "b"])
    mask = missing_mask(series)
    assert mask.sum() == 3


def test_analyze_record_runs_and_max_run():
    df = pd.DataFrame({"x": [1.0, np.nan, np.nan, np.nan, 2.0, 3.0]})
    record = make_record(df)
    result = analyze_record(record)
    row = result[result[COL["column"]] == "x"].iloc[0]
    assert row[COL["missing"]] == 3
    assert row[COL["runs"]] == 1
    assert row[COL["max_run"]] == 3


def test_analyze_record_multiple_runs():
    df = pd.DataFrame({"x": [np.nan, 1.0, np.nan, np.nan, 2.0, np.nan]})
    result = analyze_record(make_record(df))
    row = result.iloc[0]
    assert row[COL["runs"]] == 3
    assert row[COL["max_run"]] == 2


def test_analyze_registry_aggregates_sources():
    registry = Registry("t")
    registry.add(make_record(make_frame(80), "a.csv"))
    registry.add(make_record(make_frame(80), "b.csv"))
    result = analyze_registry(registry)
    assert result[COL["source"]].nunique() == 2
    assert result[COL["total"]].eq(80).all()


def test_analyze_no_division_error_on_empty():
    df = pd.DataFrame({"x": []})
    record = make_record(df)
    record.update_passport()
    result = analyze_record(record)
    assert result.empty
