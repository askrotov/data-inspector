"""Matplotlib plot widget for the current DataFrame.

Draws one numeric column, optionally over a chosen X column and over
the spline fit from the last detection run. Marks outliers and filled
cells with distinct glyphs. When a toggle callback is supplied, an
extra checkbox enables click editing of the outlier mask: a click on a
point adds or removes the mark of that cell. The widget does not
compute outliers or fill gaps itself, it only reports which cell the
user clicked.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import schema as S

PICK_RADIUS = 6


class PlotWidget(QWidget):
    """Plot one numeric column, optionally over a chosen X column and spline."""

    def __init__(
        self,
        labels: dict[str, str],
        parent: QWidget | None = None,
        max_points: int = 20_000,
        on_point_toggle=None,
    ):
        super().__init__(parent)
        self._labels = labels
        self._df: pd.DataFrame | None = None
        self._outlier_mask: pd.DataFrame | None = None
        self._fit: pd.DataFrame | None = None
        self._fit_axis: str | None = None
        self._max_points = max_points
        self._filled_mask: pd.DataFrame | None = None
        self._on_point_toggle = on_point_toggle
        self._pick_column = None

        self.y_label = QLabel(labels["y_column"], self)
        self.y_combo = QComboBox(self)
        self.y_combo.currentIndexChanged.connect(self._draw)

        self.x_label = QLabel(labels["x_column"], self)
        self.x_combo = QComboBox(self)
        self.x_combo.currentIndexChanged.connect(self._draw)

        self.edit_check = QCheckBox(labels.get("edit_marks", ""), self)
        self.edit_check.setToolTip(labels.get("edit_tip", ""))
        self.edit_check.setEnabled(on_point_toggle is not None)

        self.save_button = QPushButton(labels["save_plot"], self)
        self.save_button.clicked.connect(self._save_png)

        controls = QHBoxLayout()
        controls.addWidget(self.y_label)
        controls.addWidget(self.y_combo, 1)
        controls.addWidget(self.x_label)
        controls.addWidget(self.x_combo, 1)
        controls.addWidget(self.edit_check)
        controls.addWidget(self.save_button)

        self.figure = Figure()
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.mpl_connect("pick_event", self._on_pick)

        layout = QVBoxLayout(self)
        layout.addLayout(controls)
        layout.addWidget(self.canvas, 1)

    def set_data(
        self,
        df: pd.DataFrame,
        outlier_mask: pd.DataFrame | None = None,
        fit: pd.DataFrame | None = None,
        fit_axis: str | None = None,
        filled_mask: pd.DataFrame | None = None,
    ) -> None:
        """Refresh the plot source, the outlier mask and the spline fit."""
        y_key = self.y_combo.currentData()
        x_key = self.x_combo.currentData()
        self._df = df
        self._outlier_mask = outlier_mask
        self._fit = fit
        self._fit_axis = fit_axis
        self._filled_mask = filled_mask

        self.y_combo.blockSignals(True)
        self.y_combo.clear()
        for index, column in enumerate(df.columns):
            if pd.api.types.is_numeric_dtype(df.iloc[:, index]):
                self.y_combo.addItem(str(column), index)
        if y_key is not None and self.y_combo.findData(y_key) >= 0:
            self.y_combo.setCurrentIndex(self.y_combo.findData(y_key))
        self.y_combo.blockSignals(False)

        self.x_combo.blockSignals(True)
        self.x_combo.clear()
        self.x_combo.addItem(self._labels["position"], None)
        for index, column in enumerate(df.columns):
            self.x_combo.addItem(str(column), index)
        if x_key is None and fit_axis is not None:
            axis_index = self.x_combo.findText(str(fit_axis))
            if axis_index >= 0:
                self.x_combo.setCurrentIndex(axis_index)
        elif x_key is not None and self.x_combo.findData(x_key) >= 0:
            self.x_combo.setCurrentIndex(self.x_combo.findData(x_key))
        self.x_combo.blockSignals(False)
        if fit is not None and self.y_combo.count() > 0:
            current = self.y_combo.currentText()
            if f"{current}{S.SPLINE_SUFFIX}" not in fit.columns:
                for i in range(self.y_combo.count()):
                    if f"{self.y_combo.itemText(i)}{S.SPLINE_SUFFIX}" in fit.columns:
                        self.y_combo.setCurrentIndex(i)
                        break

        self._draw()

    def _values(self, position: int) -> np.ndarray:
        return pd.to_numeric(
            self._df.iloc[:, position], errors="coerce"
        ).to_numpy(dtype=float)

    def _draw(self, *_args) -> None:
        self.figure.clear()
        axis = self.figure.add_subplot(111)
        self._pick_column = None

        if self._df is None or self.y_combo.count() == 0:
            axis.text(
                0.5, 0.5, self._labels["no_numeric"],
                ha="center", va="center", transform=axis.transAxes,
            )
            axis.set_axis_off()
            self.canvas.draw_idle()
            return

        y_index = self.y_combo.currentData()
        x_index = self.x_combo.currentData()
        y = self._values(y_index)
        x = self._values(x_index) if x_index is not None \
            else np.arange(len(y), dtype=float)

        finite = np.isfinite(x) & np.isfinite(y)
        flagged = self._flagged(y_index)
        visible = self._sample_indices(finite, flagged)
        visible_flagged = visible[flagged[visible]]
        visible_regular = visible[~flagged[visible]]

        self._pick_column = self._df.columns[y_index]

        values_line = axis.plot(
            x[visible_regular], y[visible_regular],
            linestyle="none", marker=".", markersize=4,
            label=self._labels["values"],
            picker=PICK_RADIUS,
        )[0]
        self._attach_labels(values_line, visible_regular)

        if len(visible_flagged):
            outlier_points = axis.scatter(
                x[visible_flagged], y[visible_flagged],
                color="red", marker="x", zorder=3,
                label=self._labels["outliers"],
                picker=PICK_RADIUS,
            )
            self._attach_labels(outlier_points, visible_flagged)

        missing = ~np.isfinite(y) & np.isfinite(x)
        if x_index is None:
            missing = ~np.isfinite(y)
        missing_positions = np.flatnonzero(missing)
        if len(missing_positions):
            base = np.nanmin(y) if np.isfinite(y).any() else 0.0
            xm = x[missing_positions] if x_index is not None \
                else missing_positions.astype(float)
            axis.scatter(
                xm, np.full(len(xm), base),
                marker="|", s=180, linewidths=2, color="tab:orange",
                label=self._labels.get("missing", "Missing"),
                clip_on=False, zorder=5,
            )
            if not np.isfinite(y).any():
                axis.set_ylim(base - 1, base + 1)

        filled = self._filled(y_index)
        visible_filled = np.flatnonzero(finite & filled)
        if len(visible_filled):
            axis.scatter(
                x[visible_filled], y[visible_filled],
                facecolors="none", edgecolors="tab:blue",
                marker="o", s=40, linewidths=1.5, zorder=4,
                label=self._labels["filled"],
            )

        self._draw_spline(axis, self._df.columns[y_index], x)
        if axis.get_legend_handles_labels()[0]:
            axis.legend()

        axis.set_xlabel(
            str(self._df.columns[x_index]) if x_index is not None
            else self._labels["position"]
        )
        axis.set_ylabel(str(self._df.columns[y_index]))
        axis.grid(True, alpha=0.25)
        # self.figure.tight_layout()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            self.figure.tight_layout(pad=0.6, rect=(0.0, 0.0, 1.0, 0.97))
        self.canvas.draw_idle()

    def _attach_labels(self, artist, positions: np.ndarray) -> None:
        """Remember which row each drawn point stands for."""
        try:
            artist._pick_labels = [self._df.index[i] for i in positions]
        except (IndexError, KeyError):
            artist._pick_labels = []

    def _on_pick(self, event) -> None:
        if self._on_point_toggle is None or not self.edit_check.isChecked():
            return
        if self._df is None or self._pick_column is None:
            return
        indices = getattr(event, "ind", None)
        labels = getattr(event.artist, "_pick_labels", None)
        if indices is None or not labels:
            return
        slot = int(indices[0])
        if slot >= len(labels):
            return
        self._on_point_toggle(self._pick_column, labels[slot])

    def _filled(self, y_index: int) -> np.ndarray:
        length = len(self._df)
        filled = np.zeros(length, dtype=bool)
        if (
            self._filled_mask is not None
            and self._filled_mask.shape == self._df.shape
        ):
            filled = (
                self._filled_mask.iloc[:, y_index]
                .fillna(False).to_numpy(dtype=bool)
            )
        return filled

    def _flagged(self, y_index: int) -> np.ndarray:
        length = len(self._df)
        flagged = np.zeros(length, dtype=bool)
        if (
            self._outlier_mask is not None
            and self._outlier_mask.shape == self._df.shape
        ):
            flagged = (
                self._outlier_mask.iloc[:, y_index]
                .fillna(False).to_numpy(dtype=bool)
            )
        return flagged

    def _draw_spline(self, axis, y_key, x: np.ndarray) -> None:
        if self._fit is None:
            return
        fit_column = f"{y_key}{S.SPLINE_SUFFIX}"
        if fit_column not in self._fit.columns:
            return
        ys = pd.to_numeric(
            self._fit[fit_column], errors="coerce"
        ).to_numpy(dtype=float)
        if len(ys) != len(x):
            return
        valid = np.isfinite(x) & np.isfinite(ys)
        if valid.sum() < 2:
            return
        order = np.argsort(x[valid])
        axis.plot(
            x[valid][order], ys[valid][order],
            color="tab:green", linewidth=1.5, label=self._labels["spline"],
        )

    def _sample_indices(
        self, finite: np.ndarray, flagged: np.ndarray
    ) -> np.ndarray:
        valid_indices = np.flatnonzero(finite)
        if len(valid_indices) <= self._max_points:
            return valid_indices
        flagged_indices = np.flatnonzero(finite & flagged)
        regular_indices = np.flatnonzero(finite & ~flagged)
        remaining = max(0, self._max_points - len(flagged_indices))
        if remaining and len(regular_indices) > remaining:
            picks = np.linspace(
                0, len(regular_indices) - 1, num=remaining, dtype=int
            )
            regular_indices = regular_indices[picks]
        elif not remaining:
            regular_indices = np.array([], dtype=int)
        return np.sort(np.concatenate((flagged_indices, regular_indices)))

    def _save_png(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, self._labels["save_plot"], "plot.png", "PNG image (*.png)"
        )
        if path:
            self.figure.savefig(path, dpi=150, bbox_inches="tight")
