"""Filling and dropping missing values. Package core, file imputer.py.

A separate user command, not an automatic pipeline. Default method is
the column mean. Direction of ffill, bfill and interpolation is chosen
along columns or along rows. The run limit protects against spreading
one value across a thousand empty points. A fully empty numeric column
is never filled silently, it is reported and the user decides.

Methods and directions are addressed by machine keys from i18n. The
former Russian labels are accepted as aliases so that code not migrated
yet keeps running, new callers must pass keys. METHODS and DIRECTIONS
are kept as aliases of the key lists for existing imports.

Text columns are detected through is_text_series, not by comparing to
object, otherwise blank csv cells in pandas 3 stay unfilled.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import i18n
from core.missing import is_text_series, missing_mask

METHOD_KEYS = i18n.METHOD_KEYS
DIRECTION_KEYS = i18n.DIRECTION_KEYS
FILL_DEFAULT = i18n.FILL_DEFAULT

# aliases for imports that have not moved to keys yet
METHODS = METHOD_KEYS
DIRECTIONS = DIRECTION_KEYS

# legacy Russian labels accepted as aliases until the dialogs pass keys
_METHOD_ALIASES = {
    "среднее по колонке": "mean",
    "медиана по колонке": "median",
    "мода по колонке": "mode",
    "константа": "constant",
    "ffill": "ffill",
    "bfill": "bfill",
    "линейная интерполяция": "linear",
    "сплайн интерполяция": "spline",
}
_DIRECTION_ALIASES = {"по столбцу": "column", "по строке": "row"}


def normalize_method(value: str) -> str:
    return _METHOD_ALIASES.get(value, value)


def normalize_direction(value: str) -> str:
    return _DIRECTION_ALIASES.get(value, value)


def normalize_missing(df: pd.DataFrame) -> pd.DataFrame:
    """Blank strings of text columns become NaN."""
    result = df.copy()
    for column in result.columns:
        if is_text_series(result[column]):
            mask = missing_mask(result[column])
            result.loc[mask, column] = np.nan
    return result


def fill_missing(df: pd.DataFrame, method: str = FILL_DEFAULT,
                 direction: str = "column", limit: int = 0,
                 constant: float = 0.0
                 ) -> tuple[pd.DataFrame, int, list[str]]:
    """Returns a copy, the number of filled cells and the columns that
    could not be filled."""
    method = normalize_method(method)
    direction = normalize_direction(direction)
    result = normalize_missing(df)
    before = int(result.isna().sum().sum())
    skipped: list[str] = []
    axis = 0 if direction == "column" else 1
    lim = limit if limit > 0 else None

    if method in ("ffill", "bfill"):
        if method == "ffill":
            result = result.ffill(axis=axis, limit=lim)
        else:
            result = result.bfill(axis=axis, limit=lim)
    elif method in ("linear", "spline"):
        kwargs = {"axis": axis, "limit": lim, "limit_direction": "both"}
        if method == "spline":
            kwargs["order"] = 3
        numeric = result.select_dtypes(include="number")
        if numeric.shape[1] > 0:
            try:
                filled = numeric.interpolate(method=method, **kwargs)
                result[filled.columns] = filled
            except (ValueError, ImportError):
                # spline needs scipy and enough points
                filled = numeric.interpolate(method="linear", **kwargs)
                result[filled.columns] = filled
    elif method == "constant":
        result = result.fillna(constant)
    else:
        for column in result.columns:
            series = result[column]
            if not series.isna().any():
                continue
            values = pd.to_numeric(series, errors="coerce")
            is_numeric = values.notna().any()
            if method == "mean":
                if not is_numeric or values.dropna().empty:
                    skipped.append(str(column))
                    continue
                fill_value = values.mean()
            elif method == "median":
                if not is_numeric or values.dropna().empty:
                    skipped.append(str(column))
                    continue
                fill_value = values.median()
            else:  # mode
                modes = series.mode(dropna=True)
                if modes.empty:
                    skipped.append(str(column))
                    continue
                fill_value = modes.iloc[0]
            result[column] = series.fillna(fill_value)

    after = int(result.isna().sum().sum())
    for column in result.columns:
        if len(result) and result[column].isna().all():
            name = str(column)
            if name not in skipped:
                skipped.append(name)
    return result, before - after, skipped


def drop_missing_rows(df: pd.DataFrame, how: str = "any"
                      ) -> tuple[pd.DataFrame, int]:
    """Drop rows with gaps, a separate command.
    how='any' drops a row with any gap, 'all' drops fully empty rows."""
    result = normalize_missing(df)
    before = len(result)
    result = result.dropna(how=how).reset_index(drop=True)
    return result, before - len(result)
