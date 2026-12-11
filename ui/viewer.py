"""View and clean window. Package ui, file viewer.py.

Stages 4 and 6 in one window. Virtual QTableView, top slice for large
tables, transposition per core/transpose.py. Cleaning blocks: outlier
method and threshold with preview, deletion to NaN, gap filling with
method and direction choice, row dropping. All commands work on a
working copy. "Apply to record" updates the record, "To cleaned data"
creates a new record.

Passive result tables, the outlier summary and the residual
statistics, open in modal dialogs from ui/dialogs.py. The panel keeps
controls and action buttons only, so stale tables cannot linger after
a clear, a drop or a reset.

Marks can also be edited by hand on the plot. A click on a point
toggles its entry in the outlier mask, which covers the common case of
a first measurement sitting far from the rest of the series. Once a
mark is touched by hand, the mask is treated as mixed and is not
dropped when detection parameters change.

Combo boxes store machine keys as item data and show localized
captions, so switching the language cannot change what the core
receives.
"""
from __future__ import annotations

import pandas as pd
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QSlider,
    QSpinBox,
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

import i18n
import texts
from core.imputer import drop_missing_rows, fill_missing
from core.outliers import (
    DEFAULT_THRESHOLDS,
    delete_outliers,
    numeric_columns,
    outliers_mask,
    preview_from_mask,
)
from core.spline import SplineParams, detect_table, residual_stats
from core.transpose import transpose_table
from models.records import TableRecord
from ui.dialogs import ResidualsDialog, SummaryDialog
from ui.plot_widget import PlotWidget
from ui.table_model import DataFrameModel

SLICE_DEFAULT = 1000
SLICE_THRESHOLD = 5000
CRITERIA = i18n.CRITERIA_KEYS


class ViewerWindow(QMainWindow):
    recordChanged = Signal(object)
    cleanedReady = Signal(object)

    def __init__(self, record: TableRecord, parent=None):
        super().__init__(parent)
        self.record = record
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(texts.t("viewer_title", record.display_name))
        self.resize(1280, 800)

        self._current_df = (record.df.copy() if record.df is not None
                            else pd.DataFrame())
        self._is_transposed_view = record.transposed
        self._outlier_mask: pd.DataFrame | None = None
        self._mask_source = ""
        self._fit: pd.DataFrame | None = None
        self._fit_axis: str | None = None
        self._filled_mask: pd.DataFrame | None = None
        self._summary: pd.DataFrame | None = None
        self._residuals: pd.DataFrame | None = None
        self._model: DataFrameModel | None = None

        # --- table toolbar ---
        self.slice_check = QCheckBox(texts.t("slice_top"), self)
        self.slice_spin = QSpinBox(self)
        self.slice_spin.setRange(10, 1000000)
        self.slice_spin.setValue(SLICE_DEFAULT)
        self.slice_spin.setEnabled(False)
        if len(self._current_df) > SLICE_THRESHOLD:
            self.slice_check.setChecked(True)
            self.slice_spin.setEnabled(True)

        self.transpose_button = QPushButton(texts.t("transpose"), self)
        self.apply_button = QPushButton(texts.t("apply_record"), self)
        self.apply_button.setEnabled(False)
        self.save_cleaned_button = QPushButton(texts.t("to_cleaned"), self)
        self.reset_button = QPushButton(texts.t("reset_copy"), self)
        self.info_label = QLabel("", self)

        top = QHBoxLayout()
        top.addWidget(self.slice_check)
        top.addWidget(self.slice_spin)
        top.addWidget(self.transpose_button)
        top.addWidget(self.apply_button)
        top.addWidget(self.save_cleaned_button)
        top.addWidget(self.reset_button)
        top.addStretch(1)
        top.addWidget(self.info_label)

        self.view = QTableView(self)
        self.view.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )
        self.view.horizontalHeader().setDefaultSectionSize(110)
        self.view.verticalHeader().setDefaultSectionSize(22)
        self.view.setAlternatingRowColors(True)

        self.plot_widget = PlotWidget(
            {
                "y_column": texts.t("plot_y_column"),
                "x_column": texts.t("plot_x_column"),
                "save_plot": texts.t("plot_save"),
                "no_numeric": texts.t("plot_no_numeric"),
                "values": texts.t("plot_values"),
                "outliers": texts.t("plot_outliers"),
                "filled": texts.t("plot_filled"),
                "spline": texts.t("plot_spline"),
                "position": texts.t("plot_position"),
                "edit_marks": texts.t("edit_marks"),
                "edit_tip": texts.t("edit_tip"),
                "missing": texts.t("plot_missing"),
            },
            self,
            on_point_toggle=self._on_toggle_point,
        )

        self.data_tabs = QTabWidget(self)
        self.data_tabs.addTab(self.view, texts.t("tab_tables"))
        self.data_tabs.addTab(self.plot_widget, texts.t("tab_plot"))

        table_side = QVBoxLayout()
        table_side.addLayout(top)
        table_side.addWidget(self.data_tabs, 1)

        # --- global outliers block ---
        self.method = QComboBox(self)
        self.method.addItems(list(DEFAULT_THRESHOLDS.keys()))
        self.threshold = QDoubleSpinBox(self)
        self.threshold.setRange(0.1, 100.0)
        self.threshold.setSingleStep(0.1)
        self.threshold.setValue(DEFAULT_THRESHOLDS["IQR"])
        self.mark_button = QPushButton(texts.t("mark_outliers"), self)
        self.delete_button = QPushButton(texts.t("delete_outliers"), self)
        self.delete_button.setEnabled(False)
        self.clear_mark_button = QPushButton(texts.t("clear_mark"), self)
        self.clear_mark_button.setEnabled(False)
        self.show_summary_button = QPushButton(
            texts.t("btn_show_summary"), self
        )
        self.show_summary_button.setEnabled(False)
        outliers_form = QFormLayout()
        outliers_form.addRow(texts.t("method"), self.method)
        outliers_form.addRow(texts.t("threshold"), self.threshold)
        mark_row = QHBoxLayout()
        mark_row.addWidget(self.mark_button)
        mark_row.addWidget(self.clear_mark_button)
        outliers_box = QGroupBox(texts.t("outliers_global"), self)
        outliers_layout = QVBoxLayout(outliers_box)
        outliers_layout.addLayout(outliers_form)
        outliers_layout.addLayout(mark_row)
        outliers_layout.addWidget(self.delete_button)
        outliers_layout.addWidget(self.show_summary_button)

        # --- spline block ---
        self.x_axis = QComboBox(self)
        self.spline_mode = QComboBox(self)
        for key in ("relative", "absolute"):
            self.spline_mode.addItem(
                texts.t("smoothing_relative" if key == "relative"
                        else "smoothing_absolute"), key
            )
        self.rel_slider = QSlider(Qt.Orientation.Horizontal, self)
        self.rel_slider.setRange(0, 1000)
        self.rel_slider.setValue(500)
        self.rel_label = QLabel("1.0", self)
        self.abs_spin = QDoubleSpinBox(self)
        self.abs_spin.setRange(0.0, 1e12)
        self.abs_spin.setDecimals(6)
        self.abs_spin.setEnabled(False)
        self.spline_criterion = QComboBox(self)
        self.spline_criterion.addItems(CRITERIA)
        self.spline_threshold = QDoubleSpinBox(self)
        self.spline_threshold.setRange(0.1, 100.0)
        self.spline_threshold.setValue(3.0)
        self.columns_list = QListWidget(self)
        self.columns_list.setMaximumHeight(110)
        self.run_spline_button = QPushButton(texts.t("run_spline"), self)
        self.repeat_spline_button = QPushButton(texts.t("repeat_spline"), self)
        self.repeat_spline_button.setEnabled(False)
        self.export_fit_button = QPushButton(texts.t("export_fit"), self)
        self.export_fit_button.setEnabled(False)
        self.show_residuals_button = QPushButton(
            texts.t("btn_show_residuals"), self
        )
        self.show_residuals_button.setEnabled(False)

        spline_form = QFormLayout()
        spline_form.addRow(texts.t("axis_column"), self.x_axis)
        spline_form.addRow(texts.t("smoothing"), self.spline_mode)
        spline_form.addRow(texts.t("coefficient"), self.rel_slider)
        spline_form.addRow(texts.t("s_scipy"), self.abs_spin)
        spline_form.addRow(texts.t("criterion"), self.spline_criterion)
        spline_form.addRow(texts.t("threshold"), self.spline_threshold)
        spline_form.addRow(texts.t("columns"), self.columns_list)
        spline_box = QGroupBox(texts.t("outliers_spline"), self)
        spline_layout = QVBoxLayout(spline_box)
        spline_layout.addLayout(spline_form)
        spline_layout.addWidget(self.run_spline_button)
        spline_layout.addWidget(self.repeat_spline_button)
        spline_layout.addWidget(self.export_fit_button)
        spline_layout.addWidget(self.show_residuals_button)

        # --- gaps block ---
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
        self.fill_button = QPushButton(texts.t("fill_gaps"), self)
        fill_form = QFormLayout()
        fill_form.addRow(texts.t("fill_method"), self.fill_method)
        fill_form.addRow(texts.t("direction"), self.direction)
        fill_form.addRow(texts.t("run_limit"), self.series_limit)
        fill_form.addRow(texts.t("constant"), self.constant)
        self.drop_any_button = QPushButton(texts.t("drop_any"), self)
        self.drop_all_button = QPushButton(texts.t("drop_all"), self)
        fill_box = QGroupBox(texts.t("gaps_block"), self)
        fill_layout = QVBoxLayout(fill_box)
        fill_layout.addLayout(fill_form)
        fill_layout.addWidget(self.fill_button)
        fill_layout.addWidget(self.drop_any_button)
        fill_layout.addWidget(self.drop_all_button)

        self.clean_status = QLabel("", self)
        self.clean_status.setWordWrap(True)

        clean_side = QVBoxLayout()
        clean_side.addWidget(outliers_box)
        clean_side.addWidget(spline_box)
        clean_side.addWidget(fill_box)
        clean_side.addWidget(self.clean_status)
        clean_side.addStretch(1)
        clean_widget = QWidget(self)
        clean_widget.setLayout(clean_side)
        clean_widget.setMaximumWidth(400)

        body = QHBoxLayout()
        body.addLayout(table_side, 1)
        body.addWidget(clean_widget)

        central = QWidget(self)
        central.setLayout(body)
        self.setCentralWidget(central)

        self.slice_check.toggled.connect(self.slice_spin.setEnabled)
        self.slice_check.toggled.connect(lambda _: self._rebuild())
        self.slice_spin.valueChanged.connect(lambda _: self._rebuild())
        self.transpose_button.clicked.connect(self._on_transpose)
        self.apply_button.clicked.connect(self._on_apply)
        self.save_cleaned_button.clicked.connect(self._on_save_cleaned)
        self.reset_button.clicked.connect(self._on_reset)
        self.method.currentTextChanged.connect(self._on_params_changed)
        self.threshold.valueChanged.connect(self._on_params_changed)
        self.mark_button.clicked.connect(self._on_mark)
        self.clear_mark_button.clicked.connect(self._on_clear_mark)
        self.delete_button.clicked.connect(self._on_delete)
        self.show_summary_button.clicked.connect(self._on_show_summary)
        self.show_residuals_button.clicked.connect(self._on_show_residuals)
        self.spline_mode.currentIndexChanged.connect(self._on_mode_changed)
        self.rel_slider.valueChanged.connect(self._on_slider)
        self.run_spline_button.clicked.connect(self._on_run_spline)
        self.repeat_spline_button.clicked.connect(
            lambda: self._on_run_spline(repeat=True)
        )
        self.export_fit_button.clicked.connect(self._on_export_fit)
        self.fill_button.clicked.connect(self._on_fill)
        self.drop_any_button.clicked.connect(lambda: self._on_drop("any"))
        self.drop_all_button.clicked.connect(lambda: self._on_drop("all"))

        self._refresh_columns()
        self._rebuild()

    # ------------------------------------------------------------------
    def _refresh_columns(self) -> None:
        """The axis is a column of the file, row numbers are not offered."""
        current = self.x_axis.currentData()
        self.x_axis.clear()
        for column in self._current_df.columns:
            self.x_axis.addItem(str(column), str(column))
        if current is not None:
            index = self.x_axis.findData(current)
            if index >= 0:
                self.x_axis.setCurrentIndex(index)
        self.columns_list.clear()
        for column in numeric_columns(self._current_df):
            item = QListWidgetItem(str(column))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.columns_list.addItem(item)

    def _selected_columns(self) -> list:
        chosen = []
        for row in range(self.columns_list.count()):
            item = self.columns_list.item(row)
            if item.checkState() == Qt.CheckState.Checked:
                for column in self._current_df.columns:
                    if str(column) == item.text():
                        chosen.append(column)
        return chosen

    def _on_mode_changed(self, *_) -> None:
        relative = self.spline_mode.currentData() == "relative"
        self.rel_slider.setEnabled(relative)
        self.rel_label.setEnabled(relative)
        self.abs_spin.setEnabled(not relative)

    def _on_slider(self, value: int) -> None:
        self.rel_label.setText(f"{10 ** (-2 + 4 * value / 1000):.3g}")

    def _spline_params(self) -> SplineParams:
        return SplineParams(
            x_column=self.x_axis.currentData() or "",
            smoothing_mode=self.spline_mode.currentData(),
            relative=10 ** (-2 + 4 * self.rel_slider.value() / 1000),
            absolute=self.abs_spin.value(),
            criterion=self.spline_criterion.currentText(),
            threshold=self.spline_threshold.value(),
        )

    # ------------------------------------------------------------------
    def _rebuild(self) -> None:
        df = self._current_df
        total = len(df)
        if self.slice_check.isChecked():
            shown = min(self.slice_spin.value(), total)
            model_df = df.head(shown)
            highlight = self._outlier_mask.head(shown) \
                if self._outlier_mask is not None else None
            self.info_label.setText(texts.t("shown_of", shown, total))
        else:
            model_df = df
            highlight = self._outlier_mask
            missing = int(df.isna().sum().sum())
            self.info_label.setText(
                texts.t("shape_gaps", total, df.shape[1], missing)
            )
        self._model = DataFrameModel(model_df, self, highlight=highlight)
        self.view.setModel(self._model)
        self.plot_widget.set_data(
            df, self._outlier_mask, self._fit, self._fit_axis,
            self._filled_mask,
        )

    def _mark_dirty(self) -> None:
        self.apply_button.setEnabled(True)

    def _drop_mask(self) -> None:
        self._outlier_mask = None
        self._mask_source = ""
        self._fit = None
        self._fit_axis = None
        self._summary = None
        self._residuals = None
        self.export_fit_button.setEnabled(False)
        self.delete_button.setEnabled(False)
        self.clear_mark_button.setEnabled(False)
        self.repeat_spline_button.setEnabled(False)
        self.show_summary_button.setEnabled(False)
        self.show_residuals_button.setEnabled(False)

    def _on_params_changed(self, *_) -> None:
        if self.sender() is self.method:
            self.threshold.setValue(DEFAULT_THRESHOLDS[self.method.currentText()])
        if self._outlier_mask is not None and self._mask_source == "classic":
            self._drop_mask()
            self._rebuild()
            self.clean_status.setText(texts.t("params_changed"))

    def _refresh_after_edit(self) -> None:
        """Recount derived state after a manual change of the mask."""
        self._summary = preview_from_mask(self._current_df, self._outlier_mask)
        self.show_summary_button.setEnabled(not self._summary.empty)
        count = int(self._outlier_mask.to_numpy().sum())
        self.delete_button.setEnabled(count > 0)
        self.clear_mark_button.setEnabled(count > 0)

    # ------------------------------------------------------------------
    def _show_mask(self, mask: pd.DataFrame, source: str, note: str) -> None:
        self._outlier_mask = mask
        self._mask_source = source
        self._refresh_after_edit()
        self._rebuild()
        count = int(mask.to_numpy().sum())
        self.clean_status.setText(texts.t("marked_note", count, note))

    def _on_mark(self) -> None:
        mask = outliers_mask(
            self._current_df, self.method.currentText(), self.threshold.value()
        )
        self._show_mask(mask, "classic", texts.t("red_cells"))

    def _on_run_spline(self, repeat: bool = False) -> None:
        columns = self._selected_columns()
        if not columns:
            self.clean_status.setText(texts.t("no_columns"))
            return
        if not self.x_axis.currentData():
            self.clean_status.setText(texts.t("no_axis"))
            return
        try:
            mask, report, fit = detect_table(
                self._current_df, columns, self._spline_params(),
                previous_mask=self._outlier_mask if repeat else None,
            )
        except (ValueError, RuntimeError) as exc:
            self.clean_status.setText(texts.t("spline_failed", exc))
            return
        if report.empty:
            self.clean_status.setText(texts.t("spline_empty"))
            return
        self._fit = fit
        self._fit_axis = self._spline_params().x_column
        residuals = residual_stats(fit)
        if residuals.empty:
            self.clean_status.setText(texts.t("spline_no_axis"))
            return
        self._residuals = residuals
        self.show_residuals_button.setEnabled(True)
        self.export_fit_button.setEnabled(True)
        self.repeat_spline_button.setEnabled(not repeat)
        note = (texts.t("repeat_note", report["s"].iloc[0]) if repeat
                else texts.t("first_note"))
        edge = int(report["edge_flags"].sum())
        if edge:
            note += texts.t("edge_note", edge)
        note += texts.t("residual_note")
        self._show_mask(mask, "spline", note)

    def _on_export_fit(self) -> None:
        if self._fit is None or self._fit.empty:
            return
        name = self.record.flat_name(self.record.source_path.parent, "_spline.csv")
        path, _ = QFileDialog.getSaveFileName(
            self, texts.t("export_fit"), name, "CSV (*.csv)"
        )
        if not path:
            return
        sep, decimal = self.record.params.sep, self.record.params.decimal
        if sep not in (",", ";"):
            sep, decimal = ";", ","
        if sep == "," and decimal == ",":
            decimal = "."
        try:
            self._fit.to_csv(
                path, sep=sep, decimal=decimal,
                encoding="utf-8-sig", index=False,
            )
        except OSError as exc:
            self.clean_status.setText(texts.t("fit_failed", exc))
            return
        self.clean_status.setText(
            texts.t("fit_exported", path, self._fit.shape[1])
        )

    def _on_clear_mark(self) -> None:
        self._drop_mask()
        self._rebuild()
        self.clean_status.setText(texts.t("marks_cleared"))

    def _on_delete(self) -> None:
        if self._outlier_mask is None:
            return
        self._current_df, count = delete_outliers(
            self._current_df, self._outlier_mask
        )
        self._drop_mask()
        self._filled_mask = None
        self.clean_status.setText(texts.t("deleted_outliers", count))
        self._mark_dirty()
        self._rebuild()

    def _on_show_summary(self) -> None:
        if self._summary is None or self._summary.empty:
            return
        SummaryDialog(self._summary, self).exec()

    def _on_show_residuals(self) -> None:
        if self._residuals is None or self._residuals.empty:
            return
        ResidualsDialog(self._residuals, self).exec()

    # ------------------------------------------------------------------
    def _on_toggle_point(self, column, row_label) -> None:
        """Add or remove a single mark, driven by a click on the plot."""
        if column not in self._current_df.columns:
            return
        if self._outlier_mask is None:
            self._outlier_mask = pd.DataFrame(
                False, index=self._current_df.index,
                columns=self._current_df.columns,
            )
            self._mask_source = "manual"
        try:
            was_marked = bool(self._outlier_mask.at[row_label, column])
        except KeyError:
            return
        self._outlier_mask.at[row_label, column] = not was_marked
        if self._mask_source in ("classic", "spline"):
            self._mask_source = "mixed"
        self._refresh_after_edit()
        state = (texts.t("point_unmarked") if was_marked
                 else texts.t("point_marked"))
        total = int(self._outlier_mask.to_numpy().sum())
        self.clean_status.setText(
            texts.t("toggle_note", column, row_label, state, total)
        )
        self._rebuild()

    # ------------------------------------------------------------------
    def _on_transpose(self) -> None:
        self._current_df = transpose_table(self._current_df)
        self._is_transposed_view = not self._is_transposed_view
        self.transpose_button.setText(
            texts.t("transpose_back") if self._is_transposed_view
            else texts.t("transpose")
        )
        self._drop_mask()
        self._filled_mask = None
        self._refresh_columns()
        self._mark_dirty()
        self._rebuild()

    def _on_apply(self) -> None:
        self.record.df = self._current_df
        self.record.transposed = self._is_transposed_view
        self.record.update_passport()
        self.apply_button.setEnabled(False)
        self.recordChanged.emit(self.record)
        self.statusBar().showMessage(texts.t("record_applied"), 5000)

    def _on_save_cleaned(self) -> None:
        cleaned = TableRecord(
            source_path=self.record.source_path,
            sheet=self.record.sheet,
            params=self.record.params,
            df=self._current_df.copy(),
            transposed=self._is_transposed_view,
        )
        cleaned.update_passport()
        self.cleanedReady.emit(cleaned)
        self.statusBar().showMessage(texts.t("added_cleaned"), 5000)

    def _on_reset(self) -> None:
        self._current_df = self.record.df.copy()
        self._is_transposed_view = self.record.transposed
        self.transpose_button.setText(
            texts.t("transpose_back") if self._is_transposed_view
            else texts.t("transpose")
        )
        self.apply_button.setEnabled(False)
        self._drop_mask()
        self._filled_mask = None
        self._refresh_columns()
        self.clean_status.setText(texts.t("copy_reset"))
        self._rebuild()

    # ------------------------------------------------------------------
    def _on_fill(self) -> None:
        was_missing = self._current_df.isna()
        self._current_df, count, skipped = fill_missing(
            self._current_df,
            method=self.fill_method.currentData(),
            direction=self.direction.currentData(),
            limit=self.series_limit.value(),
            constant=self.constant.value(),
        )
        self._filled_mask = was_missing & ~self._current_df.isna()
        text = texts.t("filled_cells", count)
        if skipped:
            text += texts.t("unfilled_cols", ", ".join(skipped))
        self.clean_status.setText(text)
        self._drop_mask()
        self._mark_dirty()
        self._rebuild()

    def _on_drop(self, how: str) -> None:
        self._current_df, count = drop_missing_rows(self._current_df, how=how)
        self.clean_status.setText(texts.t("dropped_rows", count))
        self._drop_mask()
        self._filled_mask = None
        self._mark_dirty()
        self._rebuild()
