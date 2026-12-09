"""Tests for the loader: encoding, separators, decimal comma, skiprows."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from core.loader import LoadDefaults, load_files, resolve_params
from core.sniffer import SniffResult, sniff_file


def _load(path: Path, **defaults) -> pd.DataFrame:
    records, errors = load_files([(path, sniff_file(path))], LoadDefaults(**defaults))
    assert not errors, [e.message for e in errors]
    assert len(records) == 1
    return records[0].df


def test_regional_csv_values_are_numeric(regional_csv: Path):
    df = _load(regional_csv)
    assert list(df.columns) == ["timestamp", "temp", "wind"]
    assert pd.api.types.is_numeric_dtype(df["temp"])
    assert abs(df["temp"].iloc[1] - 10.5) < 1e-9


def test_plain_csv_with_dot_decimal(comma_csv: Path):
    df = _load(comma_csv)
    assert pd.api.types.is_numeric_dtype(df["temp"])
    assert abs(df["temp"].iloc[1] - 10.5) < 1e-9


def test_tab_delimited_loads(tab_txt: Path):
    df = _load(tab_txt)
    assert df.shape == (40, 3)
    assert int(df["b"].iloc[3]) == 6


def test_space_aligned_loads(spaced_txt: Path):
    df = _load(spaced_txt)
    assert df.shape == (40, 3)


def test_skiprows_drops_leading_lines(skipped_csv: Path):
    df = _load(skipped_csv, skiprows=2)
    assert list(df.columns) == ["a", "b", "c"]
    assert len(df) == 30


def test_skiprows_default_reports_hint(skipped_csv: Path):
    records, errors = load_files(
        [(skipped_csv, sniff_file(skipped_csv))], LoadDefaults()
    )
    assert not records
    assert errors
    assert "skip" in errors[0].message


def test_cp1251_autodetected(tmp_path: Path):
    path = tmp_path / "cyrillic.csv"
    frame = pd.DataFrame({"станция": ["север", "юг"], "значение": [1.5, 2.5]})
    frame.to_csv(path, sep=";", decimal=",", index=False, encoding="cp1251")
    df = _load(path)
    assert list(df.columns) == ["станция", "значение"]
    assert df["станция"].iloc[0] == "север"


def test_manual_override_beats_sniffer(regional_csv: Path):
    df = _load(regional_csv, sep=",", decimal=".")
    # одна колонка со всем текстом строки, разделитель задан неверно
    assert df.shape[1] == 1


def test_conflict_comma_comma_resolves_to_dot(tmp_path: Path):
    path = tmp_path / "conflict.csv"
    path.write_text("a,b\n1,5,2\n3,5,4\n", encoding="utf-8")
    params = resolve_params(path, SniffResult(is_data=True, sep=",", decimal=","),
                            LoadDefaults())
    assert params.sep == ","
    assert params.decimal == "."


def test_nonexistent_file_reported(tmp_path: Path):
    records, errors = load_files(
        [(tmp_path / "missing.csv", None)], LoadDefaults()
    )
    assert not records
    assert errors and errors[0].path.name == "missing.csv"


def test_empty_excel_like_csv_reports_error(tmp_path: Path):
    path = tmp_path / "blank.csv"
    path.write_text("", encoding="utf-8")
    records, errors = load_files([(path, None)], LoadDefaults())
    assert not records
    assert errors


def test_load_many_files_keeps_order(tmp_path: Path):
    paths = []
    for i in range(5):
        path = tmp_path / f"f{i}.csv"
        path.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
        paths.append(path)
    records, errors = load_files([(p, None) for p in paths], LoadDefaults())
    assert not errors
    assert [r.source_path.name for r in records] == [p.name for p in paths]


def test_cancel_stops_loading(tmp_path: Path):
    import threading

    paths = []
    for i in range(30):
        path = tmp_path / f"f{i}.csv"
        path.write_text("a,b\n1,2\n", encoding="utf-8")
        paths.append(path)
    event = threading.Event()
    event.set()
    records, errors = load_files([(p, None) for p in paths], LoadDefaults(),
                                 cancel_event=event)
    assert records == []


def test_record_passport_is_filled(regional_csv: Path):
    records, _ = load_files([(regional_csv, sniff_file(regional_csv))],
                            LoadDefaults())
    record = records[0]
    assert record.n_rows == len(record.df)
    assert record.n_cols == record.df.shape[1]
    assert record.dtypes
