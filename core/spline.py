"""Spline residual outlier detection. Package core, file spline.py.

Algorithm: spline approximation of a chosen column along a chosen axis,
residual = value minus spline, symmetric criterion over the residual
distribution, boolean mask of anomalous cells.

The axis is a column of the file, chosen by the user from the column
list.

Guards:
- the axis must be numeric or convertible, duplicate values are averaged
- gaps are bypassed when building the spline, the source is not changed
- smoothing is relative or absolute s as in scipy
- one pass per call, a repeated pass builds the spline without the
  previously flagged points, the user decides whether to repeat
- edge flags are counted separately and go to the report

detect_table returns the mask, the per column report and the fit table.
Fit table layout: axis, then for every chosen column the experiment,
the spline, the residual and a 0/1 flag, and a final total mask that is
1 where any chosen column of the row was flagged.

Column names come from core.schema, they are machine keys.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.interpolate import UnivariateSpline

from core import schema as S
from core.outliers import column_mask

MIN_POINTS = 8
EDGE_FRACTION = 0.05


@dataclass
class SplineParams:
    x_column: str = ""          # axis column, required in the UI
    smoothing_mode: str = "relative"
    relative: float = 1.0       # multiplier of N * var
    absolute: float = 0.0       # s as in scipy
    criterion: str = "Z-Score"
    threshold: float = 3.0


def _axis_values(df: pd.DataFrame, x_column: str) -> np.ndarray:
    if not x_column or x_column not in df.columns:
        return np.arange(len(df), dtype=float)
    values = pd.to_numeric(df[x_column], errors="coerce").to_numpy(dtype=float)
    if np.isfinite(values).sum() >= MIN_POINTS:
        return values
    as_date = pd.to_datetime(df[x_column], errors="coerce")
    if as_date.notna().sum() < MIN_POINTS:
        return values
    seconds = as_date.astype("int64").to_numpy(dtype=float) / 1e9
    seconds[as_date.isna().to_numpy()] = np.nan
    return seconds


def spline_residuals(series: pd.Series, x: np.ndarray,
                     params: SplineParams,
                     exclude: np.ndarray | None = None
                     ) -> tuple[np.ndarray, np.ndarray, float]:
    """Residuals, spline values and the s actually used.
    exclude marks points that must not influence the spline."""
    y = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
    valid = np.isfinite(x) & np.isfinite(y)
    if exclude is not None:
        valid = valid & ~exclude
    if valid.sum() < MIN_POINTS:
        empty = np.full(len(y), np.nan)
        return empty, empty, 0.0
    xv, yv = x[valid], y[valid]
    order = np.argsort(xv)
    xv, yv = xv[order], yv[order]
    unique_x, counts_index = np.unique(xv, return_inverse=True)
    if len(unique_x) < MIN_POINTS:
        empty = np.full(len(y), np.nan)
        return empty, empty, 0.0
    sums = np.bincount(counts_index, weights=yv)
    counts = np.bincount(counts_index)
    unique_y = sums / counts

    if params.smoothing_mode == "absolute":
        s_value = max(params.absolute, 0.0)
    else:
        s_value = max(params.relative, 1e-9) * len(unique_x) * float(np.var(unique_y))

    degree = min(3, len(unique_x) - 1)
    spline = UnivariateSpline(unique_x, unique_y, s=s_value, k=degree)
    fitted = spline(x)
    residuals = y - fitted
    residuals[~np.isfinite(y)] = np.nan
    fitted[~np.isfinite(x)] = np.nan
    return residuals, fitted, s_value


def detect_column(series: pd.Series, x: np.ndarray,
                  params: SplineParams,
                  exclude: np.ndarray | None = None
                  ) -> tuple[np.ndarray, dict, np.ndarray]:
    """Outlier mask of one column, diagnostics and the spline."""
    residuals, fitted, s_used = spline_residuals(series, x, params, exclude)
    finite = np.isfinite(residuals)
    mask = np.zeros(len(series), dtype=bool)
    info = {
        "s": s_used,
        "residuals": int(finite.sum()),
        "resid_std": float(np.nanstd(residuals)) if finite.any() else 0.0,
        "edge_flags": 0,
    }
    if finite.sum() < MIN_POINTS:
        return mask, info, fitted
    residual_series = pd.Series(residuals)
    mask = column_mask(residual_series, params.criterion, params.threshold)
    edge = max(int(len(series) * EDGE_FRACTION), 1)
    edge_zone = np.zeros(len(series), dtype=bool)
    edge_zone[:edge] = True
    edge_zone[-edge:] = True
    info["edge_flags"] = int((mask & edge_zone).sum())
    return mask, info, fitted


def detect_table(df: pd.DataFrame, columns: list,
                 params: SplineParams,
                 previous_mask: pd.DataFrame | None = None
                 ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run over the chosen columns of one table.

    When previous_mask is given this is a repeated pass: previously
    flagged points are excluded from the spline construction.
    Returns the mask, the per column report and the fit table.
    """
    x = _axis_values(df, params.x_column)
    mask = pd.DataFrame(False, index=df.index, columns=df.columns)
    fit_columns: dict[str, np.ndarray] = {S.AXIS: x}
    rows = []
    any_mask = np.zeros(len(df), dtype=bool)
    for column in columns:
        if column not in df.columns:
            continue
        exclude = None
        if previous_mask is not None and column in previous_mask.columns:
            exclude = previous_mask[column].to_numpy(dtype=bool)
        col_mask, info, fitted = detect_column(df[column], x, params, exclude)
        mask[column] = col_mask
        name = str(column)
        values = pd.to_numeric(df[column], errors="coerce").to_numpy(dtype=float)
        fit_columns[name] = values
        fit_columns[name + S.SPLINE_SUFFIX] = fitted
        fit_columns[name + S.RESID_SUFFIX] = values - fitted
        fit_columns[name + S.FLAG_SUFFIX] = col_mask.astype(int)
        any_mask = any_mask | col_mask
        rows.append({
            S.COLUMN: name,
            S.OUTLIERS: int(col_mask.sum()),
            S.SHARE: round(float(col_mask.mean()), 4) if len(col_mask) else 0.0,
            S.S_VALUE: round(info["s"], 6),
            S.RESID_STD: round(info["resid_std"], 6),
            S.EDGE_FLAGS: info["edge_flags"],
        })
    fit_columns[S.MASK] = any_mask.astype(int)
    fit = pd.DataFrame(fit_columns, index=df.index)
    report = pd.DataFrame(rows, columns=[
        S.COLUMN, S.OUTLIERS, S.SHARE, S.S_VALUE, S.RESID_STD, S.EDGE_FLAGS,
    ])
    return mask, report, fit


def residual_stats(fit: pd.DataFrame) -> pd.DataFrame:
    """Distribution of the residuals for every column of the fit table."""
    rows = []
    for column in fit.columns:
        if not column.endswith(S.RESID_SUFFIX):
            continue
        series = fit[column].dropna()
        if series.empty:
            continue
        described = series.describe()
        rows.append({
            S.COLUMN: column[: -len(S.RESID_SUFFIX)],
            S.COUNT: int(series.count()),
            S.MEAN: series.mean(),
            S.STD: series.std(),
            S.MIN: series.min(),
            S.MAX: series.max(),
            S.MEDIAN: described.get("50%"),
            S.Q25: described.get("25%"),
            S.Q75: described.get("75%"),
            S.SKEW: series.skew(),
            S.KURTOSIS: series.kurt(),
        })
    return pd.DataFrame(rows, columns=[S.COLUMN] + S.NUMERIC_METRICS)
