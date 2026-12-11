"""Batch processing and diagnostics dialogs. Package ui, file batch_dialog.py.

One method and threshold for the whole group of global criteria. For
the spline the axis column and the column set are per file, smoothing
and criterion are shared. The axis is a column of the file, row numbers
are not offered. Column selection opens a checkbox list.

Both batch dialogs offer edge protection, a checkbox on by default. The
first and the last valid point of a column is a real reading, the first
mass of a sample that gains moisture is the usual case, and a global
criterion flags it every time. The rule itself lives in core/batch.py,
the dialog only carries the choice.

Every combo stores machine keys as item data and shows localized
captions, so a language change cannot alter what the core receives.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import i18n
from core.outliers import DEFAULT_THRESHOLDS
from core.spline import SplineParams

CRITERIA = i18n.CRITERIA_KEYS
SMOOTHING_KEYS = ["relative", "absolute"]

EDGES_LABEL = ("Keep edge points", "Не удалять крайние точки")
EDGES_TIP = (
    "The first and the last valid point of a column are never deleted",
    "Первая и последняя заполненная точка колонки не удаляются",
)


def _tr(en: str, ru: str) -> str:
    return ru if i18n.is_russian() else en


def _edges_checkbox(parent: QWidget) -> QCheckBox:
    check = QCheckBox(_tr(*EDGES_LABEL), parent)
    check.setToolTip(_tr(*EDGES_TIP))
    check.setChecked(True)
    return check


class OutliersDiagnoseDialog(QDialog):
    """Method and threshold for a read-only outlier scan."""

    def __init__(self, stage_label: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(
            _tr(f"Outlier diagnostics - {stage_label}",
                f"Диагностика выбросов - {stage_label}")
        )

        self.method = QComboBox(self)
        self.method.addItems(list(DEFAULT_THRESHOLDS.keys()))
        self.threshold = QDoubleSpinBox(self)
        self.threshold.setRange(0.1, 100.0)
        self.threshold.setSingleStep(0.1)
        self.threshold.setValue(DEFAULT_THRESHOLDS["IQR"])
        self.method.currentTextChanged.connect(
            lambda m: self.threshold.setValue(DEFAULT_THRESHOLDS[m])
        )

        form = QFormLayout()
        form.addRow(_tr("Method", "Метод"), self.method)
        form.addRow(_tr("Threshold", "Порог"), self.threshold)

        note = QLabel(
            _tr("Only a per column summary is computed, data is not changed.",
                "Считается только сводка по колонкам, данные не изменяются."),
            self,
        )
        note.setWordWrap(True)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(buttons)

    def values(self) -> tuple[str, float]:
        return self.method.currentText(), self.threshold.value()


class BatchOutliersDialog(QDialog):
    def __init__(self, n_files: int, n_existing: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle(
            _tr(f"Batch outlier processing - files: {n_files}",
                f"Пакетная обработка выбросов - файлов: {n_files}")
        )

        self.method = QComboBox(self)
        self.method.addItems(list(DEFAULT_THRESHOLDS.keys()))
        self.threshold = QDoubleSpinBox(self)
        self.threshold.setRange(0.1, 100.0)
        self.threshold.setSingleStep(0.1)
        self.threshold.setValue(DEFAULT_THRESHOLDS["IQR"])
        self.method.currentTextChanged.connect(
            lambda m: self.threshold.setValue(DEFAULT_THRESHOLDS[m])
        )
        self.edges_check = _edges_checkbox(self)

        form = QFormLayout()
        form.addRow(_tr("Method", "Метод"), self.method)
        form.addRow(_tr("Threshold", "Порог"), self.threshold)
        form.addRow("", self.edges_check)

        self.note = QLabel(
            _tr(
                "Outliers will be replaced with NaN in every source file, "
                "results appear on the outlier-free stage.",
                "Выбросы будут заменены на NaN во всех исходных файлах, "
                "результаты появятся на стадии без выбросов.",
            ),
            self,
        )
        self.note.setWordWrap(True)
        if n_existing > 0:
            self.note.setText(
                self.note.text() + " " + _tr(
                    f"Warning: {n_existing} previous results will be replaced.",
                    f"Внимание: {n_existing} прежних результатов будут заменены.",
                )
            )

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.note)
        layout.addWidget(buttons)

    def values(self) -> tuple[str, float]:
        return self.method.currentText(), self.threshold.value()

    def keep_edges(self) -> bool:
        return self.edges_check.isChecked()


class BatchMissingDialog(QDialog):
    def __init__(self, n_f: int, n_fo: int, n_existing: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_tr("Batch gap processing",
                               "Пакетная обработка пропусков"))

        self.source = QComboBox(self)
        self.source.addItem(
            _tr(f"Source F, files: {n_f}", f"Исходные F, файлов: {n_f}"), "F"
        )
        self.source.addItem(
            _tr(f"Outlier-free Fo, files: {n_fo}", f"Без выбросов Fo, файлов: {n_fo}"),
            "Fo",
        )
        self.source.setEnabled(n_f > 0 and n_fo > 0)
        if n_f == 0:
            self.source.setCurrentIndex(1)

        self.mode = QComboBox(self)
        self.mode.addItem(_tr("fill", "заполнение"), "fill")
        self.mode.addItem(_tr("drop rows with any gap",
                              "удаление строк с любым пропуском"), "any")
        self.mode.addItem(_tr("drop fully empty rows",
                              "удаление полностью пустых строк"), "all")
        self.fill_method = QComboBox(self)
        for key in i18n.METHOD_KEYS:
            self.fill_method.addItem(i18n.method_label(key), key)
        self.fill_method.setCurrentIndex(
            i18n.METHOD_KEYS.index(i18n.FILL_DEFAULT)
        )
        self.direction = QComboBox(self)
        for key in i18n.DIRECTION_KEYS:
            self.direction.addItem(i18n.direction_label(key), key)
        self.series_limit = QSpinBox(self)
        self.series_limit.setRange(0, 100000)
        self.series_limit.setValue(0)
        self.constant = QDoubleSpinBox(self)
        self.constant.setRange(-1e12, 1e12)
        self.constant.setValue(0.0)
        self.mode.currentIndexChanged.connect(self._update_mode)

        form = QFormLayout()
        form.addRow(_tr("Source", "Источник"), self.source)
        form.addRow(_tr("Mode", "Режим"), self.mode)
        form.addRow(_tr("Method", "Метод"), self.fill_method)
        form.addRow(_tr("Direction", "Направление"), self.direction)
        form.addRow(_tr("Run limit", "Лимит серии"), self.series_limit)
        form.addRow(_tr("Constant", "Константа"), self.constant)

        self.note = QLabel(
            _tr(
                "From F you get a gap-free branch that keeps outliers, "
                "from Fo a fully cleaned branch.",
                "Из F получится ветка без пропусков с сохранёнными выбросами, "
                "из Fo - полностью очищенная ветка.",
            ),
            self,
        )
        self.note.setWordWrap(True)
        if n_existing > 0:
            self.note.setText(
                self.note.text() + " " + _tr(
                    f"Warning: up to {n_existing} previous results will be replaced.",
                    f"Внимание: до {n_existing} прежних результатов будут заменены.",
                )
            )

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.note)
        layout.addWidget(buttons)

    def _update_mode(self, *_) -> None:
        filling = self.mode.currentData() == "fill"
        for widget in (self.fill_method, self.direction,
                       self.series_limit, self.constant):
            widget.setEnabled(filling)

    def values(self) -> dict:
        mode = self.mode.currentData()
        return {
            "source_stage": self.source.currentData(),
            "method": self.fill_method.currentData(),
            "direction": self.direction.currentData(),
            "limit": self.series_limit.value(),
            "constant": self.constant.value(),
            "drop_mode": None if mode == "fill" else mode,
        }


class ColumnsPicker(QWidget):
    """Button with the chosen column count and a checkbox dialog."""

    def __init__(self, record, store: dict, parent=None):
        super().__init__(parent)
        self.record = record
        self.store = store
        self.names = [
            str(c) for c in record.df.select_dtypes(include="number").columns
        ]
        store.setdefault(record.full_name, list(self.names))

        self.button = QPushButton("", self)
        self.button.clicked.connect(self._edit)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 0, 2, 0)
        layout.addWidget(self.button)
        self._update_text()

    def _update_text(self) -> None:
        chosen = self.store.get(self.record.full_name, [])
        self.button.setText(
            _tr(f"columns {len(chosen)} of {len(self.names)}",
                f"колонок {len(chosen)} из {len(self.names)}")
        )

    def set_all(self, checked: bool) -> None:
        self.store[self.record.full_name] = list(self.names) if checked else []
        self._update_text()

    def _edit(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(
            _tr(f"Columns - {self.record.display_name}",
                f"Колонки - {self.record.display_name}")
        )
        dialog.resize(360, 420)

        list_widget = QListWidget(dialog)
        chosen = set(self.store.get(self.record.full_name, []))
        for name in self.names:
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if name in chosen
                else Qt.CheckState.Unchecked
            )
            list_widget.addItem(item)

        all_check = QCheckBox(_tr("select all", "выделить все"), dialog)
        all_check.setChecked(bool(self.names) and len(chosen) == len(self.names))
        all_check.toggled.connect(
            lambda state: [
                list_widget.item(row).setCheckState(
                    Qt.CheckState.Checked if state else Qt.CheckState.Unchecked
                )
                for row in range(list_widget.count())
            ]
        )

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            parent=dialog,
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        layout = QVBoxLayout(dialog)
        layout.addWidget(list_widget, 1)
        layout.addWidget(all_check)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.store[self.record.full_name] = [
            list_widget.item(row).text()
            for row in range(list_widget.count())
            if list_widget.item(row).checkState() == Qt.CheckState.Checked
        ]
        self._update_text()


class BatchSplineDialog(QDialog):
    """Spline residuals in batch. Shared settings plus a per file table
    with the axis column and the column set."""

    def __init__(self, records: list, n_existing: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle(
            _tr(f"Batch spline - files: {len(records)}",
                f"Пакетный сплайн - файлов: {len(records)}")
        )
        self.resize(940, 640)
        self._columns: dict[str, list[str]] = {}
        self._pickers: list[ColumnsPicker] = []

        self.spline_mode = QComboBox(self)
        for key in SMOOTHING_KEYS:
            self.spline_mode.addItem(
                _tr("relative", "относительное") if key == "relative"
                else _tr("absolute", "абсолютное"), key
            )
        self.relative = QDoubleSpinBox(self)
        self.relative.setRange(1e-4, 1e4)
        self.relative.setDecimals(4)
        self.relative.setValue(1.0)
        self.relative.setToolTip(
            _tr("s = coefficient * number of points * variance",
                "s = коэффициент * число точек * дисперсия")
        )
        self.absolute = QDoubleSpinBox(self)
        self.absolute.setRange(0.0, 1e12)
        self.absolute.setDecimals(6)
        self.absolute.setEnabled(False)
        self.criterion = QComboBox(self)
        self.criterion.addItems(CRITERIA)
        self.threshold = QDoubleSpinBox(self)
        self.threshold.setRange(0.1, 100.0)
        self.threshold.setValue(3.0)
        self.passes = QSpinBox(self)
        self.passes.setRange(1, 5)
        self.passes.setValue(1)
        self.passes.setToolTip(
            _tr("Each next pass builds the spline without flagged points",
                "Каждый следующий прогон строит сплайн без отмеченных точек")
        )
        self.export_fits = QCheckBox(
            _tr("Export fit to csv", "Выгрузить аппроксимацию в csv"), self
        )
        self.export_fits.setChecked(True)
        self.edges_check = _edges_checkbox(self)
        self.spline_mode.currentIndexChanged.connect(self._update_mode)

        form = QFormLayout()
        form.addRow(_tr("Smoothing", "Сглаживание"), self.spline_mode)
        form.addRow(_tr("Relative coefficient", "Относительный коэффициент"),
                    self.relative)
        form.addRow(_tr("s scipy", "s scipy"), self.absolute)
        form.addRow(_tr("Residual criterion", "Критерий остатков"), self.criterion)
        form.addRow(_tr("Threshold", "Порог"), self.threshold)
        form.addRow(_tr("Passes", "Число прогонов"), self.passes)
        form.addRow(_tr("Csv files", "Файлы csv"), self.export_fits)
        form.addRow("", self.edges_check)

        self.table = QTableWidget(len(records), 3, self)
        self.table.setHorizontalHeaderLabels([
            _tr("File", "Файл"),
            _tr("Axis X - column", "Ось X - колонка"),
            _tr("Columns", "Колонки"),
        ])
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(2, 200)

        for row, record in enumerate(records):
            name_item = QTableWidgetItem(record.display_name)
            name_item.setToolTip(record.full_name)
            name_item.setData(Qt.ItemDataRole.UserRole, record.full_name)
            self.table.setItem(row, 0, name_item)
            self.table.setCellWidget(row, 1, self._axis_combo(record))
            picker = ColumnsPicker(record, self._columns, self)
            self._pickers.append(picker)
            self.table.setCellWidget(row, 2, picker)

        self.select_all = QCheckBox(
            _tr("All numeric columns in all files",
                "Все числовые колонки во всех файлах"), self
        )
        self.select_all.setChecked(True)
        self.select_all.toggled.connect(self._toggle_all)

        self.note = QLabel(
            _tr(
                "The spline is built along the chosen axis column for every "
                "column, an outlier is the deviation from the spline. Columns "
                "are chosen with the button in the file row.",
                "Сплайн строится по выбранной колонке оси X каждой колонки "
                "файла, выброс определяется по отклонению от сплайна. "
                "Колонки выбираются кнопкой в строке файла.",
            ),
            self,
        )
        self.note.setWordWrap(True)
        if n_existing > 0:
            self.note.setText(
                self.note.text() + " " + _tr(
                    f"Warning: {n_existing} previous results will be replaced.",
                    f"Внимание: {n_existing} прежних результатов будут заменены.",
                )
            )

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        left = QWidget(self)
        left_layout = QVBoxLayout(left)
        left_layout.addLayout(form)
        left_layout.addWidget(self.select_all)
        left_layout.addWidget(self.note)
        left_layout.addStretch(1)
        left.setMaximumWidth(360)

        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        splitter.addWidget(left)
        splitter.addWidget(self.table)
        splitter.setSizes([360, 580])

        layout = QVBoxLayout(self)
        layout.addWidget(splitter, 1)
        layout.addWidget(buttons)

    def _axis_combo(self, record) -> QComboBox:
        """The axis is a column of the file, row numbers are not offered."""
        combo = QComboBox(self)
        for column in record.df.columns:
            combo.addItem(str(column), str(column))
        return combo

    def _toggle_all(self, checked: bool) -> None:
        for picker in self._pickers:
            picker.set_all(checked)

    def _update_mode(self, *_) -> None:
        relative = self.spline_mode.currentData() == "relative"
        self.relative.setEnabled(relative)
        self.absolute.setEnabled(not relative)

    def values(self) -> tuple[dict, SplineParams]:
        per_file = {}
        for row in range(self.table.rowCount()):
            name = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            axis = self.table.cellWidget(row, 1).currentData() or ""
            per_file[name] = {
                "x_column": str(axis),
                "columns": list(self._columns.get(name, [])),
            }
        params = SplineParams(
            smoothing_mode=self.spline_mode.currentData(),
            relative=self.relative.value(),
            absolute=self.absolute.value(),
            criterion=self.criterion.currentText(),
            threshold=self.threshold.value(),
        )
        return per_file, params

    def passes_count(self) -> int:
        return self.passes.value()

    def want_fits(self) -> bool:
        return self.export_fits.isChecked()

    def keep_edges(self) -> bool:
        return self.edges_check.isChecked()
