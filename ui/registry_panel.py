"""Registry panel with stages. Package ui, file registry_panel.py.

Stage filter, stage column, multiple row selection. Double click emits
recordActivated. The context menu and the Delete key emit
recordsRemoveRequested with the selected records. The save button emits
saveRecordRequested.

All captions come from i18n and texts, the underlying data keeps machine
keys, so switching the language and calling retranslate updates the whole
panel without touching the registry.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import i18n
import texts
from core import schema as S
from models.records import Registry

RECORD_ROLE = Qt.ItemDataRole.UserRole + 1

COLUMNS = [S.SOURCE, S.STAGE, S.ROWS, S.COLS, S.DTYPE, S.SEP]


class RegistryPanel(QWidget):
    recordActivated = Signal(object)
    saveRecordRequested = Signal(object)
    recordsRemoveRequested = Signal(list)

    def __init__(self, registry: Registry, parent=None):
        super().__init__(parent)
        self.registry = registry
        # self._shown: list[TableRecord] = [] if False else []
        self._shown = []

        self.title = QLabel("", self)
        self.stage_filter = QComboBox(self)
        self.stage_filter.addItem(texts.t("all_stages"), None)
        for code in i18n.STAGE_CODES:
            self.stage_filter.addItem(i18n.stage_label(code), code)
        self.stage_filter.currentIndexChanged.connect(lambda _: self.refresh())
        self.save_button = QPushButton(texts.t("apply_record"), self)
        self.save_button.setText("Сохранить запись" if i18n.is_russian()
                                 else "Save record")
        self.save_button.clicked.connect(self._on_save)
        self.remove_button = QPushButton(self)
        self.remove_button.setText("Удалить выбранные" if i18n.is_russian()
                                   else "Remove selected")
        self.remove_button.clicked.connect(self._on_remove)

        self.table = QTableWidget(0, len(COLUMNS), self)
        self.table.setHorizontalHeaderLabels(
            [i18n.column_label(name) for name in COLUMNS]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for index in range(1, len(COLUMNS)):
            header.setSectionResizeMode(
                index, QHeaderView.ResizeMode.ResizeToContents
            )
        self.table.doubleClicked.connect(self._on_double_click)

        top = QHBoxLayout()
        top.addWidget(self.title, 1)
        top.addWidget(self.stage_filter)
        top.addWidget(self.save_button)
        top.addWidget(self.remove_button)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.table)
        self.refresh()

    # ------------------------------------------------------------------
    def retranslate(self) -> None:
        self.stage_filter.blockSignals(True)
        current = self.stage_filter.currentData()
        self.stage_filter.clear()
        self.stage_filter.addItem(texts.t("all_stages"), None)
        for code in i18n.STAGE_CODES:
            self.stage_filter.addItem(i18n.stage_label(code), code)
        index = self.stage_filter.findData(current)
        self.stage_filter.setCurrentIndex(max(index, 0))
        self.stage_filter.blockSignals(False)
        self.save_button.setText("Сохранить запись" if i18n.is_russian()
                                 else "Save record")
        self.remove_button.setText("Удалить выбранные" if i18n.is_russian()
                                   else "Remove selected")
        self.table.setHorizontalHeaderLabels(
            [i18n.column_label(name) for name in COLUMNS]
        )
        self.refresh()

    def refresh(self) -> None:
        stage = self.stage_filter.currentData()
        self._shown = [
            r for r in self.registry
            if stage is None or r.stage == stage
        ]
        self.table.setRowCount(0)
        for record in self._shown:
            row = self.table.rowCount()
            self.table.insertRow(row)
            sep_text = record.params.sep
            if sep_text == r"\s+":
                sep_text = i18n.sep_label("space")
            elif sep_text == "\t":
                sep_text = i18n.sep_label("tab")
            params_text = (
                f"{record.params.encoding}, '{sep_text}', "
                f"{record.params.decimal}, skip {record.params.skiprows}"
            )
            values = [
                record.display_name,
                record.stage_label,
                str(record.n_rows),
                str(record.n_cols),
                ", ".join(sorted(set(record.dtypes.values()))),
                params_text,
            ]
            for column, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setData(RECORD_ROLE, record)
                item.setToolTip(record.full_name)
                self.table.setItem(row, column, item)
        self.title.setText(
            texts.t("registry_count", self.registry.name,
                    len(self._shown), len(self.registry))
        )

    def current_record(self):
        row = self.table.currentRow()
        if 0 <= row < len(self._shown):
            return self._shown[row]
        return None

    def selected_records(self) -> list:
        rows = sorted({index.row() for index in self.table.selectedIndexes()})
        return [self._shown[row] for row in rows if 0 <= row < len(self._shown)]

    # ------------------------------------------------------------------
    def _on_double_click(self, index) -> None:
        if 0 <= index.row() < len(self._shown):
            self.recordActivated.emit(self._shown[index.row()])

    def _on_save(self) -> None:
        record = self.current_record()
        if record is not None:
            self.saveRecordRequested.emit(record)

    def _on_remove(self) -> None:
        records = self.selected_records()
        if records:
            self.recordsRemoveRequested.emit(records)

    def _on_context_menu(self, position) -> None:
        index = self.table.indexAt(position)
        if index.isValid() and not self.table.selectionModel().isSelected(index):
            self.table.selectRow(index.row())
        records = self.selected_records()
        if not records:
            return
        menu = QMenu(self)
        if len(records) == 1:
            menu.addAction(records[0].display_name,
                           lambda: self.recordActivated.emit(records[0]))
            menu.addAction("Сохранить запись" if i18n.is_russian()
                           else "Save record",
                           lambda: self.saveRecordRequested.emit(records[0]))
        label = ("Удалить из списка, записей: {}" if i18n.is_russian()
                 else "Remove from list, records: {}")
        remove_action = menu.addAction(label.format(len(records)))
        remove_action.setShortcut(QKeySequence(Qt.Key.Key_Delete))
        remove_action.triggered.connect(
            lambda: self.recordsRemoveRequested.emit(records)
        )
        menu.exec(self.table.viewport().mapToGlobal(position))

    # ------------------------------------------------------------------
    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            records = self.selected_records()
            if records:
                self.recordsRemoveRequested.emit(records)
                event.accept()
                return
        super().keyPressEvent(event)
