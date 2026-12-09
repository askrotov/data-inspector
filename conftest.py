"""Root conftest.

Adds the project root to sys.path and hosts the shared test helpers.
Column names are taken from core.schema, so the tests follow the
machine keys automatically when the schema changes.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from core import schema as S
from core.loader import LoadDefaults, load_files
from core.sniffer import sniff_file
from models.records import ReadParams, Registry, TableRecord

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


COL = {
    "stage": S.STAGE,
    "source": S.SOURCE,
    "column": S.COLUMN,
    "dtype": S.DTYPE,
    "count": S.COUNT,
    "mean": S.MEAN,
    "std": S.STD,
    "min": S.MIN,
    "max": S.MAX,
    "median": S.MEDIAN,
    "q25": S.Q25,
    "q75": S.Q75,
    "skew": S.SKEW,
    "kurt": S.KURTOSIS,
    "unique": S.UNIQUE,
    "top": S.TOP,
    "freq": S.FREQ,
    "total": S.TOTAL,
    "missing": S.MISSING,
    "share": S.SHARE,
    "runs": S.RUNS,
    "max_run": S.MAX_RUN,
    "outliers": S.OUTLIERS,
    "removed": S.REMOVED,
    "threshold": S.THRESHOLD,
    "method": S.METHOD,
    "s": S.S_VALUE,
    "resid_std": S.RESID_STD,
    "edge": S.EDGE_FLAGS,
    "axis": S.AXIS,
    "mask": S.MASK,
    "before": S.BEFORE,
    "filled": S.FILLED,
    "left": S.LEFT,
    "indicator": S.INDICATOR,
    "value_before": S.VALUE_BEFORE,
    "value_after": S.VALUE_AFTER,
    "delta": S.DELTA,
    "change": S.CHANGE_PCT,
}

SPLINE_SUFFIX = S.SPLINE_SUFFIX
RESID_SUFFIX = S.RESID_SUFFIX
FLAG_SUFFIX = S.FLAG_SUFFIX


def make_frame(n: int = 200, seed: int = 1, outliers: bool = True) -> pd.DataFrame:
    """Linear trend plus noise, a status column, gaps and spikes."""
    rng = np.random.default_rng(seed)
    t = np.arange(n, dtype=float)
    temp = 15.0 + 0.05 * t + rng.normal(0.0, 1.0, n)
    if outliers:
        temp[rng.integers(0, n, 5)] += 30.0
    mask = rng.random(n) < 0.05
    temp[mask] = np.nan
    return pd.DataFrame({
        "timestamp": t,
        "temp": np.round(temp, 3),
        "wind": np.round(rng.gamma(2.0, 1.5, n), 3),
        "status": np.where(rng.random(n) < 0.1, "fault", "ok"),
    })


def make_record(df: pd.DataFrame, name: str = "a.csv", **kwargs) -> TableRecord:
    """Record factory. sep, decimal, encoding and skiprows go to ReadParams."""
    params_kwargs = {key: kwargs.pop(key)
                     for key in ("sep", "decimal", "encoding", "skiprows")
                     if key in kwargs}
    record = TableRecord(source_path=Path("/data") / name, df=df, **kwargs)
    if params_kwargs:
        record.params = ReadParams(**params_kwargs)
    record.update_passport()
    return record


def make_registry(records) -> Registry:
    registry = Registry("test")
    registry.extend(records)
    return registry


def load_frames(paths, **defaults_kwargs) -> Registry:
    """End-to-end helper returning a filled registry."""
    selected = [(path, sniff_file(path)) for path in paths]
    records, errors = load_files(selected, LoadDefaults(**defaults_kwargs))
    assert not errors, [error.message for error in errors]
    return make_registry(records)


@pytest.fixture
def regional_csv(tmp_path: Path) -> Path:
    """Semicolon separator with a comma as the decimal sign."""
    path = tmp_path / "station;2024.csv"
    rows = ["timestamp;temp;wind"]
    for i in range(60):
        rows.append(
            f"{i};{(10 + i * 0.5):.1f};{(1 + i * 0.1):.3f}".replace(".", ",")
        )
    path.write_text("\n".join(rows) + "\n", encoding="utf-8-sig")
    return path


@pytest.fixture
def comma_csv(tmp_path: Path) -> Path:
    path = tmp_path / "plain.csv"
    rows = ["timestamp,temp"]
    for i in range(60):
        rows.append(f"{i},{10 + i * 0.5:.2f}")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def tab_txt(tmp_path: Path) -> Path:
    path = tmp_path / "tabbed.txt"
    rows = ["a\tb\tc"]
    for i in range(40):
        rows.append(f"{i}\t{i * 2}\t{i * 3}")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def spaced_txt(tmp_path: Path) -> Path:
    path = tmp_path / "spaced.txt"
    rows = ["a b c"]
    for i in range(40):
        rows.append(f"{i}  {i * 2}  {i * 3}")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def skipped_csv(tmp_path: Path) -> Path:
    path = tmp_path / "junk.csv"
    lines = ["# comment line", "generated 2024-01-01", "a,b,c"]
    lines += [f"{i},{i * 2},{i * 3}" for i in range(30)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def data_tree(tmp_path: Path) -> Path:
    """Nested catalog with data files, a log and a binary file."""
    root = tmp_path / "data"
    deep = root / "region" / "2024" / "jan"
    deep.mkdir(parents=True)
    (root / ".hidden").mkdir()
    (root / "__pycache__").mkdir()

    frame = make_frame(120)
    frame.to_csv(deep / "sensors.csv", sep=";", decimal=",",
                 index=False, encoding="utf-8-sig")
    frame.to_csv(root / "copy.csv", sep=",", index=False, encoding="utf-8")

    (root / "app.log").write_text(
        "\n".join(f"INFO line {i} noise" for i in range(200)), encoding="utf-8"
    )
    (deep / "blob.bin").write_bytes(bytes(range(256)) * 8)
    (root / "notes.txt").write_text("just prose without any table shape here\n",
                                    encoding="utf-8")
    return root


@pytest.fixture
def linear_with_outlier() -> pd.DataFrame:
    """Growing series with one spike hidden inside the quartile range."""
    n = 300
    t = np.arange(n, dtype=float)
    value = 2.0 + 0.1 * t + np.full(n, 0.01)
    value[n // 2] += 8.0
    return pd.DataFrame({"timestamp": t, "value": value})
