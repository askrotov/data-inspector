"""Directory tree with checkboxes. Package ui, file tree_panel.py.

Tri-state checkboxes: checking a directory cascades to everything
inside, the parent state is recomputed automatically. Search is
debounced by 300 ms through a recursive filtering proxy.

All captions come from texts and i18n, so retranslate() rebuilds the
visible strings without touching the tree structure.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import (
    QSortFilterProxyModel,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

import i18n
import texts
from core.scanner import ScanEntry
from core.sniffer import DATA_EXTENSIONS, SniffResult

PATH_ROLE = Qt.ItemDataRole.UserRole + 1
SNIFF_ROLE = Qt.ItemDataRole.UserRole + 2
IS_DIR_ROLE = Qt.ItemDataRole.UserRole + 3

HEADERS = ["name", "data_flag", "size"]


def _human_size(size: int) -> str:
    value = float(size)
    units = ("B", "KB", "MB", "GB") if not i18n.is_russian() else ("Б", "КБ", "МБ", "ГБ")
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.0f} {unit}" if unit == units[0] else f"{value:.1f} {unit}"
        value /= 1024
    return ""


class TreePanel(QWidget):
    selectionCountChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items: dict[Path, QStandardItem] = {}
        self._checked_files = 0
        self._bulk_update = False

        self.model = QStandardItemModel(0, 3, self)
        self.model.setHorizontalHeaderLabels(
            [texts.t(name) for name in HEADERS]
        )

        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterKeyColumn(0)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.proxy.setRecursiveFilteringEnabled(True)

        self.view = QTreeView(self)
        self.view.setModel(self.proxy)
        self.view.setUniformRowHeights(True)
        self.view.setSortingEnabled(True)
        self.view.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        header = self.view.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2):
            header.setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )

        self.search = QLineEdit(self)
        self.search.setPlaceholderText(texts.t("search_placeholder"))
        self.search.setClearButtonEnabled(True)
        self.counter = QLabel("", self)
        self._update_counter()

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(300)
        self._debounce.timeout.connect(
            lambda: self.proxy.setFilterFixedString(self.search.text())
        )
        self.search.textChanged.connect(lambda _: self._debounce.start())

        top = QHBoxLayout()
        top.addWidget(self.search, 1)
        top.addWidget(self.counter)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.view)

        self.model.itemChanged.connect(self._on_item_changed)

    # ------------------------------------------------------------------
    def retranslate(self) -> None:
        self.model.setHorizontalHeaderLabels(
            [texts.t(name) for name in HEADERS]
        )
        self.search.setPlaceholderText(texts.t("search_placeholder"))
        self._update_counter()
        self.refresh_marks()

    def _update_counter(self) -> None:
        self.counter.setText(texts.t("selected_files", self._checked_files))

    def populate(self, root: Path, entries: list[ScanEntry]) -> None:
        self.model.removeRows(0, self.model.rowCount())
        self._items.clear()
        self._checked_files = 0
        root_item = self.model.invisibleRootItem()
        self._items[root] = root_item

        for entry in entries:
            parent = self._items.get(entry.path.parent, root_item)
            name_item = QStandardItem(entry.path.name)
            name_item.setEditable(False)
            name_item.setCheckable(True)
            name_item.setCheckState(Qt.CheckState.Unchecked)
            name_item.setData(entry.path, PATH_ROLE)
            name_item.setData(entry.is_dir, IS_DIR_ROLE)
            if entry.is_dir:
                name_item.setAutoTristate(True)
                mark_text, size_text = "", ""
            else:
                candidate = entry.path.suffix.lower() in DATA_EXTENSIONS
                mark_text = "?" if candidate else texts.t("no_data")
                size_text = _human_size(entry.size)
            mark_item = QStandardItem(mark_text)
            size_item = QStandardItem(size_text)
            for item in (mark_item, size_item):
                item.setEditable(False)
            parent.appendRow([name_item, mark_item, size_item])
            self._items[entry.path] = name_item

        self._update_counter()

    def set_marks(self, results: dict[Path, SniffResult]) -> None:
        self._marks = results
        self.refresh_marks()

    def refresh_marks(self) -> None:
        """Repaint the data column, also used after a language change."""
        for path, result in getattr(self, "_marks", {}).items():
            name_item = self._items.get(path)
            if name_item is None:
                continue
            parent = name_item.parent() or self.model.invisibleRootItem()
            mark_item = parent.child(name_item.row(), 1)
            mark_item.setText("да" if result.is_data and i18n.is_russian()
                              else ("yes" if result.is_data else texts.t("no_data")))
            mark_item.setToolTip(result.reason)
            name_item.setData(result, SNIFF_ROLE)

    # ------------------------------------------------------------------
    def _on_item_changed(self, item: QStandardItem) -> None:
        if self._bulk_update or item.column() != 0:
            return
        state = item.checkState()
        if item.data(IS_DIR_ROLE):
            if state == Qt.CheckState.PartiallyChecked:
                return
            self._bulk_update = True
            try:
                self._cascade(item, state)
            finally:
                self._bulk_update = False
            self._recount()
        else:
            if state == Qt.CheckState.Checked:
                self._checked_files += 1
            elif state == Qt.CheckState.Unchecked:
                self._checked_files = max(0, self._checked_files - 1)
            self._update_counter()
            self.selectionCountChanged.emit(self._checked_files)

    def _cascade(self, dir_item: QStandardItem, state: Qt.CheckState) -> None:
        for row in range(dir_item.rowCount()):
            child = dir_item.child(row, 0)
            child.setCheckState(state)
            if child.data(IS_DIR_ROLE):
                self._cascade(child, state)

    def _recount(self) -> None:
        count = 0
        stack = [self.model.invisibleRootItem()]
        while stack:
            item = stack.pop()
            for row in range(item.rowCount()):
                child = item.child(row, 0)
                if child.data(IS_DIR_ROLE):
                    stack.append(child)
                elif child.checkState() == Qt.CheckState.Checked:
                    count += 1
        self._checked_files = count
        self._update_counter()
        self.selectionCountChanged.emit(count)

    # ------------------------------------------------------------------
    def selected_files(self) -> list[tuple[Path, SniffResult | None]]:
        """Checked files with their sniff results for the loader."""
        selected = []
        stack = [self.model.invisibleRootItem()]
        while stack:
            item = stack.pop()
            for row in range(item.rowCount()):
                child = item.child(row, 0)
                if child.data(IS_DIR_ROLE):
                    stack.append(child)
                elif child.checkState() == Qt.CheckState.Checked:
                    selected.append((child.data(PATH_ROLE), child.data(SNIFF_ROLE)))
        return selected
