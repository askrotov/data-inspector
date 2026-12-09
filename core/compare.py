"""Comparison of statistics across stages. Package core, file compare.py.

Records are paired across stages through the lineage and the full file
name. Columns are matched by name and only when present in both
snapshots, excluded ones go to a report with a reason. Transposed pairs
are compared only in the same orientation, otherwise a warning.

A missing statistics snapshot is computed automatically before the
comparison, so the tool works right after batch processing without a
manual "Stage statistics" run.

Column names come from core.schema and are machine keys.
"""
from __future__ import annotations

import pandas as pd

import i18n
from core import schema as S
from core.stats import describe_group
from models.records import Registry


def _ensure_snapshot(registry: Registry, stats_store, stage: str) -> pd.DataFrame:
    snap = stats_store.get(stage)
    if snap is None or snap.empty:
        snap = describe_group(registry, stage)
        stats_store.put(stage, snap)
    return snap


def _pair_records(registry: Registry, stage_a: str, stage_b: str):
    """Lineage pairs. Returns pairs and warnings."""
    pairs = []
    warnings = []
    label_a = i18n.stage_label(stage_a)
    for record_b in registry.by_stage(stage_b):
        root = record_b.root_record()
        record_a = None
        if stage_a == "F":
            record_a = root
        else:
            node = record_b
            while node is not None:
                if node.stage == stage_a and node is not record_b:
                    record_a = node
                    break
                node = node.parent
            if record_a is None:
                for candidate in registry.by_stage(stage_a):
                    if candidate.root_record() is root:
                        record_a = candidate
                        break
        if record_a is None:
            warnings.append(
                f"{record_b.full_name}: no {label_a} record in the lineage"
            )
            continue
        if record_a.transposed != record_b.transposed:
            warnings.append(
                f"{record_b.full_name}: tables have different orientation, "
                "pair skipped, bring them to the same form"
            )
            continue
        pairs.append((record_a, record_b))
    return pairs, warnings


def compare_stages(registry: Registry, stats_store,
                   stage_a: str, stage_b: str,
                   cancel_event=None, signals=None
                   ) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """Returns the comparison table, excluded columns and warnings."""
    warnings = []
    if signals is not None:
        signals.progress.emit(
            -1, f"Preparing snapshots {stage_a} and {stage_b}"
        )
    snap_a = _ensure_snapshot(registry, stats_store, stage_a)
    snap_b = _ensure_snapshot(registry, stats_store, stage_b)
    if snap_a.empty:
        warnings.append(f"No tables in stage {i18n.stage_label(stage_a)}")
    if snap_b.empty:
        warnings.append(f"No tables in stage {i18n.stage_label(stage_b)}")
    if snap_a.empty or snap_b.empty:
        return (pd.DataFrame(columns=S.COMPARE_COLUMNS),
                pd.DataFrame(columns=S.EXCLUDED_COLUMNS),
                warnings)

    pairs, pair_warnings = _pair_records(registry, stage_a, stage_b)
    warnings.extend(pair_warnings)
    rows = []
    excluded = []
    total = len(pairs)
    for index, (record_a, record_b) in enumerate(pairs):
        if cancel_event is not None and cancel_event.is_set():
            break
        part_a = snap_a[snap_a[S.SOURCE] == record_a.full_name]
        part_b = snap_b[snap_b[S.SOURCE] == record_b.full_name]
        cols_a = {str(r[S.COLUMN]): r for _, r in part_a.iterrows()}
        cols_b = {str(r[S.COLUMN]): r for _, r in part_b.iterrows()}
        for name in cols_a.keys() - cols_b.keys():
            excluded.append({
                S.SOURCE: record_a.full_name, S.COLUMN: name,
                S.REASON: f"missing in stage {i18n.stage_label(stage_b)}",
            })
        for name in cols_b.keys() - cols_a.keys():
            excluded.append({
                S.SOURCE: record_b.full_name, S.COLUMN: name,
                S.REASON: f"missing in stage {i18n.stage_label(stage_a)}",
            })
        for name in cols_a.keys() & cols_b.keys():
            row_a, row_b = cols_a[name], cols_b[name]
            if row_a[S.DTYPE] == S.TYPE_NUMERIC:
                metrics = S.NUMERIC_METRICS
            else:
                metrics = S.CATEGORICAL_METRICS
            for metric in metrics:
                value_a = row_a.get(metric)
                value_b = row_b.get(metric)
                entry = {
                    S.SOURCE: record_b.full_name,
                    S.COLUMN: name,
                    S.INDICATOR: metric,
                    S.VALUE_BEFORE: value_a,
                    S.VALUE_AFTER: value_b,
                    S.DELTA: None,
                    S.CHANGE_PCT: None,
                }
                num_a = pd.to_numeric(value_a, errors="coerce")
                num_b = pd.to_numeric(value_b, errors="coerce")
                if pd.notna(num_a) and pd.notna(num_b):
                    entry[S.DELTA] = num_b - num_a
                    if num_a != 0:
                        entry[S.CHANGE_PCT] = round(
                            100.0 * (num_b - num_a) / abs(num_a), 2
                        )
                rows.append(entry)
        if signals is not None and (index % 20 == 0 or index == total - 1):
            percent = int(100 * (index + 1) / max(total, 1))
            signals.progress.emit(percent, f"Compare: {index + 1} of {total}")

    comparison = pd.DataFrame(rows, columns=S.COMPARE_COLUMNS)
    excluded_df = pd.DataFrame(excluded, columns=S.EXCLUDED_COLUMNS)
    return comparison, excluded_df, warnings
