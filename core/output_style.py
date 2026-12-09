"""Style of the output files. Package core, file output_style.py.

Single source of truth for separators and encoding of every exported
file: data, statistics, reports, comparisons and the manifest.

Modes are machine keys and are never translated:
  inherit  - data files inherit the separators of the source file,
             reports use the regional pair, semicolon and decimal comma
  regional - every output file uses a semicolon and a decimal comma
  dot      - every output file uses a comma and a decimal point

The choice is made once and persisted in ~/.data_inspector.json.
Legacy Russian mode values are accepted and normalized, so a settings
file written by an earlier version migrates automatically.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

SETTINGS_FILE = Path.home() / ".data_inspector.json"

MODE_INHERIT = "inherit"
MODE_REGIONAL = "regional"
MODE_DOT = "dot"

STYLE_KEYS = [MODE_INHERIT, MODE_REGIONAL, MODE_DOT]
# kept for imports that have not moved to i18n style labels yet
STYLE_MODES = STYLE_KEYS
ENCODINGS = ["utf-8-sig", "utf-8", "cp1251"]

# the pair used for reports when the mode inherits data separators
REPORTS_PAIR = (";", ",")

_LEGACY_MODES = {
    "как во входных файлах": MODE_INHERIT,
    "региональный (; и запятая)": MODE_REGIONAL,
    "точка (, и точка)": MODE_DOT,
}


def normalize_mode(value: str) -> str:
    """Machine key for a mode value in any spelling."""
    if value in STYLE_KEYS:
        return value
    return _LEGACY_MODES.get(value, MODE_INHERIT)


@dataclass
class OutputStyle:
    mode: str = MODE_INHERIT
    encoding: str = "utf-8-sig"

    def __post_init__(self) -> None:
        self.mode = normalize_mode(self.mode)
        if self.encoding not in ENCODINGS:
            self.encoding = "utf-8-sig"

    def data_separators(self, record) -> tuple[str, str]:
        """Separator pair for a data file, honouring inheritance."""
        if self.mode == MODE_REGIONAL:
            return ";", ","
        if self.mode == MODE_DOT:
            return ",", "."
        sep = record.params.sep
        decimal = record.params.decimal
        # spaces and tabs never appear in the output, regional pair instead
        if sep not in (",", ";"):
            sep, decimal = ";", ","
        if sep == "," and decimal == ",":
            decimal = "."
        return sep, decimal

    def reports_separators(self) -> tuple[str, str]:
        """Separator pair for statistics, reports, comparisons, manifest."""
        if self.mode == MODE_DOT:
            return ",", "."
        return REPORTS_PAIR

    def write_csv(self, df, path, record=None) -> None:
        """Write any output csv in the chosen style.
        record given means a data file, otherwise a report file."""
        if record is not None:
            sep, decimal = self.data_separators(record)
        else:
            sep, decimal = self.reports_separators()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(
            path, sep=sep, decimal=decimal,
            encoding=self.encoding, index=False,
        )

    # ------------------------------------------------------------------
    def save(self) -> None:
        try:
            SETTINGS_FILE.write_text(
                json.dumps({"mode": self.mode, "encoding": self.encoding},
                           ensure_ascii=False),
                encoding="utf-8",
            )
        except OSError:
            pass

    @classmethod
    def load(cls) -> "OutputStyle":
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            return cls(
                mode=normalize_mode(data.get("mode", MODE_INHERIT)),
                encoding=data.get("encoding", "utf-8-sig"),
            )
        except (OSError, ValueError):
            return cls()
