"""Statistics per stage. Package core, file stats.py.

One report row per column per file: stage, full file name, column
name, dtype and the describe fields. Numeric columns report count,
mean, std, min, max, median, q25, q75, skew and kurtosis. Categorical
columns report count, unique, top and freq.

Column names come from core.schema, they are machine keys and are
never translated. Snapshots live per stage; a repeated calculation
replaces the snapshot of that stage.
"""
from __future__ import annotations

import pandas as pd

import i18n
from core import schema as S
from models.records import Registry


def describe_record(record) -> pd.DataFrame:
    """Statistics of one record: one row per column."""
    df = record.df
    if df is None or df.empty:
        return pd.DataFrame(columns=S.STATS_COLUMNS)
    rows = []
    for column in df.columns:
        series = df[column]
        row = {
            S.STAGE: record.stage,
            S.SOURCE: record.full_name,
            S.COLUMN: str(column),
        }
        if pd.api.types.is_numeric_dtype(series):
            described = series.describe()
            row[S.DTYPE] = S.TYPE_NUMERIC
            row[S.COUNT] = described.get("count")
            row[S.MEAN] = described.get("mean")
            row[S.STD] = described.get("std")
            row[S.MIN] = described.get("min")
            row[S.MAX] = described.get("max")
            row[S.MEDIAN] = described.get("50%")
            row[S.Q25] = described.get("25%")
            row[S.Q75] = described.get("75%")
            row[S.SKEW] = series.skew()
            row[S.KURTOSIS] = series.kurt()
        else:
            described = series.astype(str).describe()
            row[S.DTYPE] = S.TYPE_CATEGORICAL
            row[S.COUNT] = described.get("count")
            row[S.UNIQUE] = described.get("unique")
            row[S.TOP] = described.get("top")
            row[S.FREQ] = described.get("freq")
        rows.append(row)
    return pd.DataFrame(rows, columns=S.STATS_COLUMNS)


def describe_group(registry: Registry, stage: str,
                   cancel_event=None, signals=None) -> pd.DataFrame:
    """Statistics snapshot of one stage of the registry."""
    records = registry.by_stage(stage)
    parts = []
    total = len(records)
    for index, record in enumerate(records):
        if cancel_event is not None and cancel_event.is_set():
            break
        part = describe_record(record)
        if not part.empty:
            parts.append(part)
        if signals is not None and (index % 20 == 0 or index == total - 1):
            percent = int(100 * (index + 1) / max(total, 1))
            signals.progress.emit(
                percent, f"Statistics {i18n.stage_label(stage)}: "
                         f"{index + 1} of {total}"
            )
    if not parts:
        return pd.DataFrame(columns=S.STATS_COLUMNS)
    return pd.concat(parts, ignore_index=True)


class StatsStore:
    """Stage snapshots, alive for the session."""

    def __init__(self):
        self._snapshots: dict[str, pd.DataFrame] = {}

    def put(self, stage: str, df: pd.DataFrame) -> None:
        self._snapshots[stage] = df

    def get(self, stage: str) -> pd.DataFrame | None:
        return self._snapshots.get(stage)

    def invalidate(self, stage: str) -> None:
        """The snapshot is stale, for instance after batch processing."""
        self._snapshots.pop(stage, None)

    def stages(self) -> list[str]:
        return [s for s in i18n.STAGE_CODES if s in self._snapshots]

    def combined(self) -> pd.DataFrame:
        """One statistics file for the whole group, all stages."""
        parts = [self._snapshots[s] for s in self.stages()]
        if not parts:
            return pd.DataFrame(columns=S.STATS_COLUMNS)
        return pd.concat(parts, ignore_index=True)

    def clear(self) -> None:
        self._snapshots.clear()
