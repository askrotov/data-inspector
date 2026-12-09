"""Tests for the file system scanner and the data-file sniffer."""
from __future__ import annotations

from pathlib import Path

from core.scanner import scan_directory
from core.sniffer import sniff_file


def test_scan_finds_nested_files_and_dirs(data_tree: Path):
    entries = scan_directory(data_tree)
    dirs = [e for e in entries if e.is_dir]
    files = [e for e in entries if not e.is_dir]
    names = {e.path.name for e in files}
    assert {"sensors.csv", "copy.csv", "app.log", "blob.bin", "notes.txt"} <= names
    assert any(e.path.name == "jan" for e in dirs)


def test_scan_skips_hidden_and_service_dirs(data_tree: Path):
    entries = scan_directory(data_tree)
    parts = {part for e in entries for part in e.path.parts}
    assert ".hidden" not in parts
    assert "__pycache__" not in parts


def test_scan_parent_before_child(data_tree: Path):
    entries = scan_directory(data_tree)
    index = {e.path: i for i, e in enumerate(entries)}
    for entry in entries:
        if entry.is_dir and entry.path.parent in index:
            assert index[entry.path.parent] < index[entry.path]


def test_scan_reports_sizes(data_tree: Path):
    entries = scan_directory(data_tree)
    files = [e for e in entries if not e.is_dir]
    assert all(e.size > 0 for e in files)


def test_scan_cancel_stops_work(data_tree: Path):
    import threading

    event = threading.Event()
    event.set()
    assert scan_directory(data_tree, cancel_event=event) == []


def test_sniff_regional_semicolon_csv(regional_csv: Path):
    result = sniff_file(regional_csv)
    assert result.is_data
    assert result.sep == ";"
    assert result.decimal == ","


def test_sniff_plain_comma_csv(comma_csv: Path):
    result = sniff_file(comma_csv)
    assert result.is_data
    assert result.sep == ","
    assert result.decimal == "."


def test_sniff_tab_delimited(tab_txt: Path):
    result = sniff_file(tab_txt)
    assert result.is_data
    assert result.sep == "\t"


def test_sniff_space_aligned(spaced_txt: Path):
    result = sniff_file(spaced_txt)
    assert result.is_data


def test_sniff_rejects_prose(tmp_path: Path):
    path = tmp_path / "prose.txt"
    path.write_text(
        "Once upon a time there was a long paragraph without any table shape "
        "at all and it kept going for many lines describing scenery.\n" * 5,
        encoding="utf-8",
    )
    assert not sniff_file(path).is_data


def test_sniff_rejects_binary(tmp_path: Path):
    path = tmp_path / "blob.txt"
    path.write_bytes(bytes(range(256)) * 10)
    assert not sniff_file(path).is_data


def test_sniff_rejects_other_extension(tmp_path: Path):
    path = tmp_path / "picture.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 100)
    result = sniff_file(path)
    assert not result.is_data
    assert "extension" in result.reason.lower() or "расширение" in result.reason


def test_sniff_empty_file(tmp_path: Path):
    path = tmp_path / "empty.csv"
    path.write_bytes(b"")
    assert not sniff_file(path).is_data
