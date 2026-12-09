"""Missing value diagnostics. Package core, file missing.py.

Per column: number and share of empty cells, number of gaps and the
length of the longest continuous gap. An empty cell is NaN, None or
a blank string after strip.

Column names come from core.schema. The source column is S.SOURCE
everywhere, the earlier split between "file" and "source" broke
comparison and double click on the summaries.

Text columns are detected with is_text_series rather than comparing
to object: pandas 3 stores strings in a dedicated dtype and the
object check silently skipped blank csv cells.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core import schema as S
from models.records import Registry


def is_text_series(series: pd.Series) -> bool:
    """True for string and object columns, False for numbers."""
    if pd.api.types.is_numeric_dtype(series):
        return False
    if pd.api.types.is_bool_dtype(series):
        return False
    if pd.api.types.is_datetime64_any_dtype(series):
        return False
    return pd.api.types.is_string_dtype(series) or series.dtype == object


def missing_mask(series: pd.Series) -> np.ndarray:
    mask = series.isna().to_numpy()
    if is_text_series(series):
        empty_strings = series.fillna("").astype(str).str.strip().eq("")
        mask = mask | empty_strings.to_numpy()
    return mask


def _runs(mask: np.ndarray) -> tuple[int, int]:
    """Number of True runs and the longest run length."""
    if not mask.any():
        return 0, 0
    padded = np.concatenate(([False], mask, [False]))
    diff = np.diff(padded.astype(np.int8))
    starts = np.flatnonzero(diff == 1)
    ends = np.flatnonzero(diff == -1)
    lengths = ends - starts
    return len(lengths), int(lengths.max())


def analyze_record(record) -> pd.DataFrame:
    df = record.df
    if df is None or df.empty:
        return pd.DataFrame(columns=S.MISSING_COLUMNS)
    rows = []
    total_rows = len(df)
    for column in df.columns:
        mask = missing_mask(df[column])
        n_missing = int(mask.sum())
        n_runs, max_run = _runs(mask)
        rows.append({
            S.SOURCE: record.full_name,
            S.COLUMN: str(column),
            S.TOTAL: total_rows,
            S.MISSING: n_missing,
            S.SHARE: round(n_missing / total_rows, 4) if total_rows else 0.0,
            S.RUNS: n_runs,
            S.MAX_RUN: max_run,
        })
    return pd.DataFrame(rows, columns=S.MISSING_COLUMNS)


def analyze_registry(registry: Registry, cancel_event=None, signals=None
                     ) -> pd.DataFrame:
    parts = []
    total = len(registry)
    for index, record in enumerate(registry):
        if cancel_event is not None and cancel_event.is_set():
            break
        part = analyze_record(record)
        if not part.empty:
            parts.append(part)
        if signals is not None and (index % 20 == 0 or index == total - 1):
            percent = int(100 * (index + 1) / max(total, 1))
            signals.progress.emit(
                percent, f"Gaps: {index + 1} of {total}"
            )
    if not parts:
        return pd.DataFrame(columns=S.MISSING_COLUMNS)
    return pd.concat(parts, ignore_index=True)
