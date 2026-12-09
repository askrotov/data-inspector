"""Loading the selected files into the source list. Package core, file loader.py.

Read parameters come from the sniffer result, the dialog defaults
override the auto detection. Every non-empty xlsx sheet becomes a
separate TableRecord. Read errors are collected into a report instead of
being swallowed.

Separator and mode values are machine keys from i18n. Legacy Russian
captions are accepted as aliases so older callers keep working.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from core.sniffer import SniffResult
from models.records import ReadParams, TableRecord

AUTO = "auto"


@dataclass
class LoadError:
    path: Path
    sheet: str | None
    message: str


@dataclass
class LoadDefaults:
    """Global settings from the dialog. "auto" trusts the sniffer."""
    encoding: str = AUTO
    sep: str = AUTO
    decimal: str = AUTO
    skiprows: int = 0


# machine key to the actual separator
SEP_KEYS = {";": ";", ",": ",", "tab": "\t", "space": r"\s+"}
# kept for callers that still pass captions
SEP_CHOICES = {
    ";": ";", ",": ",", "табуляция": "\t", "пробелы": r"\s+",
    "tab": "\t", "space": r"\s+",
}


def _normalize(value: str, table: dict) -> str:
    if value in (AUTO, ""):
        return AUTO
    return table.get(value, value)


def resolve_params(path: Path, sniff: SniffResult | None,
                   defaults: LoadDefaults) -> ReadParams:
    params = ReadParams()
    params.skiprows = defaults.skiprows
    if sniff is not None and sniff.is_data and path.suffix.lower() != ".xlsx":
        params.encoding = sniff.encoding or "utf-8"
        params.sep = sniff.sep or ";"
        params.decimal = sniff.decimal or "."
    else:
        # xlsx or a file without a confident mark: regional pair
        params.encoding = "utf-8"
        params.sep = ";"
        params.decimal = ","
    if defaults.encoding != AUTO:
        params.encoding = defaults.encoding
    if defaults.sep != AUTO:
        params.sep = _normalize(defaults.sep, SEP_CHOICES)
    if defaults.decimal != AUTO:
        params.decimal = defaults.decimal
    if params.sep == "," and params.decimal == ",":
        # a decimal comma is impossible when fields are split by a comma
        params.decimal = "."
    return params


def _read_text_table(path: Path, params: ReadParams) -> pd.DataFrame:
    engine = "python" if params.sep == r"\s+" else "c"
    return pd.read_csv(
        path,
        sep=params.sep,
        decimal=params.decimal,
        encoding=params.encoding,
        skiprows=params.skiprows,
        header=0,
        engine=engine,
    )


def _read_excel_sheets(path: Path) -> dict[str, pd.DataFrame]:
    try:
        return pd.read_excel(path, sheet_name=None, engine="calamine")
    except ImportError:
        return pd.read_excel(path, sheet_name=None, engine="openpyxl")


def _describe_error(exc: Exception) -> str:
    """Error text with a hint when the cause is obvious."""
    message = f"{type(exc).__name__}: {exc}"
    text = str(exc).lower()
    if "tokenizing" in text or type(exc).__name__ == "ParserError":
        message += (
            ". There are probably service lines before the header, "
            "set the skip lines parameter"
        )
    elif "unknown" in text and "encoding" in text:
        message += ". Choose the encoding manually"
    return message


def load_one(path: Path, params: ReadParams
             ) -> tuple[list[TableRecord], list[LoadError]]:
    records: list[TableRecord] = []
    errors: list[LoadError] = []
    ext = path.suffix.lower()
    try:
        if ext == ".xlsx":
            sheets = _read_excel_sheets(path)
            for sheet_name, df in sheets.items():
                if df.empty:
                    continue
                record = TableRecord(source_path=path, sheet=str(sheet_name),
                                     params=params, df=df)
                record.update_passport()
                records.append(record)
            if not records:
                errors.append(LoadError(path, None, "all sheets are empty"))
        else:
            df = _read_text_table(path, params)
            record = TableRecord(source_path=path, params=params, df=df)
            record.update_passport()
            records.append(record)
    except Exception as exc:
        errors.append(LoadError(path, None, _describe_error(exc)))
    return records, errors


def load_files(selected, defaults: LoadDefaults,
               cancel_event=None, signals=None
               ) -> tuple[list[TableRecord], list[LoadError]]:
    """selected is a list of (path, SniffResult or None) pairs."""
    all_records: list[TableRecord] = []
    all_errors: list[LoadError] = []
    total = len(selected)
    for index, (path, sniff) in enumerate(selected):
        if cancel_event is not None and cancel_event.is_set():
            break
        params = resolve_params(path, sniff, defaults)
        records, errors = load_one(path, params)
        all_records.extend(records)
        all_errors.extend(errors)
        if signals is not None and (index % 10 == 0 or index == total - 1):
            percent = int(100 * (index + 1) / max(total, 1))
            signals.progress.emit(
                percent, f"Loading: {index + 1} of {total}"
            )
    return all_records, all_errors
