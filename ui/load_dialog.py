"""Load parameters dialog. Package ui, file load_dialog.py.

Global settings for all selected files. The key "auto" means trusting
the per file sniffing result. Combo boxes store machine keys as item
data and show localized captions, so a language change never alters
what the core receives.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QSpinBox,
    QVBoxLayout,
)

import i18n
from core.loader import LoadDefaults

ENCODING_KEYS = ["auto"] + i18n.ENCODING_KEYS


class LoadDialog(QDialog):
    def __init__(self, n_files: int, parent=None):
        super().__init__(parent)
        ru = i18n.is_russian()
        self.setWindowTitle(
            f"Параметры загрузки - файлов: {n_files}" if ru
            else f"Load parameters - files: {n_files}"
        )

        self.encoding = QComboBox(self)
        for key in ENCODING_KEYS:
            self.encoding.addItem("авто" if ru and key == "auto" else key, key)

        self.sep = QComboBox(self)
        for key in i18n.SEP_KEYS:
            self.sep.addItem(i18n.sep_label(key), key)

        self.decimal = QComboBox(self)
        for key in ("auto", ",", "."):
            self.decimal.addItem(
                ("авто" if ru else "auto") if key == "auto" else key, key
            )

        self.skiprows = QSpinBox(self)
        self.skiprows.setRange(0, 100000)
        self.skiprows.setValue(0)
        self.skiprows.setToolTip(
            "Пропустить n строк в начале каждого файла" if ru
            else "Skip the first n lines of every file"
        )

        form = QFormLayout()
        form.addRow("Кодировка" if ru else "Encoding", self.encoding)
        form.addRow("Разделитель колонок" if ru else "Column separator", self.sep)
        form.addRow("Десятичный разделитель" if ru else "Decimal separator",
                    self.decimal)
        form.addRow("Пропустить строк" if ru else "Skip lines", self.skiprows)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def defaults(self) -> LoadDefaults:
        return LoadDefaults(
            encoding=self.encoding.currentData(),
            sep=self.sep.currentData(),
            decimal=self.decimal.currentData(),
            skiprows=self.skiprows.value(),
        )
