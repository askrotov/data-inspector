"""Tests for transposition and spline outlier detection."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from conftest import (
    COL,
    FLAG_SUFFIX,
    RESID_SUFFIX,
    SPLINE_SUFFIX,
)
from core.spline import (
    SplineParams,
    detect_table,
    residual_stats,
    spline_residuals,
)
from core.transpose import transpose_table


# ---------------------------------------------------------------- transpose
def test_transpose_matches_documented_example():
    df = pd.DataFrame(
        [[11, 12, 13], [21, 22, 23], [31, 32, 33]],
        columns=["aaa", "bbb", "ccc"],
        index=["i1", "i2", "i3"],
    ).rename_axis("i\\a").reset_index()
    turned = transpose_table(df)
    assert list(turned.columns) == ["i\\a", "i1", "i2", "i3"]
    assert list(turned["i\\a"]) == ["aaa", "bbb", "ccc"]
    assert turned.loc[0, "i1"] == 11
    assert turned.loc[0, "i3"] == 31


def test_transpose_does_not_mutate():
    df = pd.DataFrame({"a": ["x", "y"], "b": [1, 2], "c": [3, 4]})
    original = df.copy()
    transpose_table(df)
    pd.testing.assert_frame_equal(df, original)


def test_double_transpose_restores_shape():
    df = pd.DataFrame({"a": ["x", "y", "z"], "b": [1, 2, 3], "c": [4, 5, 6]})
    twice = transpose_table(transpose_table(df))
    assert twice.shape == df.shape
    assert list(twice.columns) == list(df.columns)


def test_transpose_with_duplicate_labels_survives():
    """Duplicate first-column values must not break type inference."""
    df = pd.DataFrame({"a": ["dup", "dup", "other"], "b": [1, 2, 3], "c": [4, 5, 6]})
    turned = transpose_table(df)
    assert turned.shape == (2, 4)


def test_transpose_reinfers_numeric_types():
    df = pd.DataFrame({"name": ["row1", "row2"], "v1": ["1", "2"], "v2": ["3", "4"]})
    turned = transpose_table(df)
    for column in turned.columns[1:]:
        assert pd.api.types.is_numeric_dtype(turned[column])


def test_transpose_empty_frame():
    df = pd.DataFrame()
    assert transpose_table(df).shape == (0, 0)


# ---------------------------------------------------------------- spline
def test_spline_finds_in_trend_outlier(linear_with_outlier: pd.DataFrame):
    params = SplineParams(x_column="timestamp", criterion="Z-Score", threshold=3.0)
    mask, report, fit = detect_table(linear_with_outlier, ["value"], params)
    assert mask["value"].sum() == 1
    assert mask["value"].iloc[len(mask) // 2]
    assert report[COL["outliers"]].iloc[0] == 1


def test_global_iqr_misses_trend_outlier(linear_with_outlier: pd.DataFrame):
    from core.outliers import outliers_mask
    mask = outliers_mask(linear_with_outlier, "IQR", 1.5)
    # the spike sits inside the quartile range of a growing series
    assert mask["value"].sum() == 0


def test_spline_residuals_are_small_for_clean_trend():
    n = 200
    df = pd.DataFrame({
        "t": np.arange(n, dtype=float),
        "v": 3.0 + 0.2 * np.arange(n, dtype=float),
    })
    params = SplineParams(x_column="t")
    _, _, fit = detect_table(df, ["v"], params)
    assert fit["v" + RESID_SUFFIX].abs().max() < 1e-6


def test_residual_stats_fields():
    n = 150
    rng = np.random.default_rng(11)
    df = pd.DataFrame({"t": np.arange(n, dtype=float),
                       "v": 5.0 + rng.normal(0, 1, n) + 0.1 * np.arange(n)})
    params = SplineParams(x_column="t")
    _, _, fit = detect_table(df, ["v"], params)
    stats = residual_stats(fit)
    row = stats[stats[COL["column"]] == "v"].iloc[0]
    assert abs(row[COL["mean"]]) < 0.5
    assert abs(row[COL["skew"]]) < 1.0
    assert abs(row[COL["kurt"]]) < 3.0


def test_fit_table_structure():
    params = SplineParams(x_column="t")
    df = pd.DataFrame({"t": np.arange(50, dtype=float),
                       "v": np.arange(50, dtype=float) * 2})
    _, _, fit = detect_table(df, ["v"], params)
    assert COL["axis"] in fit.columns
    for suffix in (SPLINE_SUFFIX, RESID_SUFFIX, FLAG_SUFFIX):
        assert any(c.endswith(suffix) for c in fit.columns)
    assert COL["mask"] in fit.columns


def test_mask_column_matches_flags():
    params = SplineParams(x_column="t", criterion="Z-Score", threshold=2.0)
    n = 120
    values = np.zeros(n)
    values[::7] = 9.0
    df = pd.DataFrame({"t": np.arange(n, dtype=float), "v": values})
    mask, _, fit = detect_table(df, ["v"], params)
    assert (fit["v_flag"].to_numpy() == mask["v"].to_numpy(dtype=int)).all()
    assert fit[COL["mask"]].sum() == mask["v"].sum()


def test_total_mask_is_or_over_columns():
    params = SplineParams(x_column="t", criterion="Z-Score", threshold=2.0)
    n = 100
    a = np.zeros(n)
    b = np.zeros(n)
    a[10] = 20.0
    b[50] = 20.0
    df = pd.DataFrame({"t": np.arange(n, dtype=float), "a": a, "b": b})
    mask, _, fit = detect_table(df, ["a", "b"], params)
    assert fit[COL["mask"]].sum() >= 2
    assert mask["a"].iloc[10] and mask["b"].iloc[50]


def test_repeat_pass_excludes_marked_points():
    n = 150
    values = np.zeros(n)
    values[20] = 40.0
    values[21] = 40.0
    df = pd.DataFrame({"t": np.arange(n, dtype=float), "v": values})
    params = SplineParams(x_column="t", criterion="Z-Score", threshold=3.0)
    first, report1, _ = detect_table(df, ["v"], params)
    second, report2, _ = detect_table(df, ["v"], params, previous_mask=first)
    assert report1[COL["outliers"]].iloc[0] == 2
    assert second["v"].sum() == 0 or second["v"].sum() <= first["v"].sum()


def test_too_few_points_yields_no_mask():
    df = pd.DataFrame({"t": np.arange(4, dtype=float), "v": [1.0, 2.0, 99.0, 4.0]})
    params = SplineParams(x_column="t")
    mask, report, _ = detect_table(df, ["v"], params)
    assert mask["v"].sum() == 0


def test_duplicate_axis_values_are_averaged():
    t = np.array([1.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0])
    v = np.array([2.0, 4.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0])
    df = pd.DataFrame({"t": t, "v": v})
    params = SplineParams(x_column="t")
    residuals, _, _ = spline_residuals(df["v"], df["t"].to_numpy(float), params)
    assert np.isfinite(residuals).sum() == len(v)


def test_nan_in_column_does_not_break_spline():
    n = 60
    values = np.arange(n, dtype=float)
    values[5:12] = np.nan
    df = pd.DataFrame({"t": np.arange(n, dtype=float), "v": values})
    params = SplineParams(x_column="t")
    mask, report, fit = detect_table(df, ["v"], params)
    assert mask["v"].sum() == 0
    assert fit["v" + RESID_SUFFIX].isna().sum() >= 7


def test_absolute_smoothing_mode_runs():
    n = 80
    df = pd.DataFrame({"t": np.arange(n, dtype=float),
                       "v": np.sin(np.arange(n) / 8.0)})
    params = SplineParams(x_column="t", smoothing_mode="absolute",
                          absolute=5.0)
    _, report, _ = detect_table(df, ["v"], params)
    assert report[COL["s"] if COL["s"] in report.columns else "s"].iloc[0] == pytest.approx(5.0)


def test_edge_flags_reported():
    n = 100
    values = np.zeros(n)
    values[0] = 50.0
    df = pd.DataFrame({"t": np.arange(n, dtype=float), "v": values})
    params = SplineParams(x_column="t", criterion="Z-Score", threshold=2.0)
    _, report, _ = detect_table(df, ["v"], params)
    assert report[COL["edge"]].iloc[0] >= 1
