"""Result panel for summaries. Package ui, file analysis_panel.py.

Statistics, gaps, outliers, residuals and comparison tabs. The result
is a summary DataFrame shown through the virtual model, sortable by
column header. Double click opens the source table.

Header captions come from i18n.column_label, the data keeps machine
keys from core.schema, so the same frame renders in any language.
"""
from __future__ import annotations

import pandas as pd
from PySide6.QtCore import QSortFilterProxyModel, Qt, Signal
from PySide6.QtWidgets import (
    QLabel,
    QTableView,
    QVBoxLayout,
    QWidget,
)

import i18n
import texts
from core import schema as S
from ui.table_model import DataFrameModel


class AnalysisPanel(QWidget):
    sourceActivated = Signal(str)

    def __init__(self, title_key: str, parent=None):
        super().__init__(parent)
        self._df = pd.DataFrame()
        self._title_key = title_key
        self.title_label = QLabel(self._caption(0), self)

        self.view = QTableView(self)
        self.view.setAlternatingRowColors(True)
        self.view.setSortingEnabled(True)
        self.view.doubleClicked.connect(self._on_double_click)

        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSortRole(Qt.ItemDataRole.DisplayRole)
        self.view.setModel(self.proxy)

        layout = QVBoxLayout(self)
        layout.addWidget(self.title_label)
        layout.addWidget(self.view)

    def _caption(self, rows: int) -> str:
        if rows == 0:
            return f"{texts.t(self._title_key)}: {texts.t('no_data')}"
        return f"{texts.t(self._title_key)}: {texts.t('rows_count', rows)}"

    def retranslate(self) -> None:
        """Refresh captions after a language change."""
        self.title_label.setText(self._caption(len(self._df)))
        if not self._df.empty:
            self.proxy.setSourceModel(DataFrameModel(self._df, self))

    def set_result(self, df: pd.DataFrame) -> None:
        self._df = df
        self.proxy.setSourceModel(DataFrameModel(df, self))
        self.title_label.setText(self._caption(len(df)))

    def result(self) -> pd.DataFrame:
        return self._df

    def _source_column(self):
        if S.SOURCE in self._df.columns:
            return S.SOURCE
        # legacy exports used the display caption of the source column
        for column in self._df.columns:
            if i18n.column_label(str(column)) == i18n.column_label(S.SOURCE):
                return column
        return None

    def _on_double_click(self, index) -> None:
        column = self._source_column()
        if column is None or self._df.empty:
            return
        source_index = self.proxy.mapToSource(index)
        if source_index.row() < 0 or source_index.row() >= len(self._df):
            return
        self.sourceActivated.emit(str(self._df.iloc[source_index.row()][column]))
