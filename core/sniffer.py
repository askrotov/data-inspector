"""Marking of potential data files. Package core, file sniffer.py.

Only the first 64 KB are sampled, the whole file is never read. A file
counts as data when it has a table extension, the share of printable
characters is at least 0.85 and one of the candidate separators gives a
predominant column count over the sample lines. Stability is measured by
the mode of the counters with a share of at least 0.8, so a few junk
lines at the top do not break detection. For the whitespace separator a
minimum share of numeric fields is additionally required, otherwise
plain prose and logs look like aligned tables.

The decimal separator is detected right away and stored for the loader
and the exporter: by default output files inherit the separators of the
source file.

Messages are machine strings in English, they reach tooltips and logs.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import chardet

SNIFF_BYTES = 65536
DATA_EXTENSIONS = {".csv", ".txt", ".xlsx"}
CANDIDATE_SEPS = [";", ",", "\t", r"\s+"]
PRINTABLE_MIN = 0.85
STABILITY_MIN = 0.8
NUMERIC_SHARE_MIN = 0.4
NUMERIC_RE = re.compile(
    r"^[+-]?(\d{1,3}([.,]\d+)?|\d*[.,]\d+)([eE][+-]?\d+)?$"
)


@dataclass
class SniffResult:
    is_data: bool = False
    encoding: str = ""
    sep: str = ""
    decimal: str = "."
    reason: str = ""


def _detect_decimal(lines: list[str], sep: str) -> str:
    if sep == ",":
        return "."
    body = "\n".join(lines[1:])
    if re.search(r"\d,\d", body) and not re.search(r"\d\.\d", body):
        return ","
    return "."


def _stable_columns(counts: list[int]) -> int | None:
    if not counts:
        return None
    value, freq = Counter(counts).most_common(1)[0]
    if value < 2:
        return None
    if freq / len(counts) < STABILITY_MIN:
        return None
    return value


def _numeric_share(lines: list[str], sep: str) -> float:
    fields = []
    for line in lines[1:]:
        fields.extend(re.split(sep, line.strip()))
    if not fields:
        return 0.0
    hits = sum(1 for f in fields if NUMERIC_RE.match(f))
    return hits / len(fields)


def sniff_file(path: Path) -> SniffResult:
    ext = path.suffix.lower()
    if ext not in DATA_EXTENSIONS:
        return SniffResult(reason="not a table extension")
    try:
        with open(path, "rb") as handle:
            sample = handle.read(SNIFF_BYTES)
    except OSError as exc:
        return SniffResult(reason=f"cannot read: {exc}")
    if not sample:
        return SniffResult(reason="empty file")

    if ext == ".xlsx":
        if sample[:2] == b"PK":
            return SniffResult(is_data=True, reason="xlsx")
        return SniffResult(reason="broken xlsx")

    detection = chardet.detect(sample)
    encoding = detection.get("encoding") or "utf-8"
    try:
        text = sample.decode(encoding, errors="replace")
    except LookupError:
        encoding = "utf-8"
        text = sample.decode(encoding, errors="replace")

    printable = sum(
        1 for ch in text if ch.isprintable() or ch in "\n\r\t"
    ) / max(len(text), 1)
    if printable < PRINTABLE_MIN:
        return SniffResult(reason="binary content")

    lines = [ln for ln in text.splitlines() if ln.strip()][:11]
    if len(lines) > 2:
        lines = lines[:-1]  # the last sample line may be cut off
    if len(lines) < 2:
        return SniffResult(reason="too few lines")

    best = None
    for sep in CANDIDATE_SEPS:
        counts = [len(re.split(sep, ln.strip())) for ln in lines]
        n_cols = _stable_columns(counts)
        if n_cols is None:
            continue
        if sep == r"\s+" and _numeric_share(lines, sep) < NUMERIC_SHARE_MIN:
            continue
        best = (sep, n_cols)
        break
    if best is None:
        return SniffResult(reason="no stable columns")

    sep, n_cols = best
    decimal = _detect_decimal(lines, sep)
    return SniffResult(
        is_data=True,
        encoding=encoding,
        sep=sep,
        decimal=decimal,
        reason=f"{n_cols} columns, separator {sep!r}",
    )
