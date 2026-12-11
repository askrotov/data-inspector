"""Modal dialogs for result tables. Package ui, file dialogs.py.

Passive tables that only display results, such as the outlier summary
or the spline residual statistics, open in modal windows instead of
occupying the side panel. The dialogs are read-only and offer CSV
export of the shown frame. A dialog is built from fresh data on every
open, so stale content cannot linger on screen.
"""
from __future__ import annotations

import pandas as pd
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableView,
    QVBoxLayout,
)

import texts
from ui.table_model import DataFrameModel


class TableDialog(QDialog):
    """Read-only table in a modal window with CSV export."""

    def __init__(self, title: str, df: pd.DataFrame, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(820, 480)
        self._df = df

        root = QVBoxLayout(self)

        self.view = QTableView(self)
        self.view.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self.view.setAlternatingRowColors(True)
        self.view.verticalHeader().setDefaultSectionSize(22)
        self.view.setModel(DataFrameModel(df, self.view))
        self.view.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        root.addWidget(self.view)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        export = QPushButton(texts.t("dlg_export_csv"), self)
        export.clicked.connect(self._export_csv)
        buttons.addWidget(export)
        close = QPushButton(texts.t("dlg_close"), self)
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        root.addLayout(buttons)

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, texts.t("dlg_export_csv"), "table.csv", "CSV (*.csv)"
        )
        if not path:
            return
        try:
            self._df.to_csv(path, index=False, encoding="utf-8-sig")
        except OSError:
            pass


class SummaryDialog(TableDialog):
    """Outlier summary per column."""

    def __init__(self, df: pd.DataFrame, parent=None) -> None:
        super().__init__(texts.t("dlg_summary"), df, parent)


class ResidualsDialog(TableDialog):
    """Spline residual statistics."""

    def __init__(self, df: pd.DataFrame, parent=None) -> None:
        super().__init__(texts.t("dlg_residuals"), df, parent)
