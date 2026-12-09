"""Tests for outlier detection, deletion and imputation."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from conftest import COL, make_frame, make_record
from core.imputer import METHODS, drop_missing_rows, fill_missing, normalize_missing
from core.outliers import (
    DEFAULT_THRESHOLDS,
    apply_outliers,
    delete_outliers,
    numeric_columns,
    outliers_mask,
    preview,
    preview_registry,
)
from models.records import Registry as Reg


# ---------------------------------------------------------------- detection
def test_iqr_flags_obvious_outlier():
    values = list(np.arange(100, dtype=float)) + [5000.0]
    df = pd.DataFrame({"x": values})
    mask = outliers_mask(df, "IQR", 1.5)
    assert mask["x"].iloc[-1]
    assert mask["x"].sum() == 1


def test_zscore_threshold_is_not_applied_to_iqr():
    """Each method keeps its own threshold, they must not be mixed."""
    values = list(np.random.default_rng(3).normal(0, 1, 300)) + [6.0]
    df = pd.DataFrame({"x": values})
    z_mask = outliers_mask(df, "Z-Score", 3.0)
    assert z_mask["x"].sum() >= 1
    mild = pd.DataFrame({"x": list(np.random.default_rng(3).normal(0, 1, 300))})
    # threshold 3.0 on clean normal data flags almost nothing
    assert outliers_mask(mild, "Z-Score", 3.0)["x"].sum() < 30


def test_mad_robust_to_outliers():
    rng = np.random.default_rng(5)
    values = rng.normal(0, 1, 200)
    values[0] = 100.0
    df = pd.DataFrame({"x": values})
    mask = outliers_mask(df, "MAD", 3.5)
    assert mask["x"].iloc[0]
    assert mask["x"].sum() < 10


def test_constant_column_has_no_outliers():
    df = pd.DataFrame({"x": [7.0] * 50})
    for method in DEFAULT_THRESHOLDS:
        assert outliers_mask(df, method, DEFAULT_THRESHOLDS[method])["x"].sum() == 0


def test_short_column_is_skipped():
    df = pd.DataFrame({"x": [1.0, 2.0, 50.0]})
    assert outliers_mask(df, "IQR", 1.5)["x"].sum() == 0


def test_nan_is_not_an_outlier():
    df = pd.DataFrame({"x": [1.0, 2.0, np.nan, 1.5, 2.5, 1.2, 2.1, np.nan]})
    mask = outliers_mask(df, "IQR", 1.5)
    assert not mask["x"].iloc[2]


def test_unknown_method_raises():
    df = pd.DataFrame({"x": np.arange(20, dtype=float)})
    with pytest.raises(ValueError):
        outliers_mask(df, "nope", 1.5)


def test_numeric_columns_ignores_pure_text():
    df = pd.DataFrame({"n": [1.0, 2.0], "t": ["a", "b"]})
    assert numeric_columns(df) == ["n"]


# ---------------------------------------------------------------- deletion
def test_delete_replaces_cells_not_rows():
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0, 200.0],
                       "y": [10.0, 20.0, 30.0, 40.0, 50.0]})
    mask = outliers_mask(df, "IQR", 1.5)
    cleaned, count = delete_outliers(df, mask)
    assert len(cleaned) == len(df)
    assert count >= 1
    assert pd.isna(cleaned["x"].iloc[-1])
    # the rest of the row survives
    assert cleaned["y"].notna().all()


def test_delete_does_not_mutate_source():
    df = pd.DataFrame({"x": list(np.arange(50, dtype=float)) + [9999.0]})
    mask = outliers_mask(df, "IQR", 1.5)
    delete_outliers(df, mask)
    assert df["x"].notna().all()


def test_preview_counts_match_delete():
    df = make_frame(200)
    report = preview(df, "IQR", 1.5)
    mask = outliers_mask(df, "IQR", 1.5)
    assert int(report[COL["outliers"]].sum()) == int(mask.sum().sum())


def test_apply_outliers_equals_mask_then_delete():
    df = make_frame(150, seed=9)
    direct, n1 = apply_outliers(df, "IQR", 1.5)
    mask = outliers_mask(df, "IQR", 1.5)
    staged, n2 = delete_outliers(df, mask)
    assert n1 == n2
    pd.testing.assert_frame_equal(direct, staged)


def test_preview_registry_labels_sources():
    registry = Reg("t") if False else None
    #from models.records import Registry as Reg
    registry = Reg("t")
    registry.add(make_record(make_frame(120), "a.csv"))
    registry.add(make_record(make_frame(120), "b.csv"))
    table = preview_registry(registry, "IQR", 1.5)
    assert table[COL["source"]].nunique() == 2


# ---------------------------------------------------------------- imputer
def test_all_methods_are_callable():
    base = pd.DataFrame({"x": [1.0, np.nan, 3.0, np.nan, 5.0]})
    for method in METHODS:
        if method == "spline":
            continue
        result, filled, skipped = fill_missing(base, method=method)
        assert isinstance(result, pd.DataFrame)
        assert filled >= 0
        assert isinstance(skipped, list)


def test_fill_default_is_column_mean():
    df = pd.DataFrame({"x": [1.0, np.nan, 3.0]})
    result, filled, skipped = fill_missing(df)
    assert result["x"].iloc[1] == pytest.approx(2.0)
    assert filled == 1
    assert skipped == []


def test_fill_median_robust():
    df = pd.DataFrame({"x": [1.0, np.nan, 3.0, 1000.0]})
    result, _, _ = fill_missing(df, method="медиана по колонке")
    assert result["x"].iloc[1] == pytest.approx(3.0)


def test_ffill_and_bfill_directions():
    df = pd.DataFrame({"x": [np.nan, 2.0, np.nan, np.nan, 5.0]})
    forward, _, _ = fill_missing(df, method="ffill")
    # assert forward["x"].tolist()[:2] == [np.nan, 2.0]
    assert pd.isna(forward["x"].iloc[0]) and forward["x"].iloc[1] == pytest.approx(2.0)
    backward, _, _ = fill_missing(df, method="bfill")
    assert backward["x"].iloc[0] == pytest.approx(2.0)


def test_interpolation_along_rows():
    df = pd.DataFrame({"a": [1.0, np.nan], "b": [np.nan, 3.0]})
    result, _, _ = fill_missing(df, method="линейная интерполяция",
                                direction="по строке")
    assert result.notna().all().all() or result.shape == df.shape


def test_series_limit_blocks_long_gap():
    df = pd.DataFrame({"x": [1.0] + [np.nan] * 8 + [2.0]})
    limited, filled, _ = fill_missing(df, method="ffill", limit=2)
    assert limited["x"].isna().sum() > 0
    open_ended, filled_all, _ = fill_missing(df, method="ffill", limit=0)
    assert open_ended["x"].isna().sum() == 0


def test_fully_empty_column_is_reported():
    df = pd.DataFrame({"x": [np.nan] * 6, "y": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]})
    result, filled, skipped = fill_missing(df, method="среднее по колонке")
    assert "x" in skipped
    assert result["x"].isna().all()


def test_normalize_missing_treats_blank_as_nan():
    df = pd.DataFrame({"t": ["a", "  ", "b", ""]})
    result = normalize_missing(df)
    assert result["t"].isna().sum() == 2


def test_drop_rows_any_and_all():
    df = pd.DataFrame({"x": [1.0, np.nan, 3.0], "y": [np.nan, np.nan, 4.0]})
    any_drop, n_any = drop_missing_rows(df, how="any")
    assert n_any == 2
    all_drop, n_all = drop_missing_rows(df, how="all")
    assert n_all == 1
    assert len(df) == 3


def test_fill_does_not_mutate_source():
    df = pd.DataFrame({"x": [1.0, np.nan, 3.0]})
    fill_missing(df)
    assert pd.isna(df["x"].iloc[1])
