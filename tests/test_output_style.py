"""Tests for the output style of exported files and for persistence."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from conftest import make_frame, make_record
from core.output_style import (
    ENCODINGS,
    REPORTS_PAIR,
    STYLE_MODES,
    OutputStyle,
)


def test_default_style_exists():
    style = OutputStyle()
    assert style.mode in STYLE_MODES
    assert style.encoding in ENCODINGS


def test_reports_pair_is_regional():
    sep, decimal = REPORTS_PAIR
    assert sep == ";"
    assert decimal == ","


def test_data_separators_inherit_record_params():
    style = OutputStyle(mode="как во входных файлах")
    record = make_record(make_frame(20), sep=";", decimal=",")
    assert style.data_separators(record) == (";", ",")
    record2 = make_record(make_frame(20), sep=",", decimal=".")
    assert style.data_separators(record2) == (",", ".")


def test_data_separators_replace_tab_and_space():
    style = OutputStyle(mode="как во входных файлах")
    for sep in ("\t", r"\s+"):
        record = make_record(make_frame(20), sep=sep, decimal=".")
        out_sep, out_decimal = style.data_separators(record)
        assert out_sep == ";"
        assert out_decimal == ","


def test_data_separators_resolve_conflict():
    style = OutputStyle(mode="как во входных файлах")
    record = make_record(make_frame(20), sep=",", decimal=",")
    assert style.data_separators(record) == (",", ".")


def test_regional_mode_forces_pair_for_every_record():
    style = OutputStyle(mode="региональный (; и запятая)")
    for sep, decimal in ((",", "."), (".", ";"), ("|", ",")):
        record = make_record(make_frame(20), sep=sep, decimal=decimal)
        assert style.data_separators(record) == (";", ",")


def test_dot_mode_forces_pair_for_every_record():
    style = OutputStyle(mode="точка (, и точка)")
    record = make_record(make_frame(20), sep=";", decimal=",")
    assert style.data_separators(record) == (",", ".")
    assert style.reports_separators() == (",", ".")


def test_reports_separators_follow_mode():
    assert OutputStyle(mode="как во входных файлах").reports_separators() == (";", ",")
    assert OutputStyle(mode="региональный (; и запятая)").reports_separators() == (";", ",")
    assert OutputStyle(mode="точка (, и точка)").reports_separators() == (",", ".")


def test_write_csv_data_file(tmp_path: Path):
    style = OutputStyle(mode="как во входных файлах")
    record = make_record(make_frame(30), sep=";", decimal=",")
    record.df["x"] = [1.5] * 30
    target = tmp_path / "out.csv"
    style.write_csv(record.df, target, record=record)
    text = target.read_text(encoding="utf-8-sig")
    assert ";" in text.splitlines()[0]
    assert "1,5" in text


def test_write_csv_reports_file(tmp_path: Path):
    style = OutputStyle(mode="региональный (; и запятая)")
    frame = pd.DataFrame({"a": [1.25, 2.5], "b": [3.5, 4.75]})
    target = tmp_path / "stats.csv"
    style.write_csv(frame, target)
    text = target.read_text(encoding="utf-8-sig")
    assert "1,25" in text
    assert ";" in text.splitlines()[0]


def test_write_csv_creates_parent(tmp_path: Path):
    style = OutputStyle()
    target = tmp_path / "a" / "b" / "c.csv"
    style.write_csv(pd.DataFrame({"a": [1]}), target)
    assert target.exists()


def test_save_and_load_roundtrip(tmp_path: Path, monkeypatch):
    import core.output_style as module

    settings_file = tmp_path / ".data_inspector.json"
    monkeypatch.setattr(module, "SETTINGS_FILE", settings_file)

    style = OutputStyle(mode="dot", encoding="cp1251")
    style.save()
    payload = json.loads(settings_file.read_text(encoding="utf-8"))
    assert payload["mode"] == "dot"

    assert payload["encoding"] == "cp1251"

    restored = OutputStyle.load()
    assert restored.mode == "dot"
    assert restored.encoding == "cp1251"


def test_load_falls_back_on_broken_file(tmp_path: Path, monkeypatch):
    import core.output_style as module

    settings_file = tmp_path / ".data_inspector.json"
    settings_file.write_text("{ not json", encoding="utf-8")
    monkeypatch.setattr(module, "SETTINGS_FILE", settings_file)
    style = OutputStyle.load()
    assert style.mode in STYLE_MODES


def test_load_repairs_unknown_values(tmp_path: Path, monkeypatch):
    import core.output_style as module

    settings_file = tmp_path / ".data_inspector.json"
    settings_file.write_text(
        json.dumps({"mode": "nonsense", "encoding": "koi8"}), encoding="utf-8"
    )
    monkeypatch.setattr(module, "SETTINGS_FILE", settings_file)
    style = OutputStyle.load()
    assert style.mode == "inherit"
    assert style.encoding == "utf-8-sig"


def test_load_without_file_returns_default(tmp_path: Path, monkeypatch):
    import core.output_style as module

    monkeypatch.setattr(module, "SETTINGS_FILE", tmp_path / "absent.json")
    assert OutputStyle.load().mode in STYLE_MODES
