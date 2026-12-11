"""Batch processing of stages. Package core, file batch.py.

One method and threshold for the whole group of global criteria.
For the spline the axis column and the column set are per file,
smoothing and criterion are shared. Outliers: F -> Fo with an OF
report per column. Gaps: F -> Fm or Fo -> Fom with an MF report.
Reprocessing the same file into the same stage replaces the previous
result, replaced records are returned so the caller can warn.

Edge protection. The first and the last valid point of a column are
never deleted by a batch run. A series that starts far from the rest,
such as the first mass of a sample that gains moisture, is a real
measurement, not an error, and a global criterion always flags it. The
rule is a batch policy, so it lives here and not in core/outliers.py.
The interactive viewer leaves the marks under the user's control.

All report column names come from core.schema, all method values are
machine keys.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core import schema as S
from core.imputer import drop_missing_rows, fill_missing
from core.outliers import delete_outliers, numeric_columns, outliers_mask
from core.spline import SplineParams, detect_table
from models.records import Registry, TableRecord

DROP_PREFIX = "drop"
UNFILLED_MARK = "unfilled"
EDGE_NOTE = "edge points kept"


def _child_record(parent: TableRecord, df: pd.DataFrame,
                  stage: str) -> TableRecord:
    child = TableRecord(
        source_path=parent.source_path,
        sheet=parent.sheet,
        params=parent.params,
        df=df,
        transposed=parent.transposed,
        stage=stage,
        parent=parent,
    )
    child.update_passport()
    return child


def keep_edge_points(df, mask):
    """Unmark the first and the last valid point of every column.

    Returns the cleaned mask and a mapping of the column name to the
    number of marks removed. Only positions that hold a value are
    treated as edges, so a column starting with gaps is protected at its
    first real reading. A single point column gives one edge, not two.
    """
    cleaned = mask.copy()
    protected: dict[str, int] = {}
    for column in cleaned.columns:
        if column not in df.columns:
            continue
        valid = np.flatnonzero(df[column].notna().to_numpy())
        if valid.size == 0:
            continue
        position = cleaned.columns.get_loc(column)
        removed = 0
        for row in {int(valid[0]), int(valid[-1])}:
            if bool(cleaned.iat[row, position]):
                cleaned.iat[row, position] = False
                removed += 1
        if removed:
            protected[str(column)] = removed
    return cleaned, protected


def _reduce_report(report: pd.DataFrame, protected: dict[str, int]):
    """Align the reported outlier counts with the protected edges."""
    if report.empty or not protected or S.COLUMN not in report.columns:
        return report
    adjusted = report.copy()
    for column, count in protected.items():
        rows = adjusted[S.COLUMN].astype(str) == column
        if not rows.any():
            continue
        adjusted.loc[rows, S.OUTLIERS] = (
            adjusted.loc[rows, S.OUTLIERS].astype(int) - count
        ).clip(lower=0)
    return adjusted


def batch_outliers(registry: Registry, method: str, threshold: float,
                   cancel_event=None, signals=None, keep_edges: bool = True,
                   notes: list[str] | None = None
                   ) -> tuple[list[TableRecord], pd.DataFrame, list[TableRecord]]:
    """F -> Fo for the whole group. Returns new records, report, replaced.

    keep_edges protects the first and the last valid point of a column.
    notes, when given, collects one line per file about saved points.
    """
    sources = registry.by_stage("F")
    created: list[TableRecord] = []
    replaced: list[TableRecord] = []
    report_rows = []
    total = len(sources)
    for index, parent in enumerate(sources):
        if cancel_event is not None and cancel_event.is_set():
            break
        if parent.df is None or parent.df.empty:
            continue
        mask = outliers_mask(parent.df, method, threshold)
        protected: dict[str, int] = {}
        if keep_edges:
            mask, protected = keep_edge_points(parent.df, mask)
        cleaned_df, _ = delete_outliers(parent.df, mask)
        for column in numeric_columns(parent.df):
            count = int(mask[column].sum())
            report_rows.append({
                S.SOURCE: parent.full_name,
                S.COLUMN: str(column),
                S.REMOVED: count,
                S.SHARE: round(count / len(parent.df), 4),
                S.METHOD: method,
                S.THRESHOLD: threshold,
            })
        if notes is not None and protected:
            notes.append(
                f"{parent.full_name}: {sum(protected.values())} {EDGE_NOTE}"
            )
        child = _child_record(parent, cleaned_df, "Fo")
        old = registry.replace_or_add(child)
        created.append(child)
        if old is not None:
            replaced.append(old)
        if signals is not None and (index % 10 == 0 or index == total - 1):
            percent = int(100 * (index + 1) / max(total, 1))
            signals.progress.emit(percent, f"Outliers: {index + 1} of {total}")
    report = pd.DataFrame(report_rows, columns=S.OUTLIER_REPORT_COLUMNS)
    return created, report, replaced


def batch_spline(registry: Registry, per_file: dict,
                 params: SplineParams, passes: int = 1,
                 cancel_event=None, signals=None, keep_edges: bool = True
                 ) -> tuple[list[TableRecord], pd.DataFrame, list[TableRecord],
                            list[str], dict[str, pd.DataFrame]]:
    """F -> Fo by spline residuals.

    per_file maps the full file name to {"x_column": str, "columns": [str]}.
    params carries the shared smoothing and criterion settings, the axis
    column comes from per_file. passes runs the detection repeatedly,
    each next pass builds the spline without the previously flagged points.
    keep_edges protects the first and the last valid point of a column and
    lowers the reported counts by the number of saved points. The fifth
    result maps the full file name to the fit table.
    """
    sources = registry.by_stage("F")
    created: list[TableRecord] = []
    replaced: list[TableRecord] = []
    report_rows: list[dict] = []
    warnings: list[str] = []
    fits: dict[str, pd.DataFrame] = {}
    total = len(sources)
    for index, parent in enumerate(sources):
        if cancel_event is not None and cancel_event.is_set():
            break
        settings = per_file.get(parent.full_name)
        if parent.df is None or parent.df.empty or not settings:
            continue
        columns = [c for c in settings["columns"] if c in parent.df.columns]
        if not columns:
            warnings.append(f"{parent.full_name}: no columns selected")
            continue
        file_params = SplineParams(
            x_column=settings.get("x_column", ""),
            smoothing_mode=params.smoothing_mode,
            relative=params.relative,
            absolute=params.absolute,
            criterion=params.criterion,
            threshold=params.threshold,
        )
        if not file_params.x_column or file_params.x_column not in parent.df.columns:
            warnings.append(
                f"{parent.full_name}: axis column not selected or missing"
            )
            continue

        mask = None
        report = pd.DataFrame()
        fit = pd.DataFrame()
        for _ in range(max(passes, 1)):
            mask, report, fit = detect_table(
                parent.df, columns, file_params, previous_mask=mask
            )
            if report[S.OUTLIERS].sum() == 0:
                break
        protected: dict[str, int] = {}
        if keep_edges and mask is not None:
            mask, protected = keep_edge_points(parent.df, mask)
            report = _reduce_report(report, protected)
        cleaned_df, _ = delete_outliers(parent.df, mask)
        for row in report.to_dict("records"):
            row[S.SOURCE] = parent.full_name
            report_rows.append(row)
        if protected:
            warnings.append(
                f"{parent.full_name}: {sum(protected.values())} {EDGE_NOTE}"
            )
        fits[parent.full_name] = fit
        child = _child_record(parent, cleaned_df, "Fo")
        old = registry.replace_or_add(child)
        created.append(child)
        if old is not None:
            replaced.append(old)
        if signals is not None and (index % 10 == 0 or index == total - 1):
            percent = int(100 * (index + 1) / max(total, 1))
            signals.progress.emit(percent, f"Spline: {index + 1} of {total}")
    table = pd.DataFrame(report_rows, columns=S.SPLINE_REPORT_COLUMNS)
    return created, table, replaced, warnings, fits


def batch_missing(registry: Registry, source_stage: str, method: str,
                  direction: str, limit: int, constant: float,
                  drop_mode: str | None = None,
                  cancel_event=None, signals=None
                  ) -> tuple[list[TableRecord], pd.DataFrame, list[TableRecord]]:
    """F -> Fm or Fo -> Fom. drop_mode='any'/'all' replaces filling."""
    target_stage = "Fm" if source_stage == "F" else "Fom"
    sources = registry.by_stage(source_stage)
    created: list[TableRecord] = []
    replaced: list[TableRecord] = []
    report_rows = []
    total = len(sources)
    for index, parent in enumerate(sources):
        if cancel_event is not None and cancel_event.is_set():
            break
        if parent.df is None or parent.df.empty:
            continue
        before = parent.df.isna().sum()
        if drop_mode in ("any", "all"):
            result_df, dropped = drop_missing_rows(parent.df, how=drop_mode)
            after = result_df.isna().sum()
            used_method = f"{DROP_PREFIX}_{drop_mode}"
            skipped = []
            rows_dropped = dropped
        else:
            result_df, _, skipped = fill_missing(
                parent.df, method=method, direction=direction,
                limit=limit, constant=constant,
            )
            after = result_df.isna().sum()
            used_method = method
            rows_dropped = 0
        for column in parent.df.columns:
            name = str(column)
            n_before = int(before.get(column, 0))
            n_after = int(after.get(column, 0)) if column in after.index else 0
            note = used_method
            if name in skipped:
                note = f"{note},{UNFILLED_MARK}"
            report_rows.append({
                S.SOURCE: parent.full_name,
                S.COLUMN: name,
                S.BEFORE: n_before,
                S.FILLED: max(n_before - n_after, 0),
                S.LEFT: n_after,
                S.METHOD: note,
            })
        if rows_dropped:
            report_rows.append({
                S.SOURCE: parent.full_name,
                S.COLUMN: "",
                S.BEFORE: len(parent.df),
                S.FILLED: 0,
                S.LEFT: len(result_df),
                S.METHOD: used_method,
            })
        child = _child_record(parent, result_df, target_stage)
        old = registry.replace_or_add(child)
        created.append(child)
        if old is not None:
            replaced.append(old)
        if signals is not None and (index % 10 == 0 or index == total - 1):
            percent = int(100 * (index + 1) / max(total, 1))
            signals.progress.emit(percent, f"Gaps: {index + 1} of {total}")
    report = pd.DataFrame(report_rows, columns=S.MISSING_REPORT_COLUMNS)
    return created, report, replaced
