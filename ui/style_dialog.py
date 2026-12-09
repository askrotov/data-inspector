"""Output style dialog. Package ui, file style_dialog.py.

One choice for the whole export: data, statistics and reports. The
combo stores machine keys as item data and shows localized captions.
The choice is persisted between runs by OutputStyle.save.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QVBoxLayout,
)

import i18n
from core.output_style import ENCODINGS, STYLE_KEYS, OutputStyle

NOTES = {
    "en": {
        "inherit": (
            "Data files inherit the separators of the source file. "
            "Statistics and reports use the regional pair: semicolon and "
            "decimal comma."
        ),
        "regional": (
            "Every output file, data included, uses a semicolon and a "
            "decimal comma."
        ),
        "dot": (
            "Every output file, data included, uses a comma and a decimal "
            "point."
        ),
    },
    "ru": {
        "inherit": (
            "Файлы данных наследуют разделители входного файла. Статистики "
            "и отчёты пишутся в региональной паре: точка с запятой и "
            "десятичная запятая."
        ),
        "regional": (
            "Все выходные файлы, включая данные: разделитель ';' и "
            "десятичная запятая."
        ),
        "dot": (
            "Все выходные файлы, включая данные: разделитель ',' и "
            "десятичная точка."
        ),
    },
}

LABELS = {
    "en": {
        "title": "Output style", "mode": "Separators", "encoding": "Encoding",
    },
    "ru": {
        "title": "Стиль выходных файлов", "mode": "Разделители",
        "encoding": "Кодировка",
    },
}


class StyleDialog(QDialog):
    def __init__(self, style: OutputStyle, parent=None):
        super().__init__(parent)
        lang = i18n.LANG
        self._t = LABELS.get(lang, LABELS["en"])
        self.setWindowTitle(self._t["title"])

        self.mode = QComboBox(self)
        for key in STYLE_KEYS:
            self.mode.addItem(i18n.style_label(key), key)
        self.mode.setCurrentIndex(
            STYLE_KEYS.index(style.mode) if style.mode in STYLE_KEYS else 0
        )

        self.encoding = QComboBox(self)
        self.encoding.addItems(ENCODINGS)
        self.encoding.setCurrentText(style.encoding)

        self.note = QLabel("", self)
        self.note.setWordWrap(True)
        self.mode.currentIndexChanged.connect(self._update_note)
        self._update_note()

        form = QFormLayout()
        form.addRow(self._t["mode"], self.mode)
        form.addRow(self._t["encoding"], self.encoding)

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

    def _update_note(self, *_) -> None:
        table = NOTES.get(i18n.LANG, NOTES["en"])
        self.note.setText(table.get(self.mode.currentData(), ""))

    def values(self) -> tuple[str, str]:
        return self.mode.currentData(), self.encoding.currentText()
