"""Outlier detection. Package core, file outliers.py.

Methods IQR, robust MAD and z-score, each with its own default
threshold, thresholds are never mixed. Applying replaces the
anomalous cell with NaN, a whole row is never dropped. Filling
is a separate command in imputer.py.

Column names come from core.schema, the source column is S.SOURCE
with the full file name, identical to stats.py, missing.py,
compare.py and batch.py.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sp_stats

from core import schema as S
from models.records import Registry

DEFAULT_THRESHOLDS = {"IQR": 1.5, "MAD": 3.5, "Z-Score": 3.0}
MIN_VALUES = 4


def column_mask(series: pd.Series, method: str, threshold: float) -> np.ndarray:
    values = pd.to_numeric(series, errors="coerce")
    valid = values.dropna()
    mask = np.zeros(len(values), dtype=bool)
    if len(valid) < MIN_VALUES:
        return mask
    if method == "IQR":
        q1 = valid.quantile(0.25)
        q3 = valid.quantile(0.75)
        iqr = q3 - q1
        low, high = q1 - threshold * iqr, q3 + threshold * iqr
    elif method == "MAD":
        median = valid.median()
        mad = sp_stats.median_abs_deviation(valid.to_numpy())
        if mad == 0:
            return mask
        robust_z = 0.6745 * (values - median) / mad
        return (robust_z.abs() > threshold).fillna(False).to_numpy()
    elif method == "Z-Score":
        mean = valid.mean()
        std = valid.std(ddof=1)
        if std == 0 or np.isnan(std):
            return mask
        z = (values - mean) / std
        return (z.abs() > threshold).fillna(False).to_numpy()
    else:
        raise ValueError(f"Unknown method: {method}")
    return ((values < low) | (values > high)).fillna(False).to_numpy()


def numeric_columns(df: pd.DataFrame) -> list:
    result = []
    for column in df.columns:
        values = pd.to_numeric(df[column], errors="coerce")
        if values.notna().any():
            result.append(column)
    return result


def outliers_mask(df: pd.DataFrame, method: str, threshold: float
                  ) -> pd.DataFrame:
    """Boolean mask of anomalous cells, same shape as df.
    Existing gaps are not counted as outliers."""
    mask = pd.DataFrame(False, index=df.index, columns=df.columns)
    for column in numeric_columns(df):
        mask[column] = column_mask(df[column], method, threshold)
    return mask


def preview_from_mask(df: pd.DataFrame, mask: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for column in numeric_columns(df):
        n = int(mask[column].sum())
        rows.append({
            S.COLUMN: str(column),
            S.OUTLIERS: n,
            S.SHARE: round(n / len(df), 4) if len(df) else 0.0,
        })
    return pd.DataFrame(rows, columns=[S.COLUMN, S.OUTLIERS, S.SHARE])


def preview(df: pd.DataFrame, method: str, threshold: float) -> pd.DataFrame:
    """How many cells would be flagged in each numeric column."""
    return preview_from_mask(df, outliers_mask(df, method, threshold))


def preview_registry(registry: Registry, method: str, threshold: float,
                     cancel_event=None, signals=None) -> pd.DataFrame:
    """Outlier preview over every table of the registry."""
    parts = []
    total = len(registry)
    for index, record in enumerate(registry):
        if cancel_event is not None and cancel_event.is_set():
            break
        if record.df is None or record.df.empty:
            continue
        part = preview(record.df, method, threshold)
        if not part.empty:
            part.insert(0, S.SOURCE, record.full_name)
            parts.append(part)
        if signals is not None and (index % 20 == 0 or index == total - 1):
            percent = int(100 * (index + 1) / max(total, 1))
            signals.progress.emit(
                percent, f"Outliers: {index + 1} of {total}"
            )
    if not parts:
        return pd.DataFrame(columns=S.OUTLIER_PREVIEW_COLUMNS)
    return pd.concat(parts, ignore_index=True)


def delete_outliers(df: pd.DataFrame, mask: pd.DataFrame
                    ) -> tuple[pd.DataFrame, int]:
    """Delete the flagged cells: they become NaN.
    Exactly what was shown to the user is removed."""
    count = int(mask.to_numpy().sum())
    return df.mask(mask), count


def apply_outliers(df: pd.DataFrame, method: str, threshold: float
                   ) -> tuple[pd.DataFrame, int]:
    """Detect and delete in one call, for scripted scenarios."""
    mask = outliers_mask(df, method, threshold)
    return delete_outliers(df, mask)
