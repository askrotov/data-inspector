"""Virtual table model. Package ui, file table_model.py.

QAbstractTableModel serves only the visible cells, so a table with a
million rows is never copied into widgets. Outlier highlighting: the
model accepts a boolean mask of the same shape and paints flagged cells
through BackgroundRole. Number formatting is done lazily in data().

Header captions: a column whose name is a machine key of core.schema is
rendered through i18n.column_label, so every summary panel gets localized
headers automatically. Columns that come from the user's own data keep
their original names untouched.
"""
from __future__ import annotations

import math

import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QColor

import i18n

OUTLIER_COLOR = QColor(255, 120, 120, 110)

# machine keys of the internal report tables, resolved once
_SCHEMA_KEYS = set(i18n.COLUMN_LABELS["en"])


def format_cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        if value == int(value) and abs(value) < 1e15:
            return str(int(value))
        return f"{value:.6g}"
    if isinstance(value, bool):
        return "true" if value else "false"
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value)


class DataFrameModel(QAbstractTableModel):
    def __init__(self, df: pd.DataFrame, parent=None,
                 highlight: pd.DataFrame | None = None):
        super().__init__(parent)
        self._df = df
        self._values = df.to_numpy(dtype=object)
        self._mask = None
        if highlight is not None:
            self.set_highlight(highlight)

    def set_highlight(self, highlight: pd.DataFrame | None) -> None:
        if highlight is None:
            self._mask = None
        else:
            self._mask = highlight.to_numpy(dtype=bool)
        top = self.index(0, 0)
        bottom = self.index(self.rowCount() - 1, self.columnCount() - 1)
        if top.isValid() and bottom.isValid():
            self.dataChanged.emit(
                top, bottom, [Qt.ItemDataRole.BackgroundRole]
            )

    def rowCount(self, parent=QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return self._values.shape[0]

    def columnCount(self, parent=QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return self._values.shape[1]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row, column = index.row(), index.column()
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return format_cell(self._values[row, column])
        if role == Qt.ItemDataRole.BackgroundRole:
            if self._mask is not None and self._mask[row, column]:
                return OUTLIER_COLOR
            return None
        if role == Qt.ItemDataRole.TextAlignmentRole:
            value = self._values[row, column]
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return int(
                    Qt.AlignmentFlag.AlignRight
                    | Qt.AlignmentFlag.AlignVCenter
                )
            return int(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            name = str(self._df.columns[section])
            if name in _SCHEMA_KEYS:
                return i18n.column_label(name)
            return name
        return str(self._df.index[section])

    def dataframe(self) -> pd.DataFrame:
        return self._df
