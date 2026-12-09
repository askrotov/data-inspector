"""Data models with pipeline stages. Package models, file records.py.

Stages:
  F   - source, as read
  Fo  - outlier-free
  Fm  - gap-free, imputed straight from F, outliers kept
  Fom - outlier-free and gap-free

Lineage: Fo.parent -> F, Fm.parent -> F, Fom.parent -> Fo. Stage
matching for statistics comparison walks the lineage and the full
file name, never column names.

The stage field stores the machine code, human readable captions
come from i18n so that the same records render in any language.

eq=False is required: the generated dataclass __eq__ would compare
DataFrame fields and raise on ambiguous truth value.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pandas as pd

import i18n

STAGE_CODES = i18n.STAGE_CODES


def stage_labels() -> dict[str, str]:
    """Captions of the stages for the current language."""
    return {code: i18n.stage_label(code) for code in STAGE_CODES}


# Kept for existing imports, resolves once at import time.
STAGE_LABELS = stage_labels()


@dataclass(eq=False)
class ReadParams:
    """Per file read parameters, auto detection plus manual override."""
    encoding: str = "utf-8"
    sep: str = ";"
    decimal: str = ","
    skiprows: int = 0
    header: int = 0  # the header is always a single row


@dataclass(eq=False)
class TableRecord:
    """One table on one stage. Every xlsx sheet is a separate record."""
    source_path: Path
    sheet: Optional[str] = None
    params: ReadParams = field(default_factory=ReadParams)
    df: Optional[pd.DataFrame] = None
    transposed: bool = False
    n_rows: int = 0
    n_cols: int = 0
    dtypes: dict = field(default_factory=dict)
    stage: str = "F"
    parent: Optional["TableRecord"] = None

    @property
    def stage_label(self) -> str:
        return i18n.stage_label(self.stage)

    @property
    def display_name(self) -> str:
        name = self.source_path.name
        if self.sheet:
            name = f"{name} [{self.sheet}]"
        return name

    @property
    def full_name(self) -> str:
        """Full file name used as the key in report tables."""
        if self.sheet:
            return f"{self.source_path} [{self.sheet}]"
        return str(self.source_path)

    def root_record(self) -> "TableRecord":
        """The source record at the end of the lineage chain."""
        node = self
        while node.parent is not None:
            node = node.parent
        return node

    def update_passport(self) -> None:
        if self.df is None:
            self.n_rows = self.n_cols = 0
            self.dtypes = {}
            return
        self.n_rows, self.n_cols = self.df.shape
        self.dtypes = {str(c): str(t) for c, t in self.df.dtypes.items()}

    def flat_name(self, root: Path, suffix: str = ".csv") -> str:
        """Flat output name, directory separators replaced by underscores."""
        try:
            rel = self.source_path.relative_to(root)
        except ValueError:
            rel = Path(self.source_path.name)
        stem = "_".join(rel.with_suffix("").parts)
        if self.sheet:
            stem = f"{stem}_{self.sheet}"
        return stem + suffix

    def mirror_relpath(self, root: Path, suffix: str = ".csv") -> Path:
        """Mirror of the source directory tree."""
        try:
            rel = self.source_path.relative_to(root)
        except ValueError:
            rel = Path(self.source_path.name)
        rel = rel.with_suffix(suffix)
        if self.sheet:
            rel = rel.with_name(f"{rel.stem}_{self.sheet}{suffix}")
        return rel


class Registry:
    """Registry of records across all stages.

    replace_or_add implements the version rule: reprocessing the same
    parent into the same stage replaces the previous result and returns
    the replaced record so the caller can warn the user.
    """

    def __init__(self, name: str):
        self.name = name
        self._records: list[TableRecord] = []

    def add(self, record: TableRecord) -> None:
        self._records.append(record)

    def replace_or_add(self, record: TableRecord) -> Optional[TableRecord]:
        for index, existing in enumerate(self._records):
            if existing.stage == record.stage \
                    and existing.parent is record.parent \
                    and record.parent is not None:
                self._records[index] = record
                return existing
        self._records.append(record)
        return None

    def extend(self, records) -> None:
        self._records.extend(records)

    def remove(self, record: TableRecord) -> None:
        self._records = [r for r in self._records if r is not record]

    def descendants(self, record: TableRecord) -> list[TableRecord]:
        """Every record whose lineage contains record.

        Needed for cascading removal: deleting a source record must
        also drop its derived stages, otherwise they keep a broken
        lineage and comparison misbehaves.
        """
        found: list[TableRecord] = []
        for candidate in self._records:
            if candidate is record:
                continue
            node = candidate.parent
            while node is not None:
                if node is record:
                    found.append(candidate)
                    break
                node = node.parent
        return found

    def clear(self) -> None:
        self._records.clear()

    def by_stage(self, stage: str) -> list[TableRecord]:
        return [r for r in self._records if r.stage == stage]

    def children(self, parent: TableRecord, stage: str
                 ) -> Optional[TableRecord]:
        for record in self._records:
            if record.parent is parent and record.stage == stage:
                return record
        return None

    def __iter__(self):
        return iter(self._records)

    def __len__(self) -> int:
        return len(self._records)

    def __getitem__(self, index: int) -> TableRecord:
        return self._records[index]
