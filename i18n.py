"""Локализуемые подписи. Корневой модуль i18n.py.

Машинные ключи живут в core/schema.py, здесь только то, что видит
пользователь. Модуль не импортирует Qt и не импортирует pandas,
поэтому доступен и ядру, и интерфейсу, и pipeline.py.

Язык выбирается один раз при запуске: флаг --lang, переменная
окружения DATA_INSPECTOR_LANG, сохранённая настройка, иначе en.
"""
from __future__ import annotations

import os

DEFAULT_LANG = "en"
LANG = os.environ.get("DATA_INSPECTOR_LANG", DEFAULT_LANG).lower()
if LANG not in ("en", "ru"):
    LANG = DEFAULT_LANG


def set_language(code: str) -> None:
    global LANG
    code = (code or "").lower()
    if code in ("en", "ru"):
        globals()["LANG"] = code


def is_russian() -> bool:
    return LANG == "ru"


# --- стадии обработки ---
STAGE_CODES = ["F", "Fo", "Fm", "Fom"]
STAGE_LABELS = {
    "en": {"F": "source", "Fo": "outlier-free",
           "Fm": "gap-free", "Fom": "cleaned"},
    "ru": {"F": "исходный", "Fo": "без выбросов",
           "Fm": "без пропусков", "Fom": "без выбросов и пропусков"},
}

# --- колонки служебных таблиц ---
COLUMN_LABELS = {
    "en": {
        "stage": "Stage", "file": "File", "column": "Column", "dtype": "Type",
        "count": "count", "mean": "mean", "std": "std", "min": "min",
        "max": "max", "median": "median", "q25": "q25", "q75": "q75",
        "skew": "skew", "kurtosis": "kurtosis", "unique": "unique",
        "top": "top", "freq": "freq", "total": "rows", "missing": "missing",
        "share": "share", "runs": "gaps", "max_run": "longest gap",
        "outliers": "outliers", "removed": "removed", "method": "method",
        "threshold": "threshold", "s": "s", "resid_std": "residual std",
        "edge_flags": "edge flags", "missing_before": "missing before",
        "filled": "filled", "missing_left": "left", "metric": "metric",
        "before": "before", "after": "after", "delta": "delta",
        "change_pct": "change %", "reason": "reason", "axis": "axis",
        "mask": "outlier", "rows": "Rows", "columns": "Columns",
        "sep": "sep", "decimal": "decimal", "encoding": "encoding",
    },
    "ru": {
        "stage": "Стадия", "file": "Файл", "column": "Колонка", "dtype": "Тип",
        "count": "count", "mean": "mean", "std": "std", "min": "min",
        "max": "max", "median": "медиана", "q25": "квантиль 25",
        "q75": "квантиль 75", "skew": "смещение", "kurtosis": "экцесс",
        "unique": "уникальных", "top": "частое", "freq": "частота",
        "total": "всего", "missing": "пропусков", "share": "доля",
        "runs": "разрывов", "max_run": "макс. серия", "outliers": "выбросов",
        "removed": "удалено", "method": "метод", "threshold": "порог",
        "s": "s", "resid_std": "std остатков", "edge_flags": "на краях",
        "missing_before": "пропусков до", "filled": "заполнено",
        "missing_left": "осталось", "metric": "показатель", "before": "до",
        "after": "после", "delta": "дельта", "change_pct": "изменение %",
        "reason": "причина", "axis": "ось", "mask": "выброс",
        "rows": "Строк", "columns": "Колонок", "sep": "разделитель",
        "decimal": "десятичный", "encoding": "кодировка",
    },
}

# --- методы заполнения пропусков, машинный ключ и подпись ---
METHOD_KEYS = [
    "mean", "median", "mode", "constant",
    "ffill", "bfill", "linear", "spline",
]
METHOD_LABELS = {
    "en": {
        "mean": "column mean", "median": "column median", "mode": "column mode",
        "constant": "constant", "ffill": "forward fill",
        "bfill": "backward fill", "linear": "linear interpolation",
        "spline": "spline interpolation",
    },
    "ru": {
        "mean": "среднее по колонке", "median": "медиана по колонке",
        "mode": "мода по колонке", "constant": "константа",
        "ffill": "перенос вперёд", "bfill": "перенос назад",
        "linear": "линейная интерполяция", "spline": "сплайн интерполяция",
    },
}
FILL_DEFAULT = "mean"

DIRECTION_KEYS = ["column", "row"]
DIRECTION_LABELS = {
    "en": {"column": "along column", "row": "along row"},
    "ru": {"column": "по столбцу", "row": "по строке"},
}

CRITERIA_KEYS = ["IQR", "MAD", "Z-Score"]

# --- разделители для диалога загрузки и стиля вывода ---
SEP_KEYS = ["auto", ";", ",", "tab", "space"]
SEP_LABELS = {
    "en": {"auto": "auto", ";": "semicolon ;", ",": "comma ,",
           "tab": "tab", "space": "spaces"},
    "ru": {"auto": "авто", ";": "точка с запятой ;", ",": "запятая ,",
           "tab": "табуляция", "space": "пробелы"},
}

STYLE_KEYS = ["inherit", "regional", "dot"]
STYLE_LABELS = {
    "en": {"inherit": "same as input files", "regional": "regional (; and comma)",
           "dot": "dot (, and point)"},
    "ru": {"inherit": "как во входных файлах",
           "regional": "региональный (; и запятая)",
           "dot": "точка (, и точка)"},
}

ENCODING_KEYS = ["utf-8-sig", "utf-8", "cp1251"]
LAYOUT_KEYS = ["flat", "mirror"]
LAYOUT_LABELS = {
    "en": {"flat": "flat names", "mirror": "mirror tree"},
    "ru": {"flat": "плоская", "mirror": "зеркало дерева"},
}
NA_KEYS = ["empty", "nan"]
NA_LABELS = {
    "en": {"empty": "empty field", "nan": "literal NaN"},
    "ru": {"empty": "пустое поле", "nan": "литерал NaN"},
}

# --- строки интерфейса ---
UI = {
    "en": {
        "tab_tables": "Tables", "tab_stats": "Statistics",
        "tab_missing": "Gaps", "tab_outliers": "Outliers",
        "tab_residuals": "Residuals", "tab_compare": "Comparison",
        "tab_reports": "Reports",
        "menu_file": "File", "menu_analysis": "Analysis",
        "menu_process": "Processing", "menu_service": "Service",
        "stage": "Stage", "compare": "Compare", "and": "and",
        "all_stages": "all stages",
    },
    "ru": {
        "tab_tables": "Таблицы", "tab_stats": "Статистика",
        "tab_missing": "Пропуски", "tab_outliers": "Выбросы",
        "tab_residuals": "Остатки", "tab_compare": "Сравнение",
        "tab_reports": "Отчёты",
        "menu_file": "Файл", "menu_analysis": "Анализ",
        "menu_process": "Обработка", "menu_service": "Сервис",
        "stage": "Стадия", "compare": "Сравнить", "and": "и",
        "all_stages": "все стадии",
    },
}


def t(key: str) -> str:
    table = UI.get(LANG, UI[DEFAULT_LANG])
    return table.get(key, UI[DEFAULT_LANG].get(key, key))


def column_label(key: str) -> str:
    table = COLUMN_LABELS.get(LANG, COLUMN_LABELS[DEFAULT_LANG])
    return table.get(key, key)


def stage_label(code: str) -> str:
    table = STAGE_LABELS.get(LANG, STAGE_LABELS[DEFAULT_LANG])
    return table.get(code, code)


def method_label(key: str) -> str:
    table = METHOD_LABELS.get(LANG, METHOD_LABELS[DEFAULT_LANG])
    return table.get(key, key)


def direction_label(key: str) -> str:
    table = DIRECTION_LABELS.get(LANG, DIRECTION_LABELS[DEFAULT_LANG])
    return table.get(key, key)


def sep_label(key: str) -> str:
    table = SEP_LABELS.get(LANG, SEP_LABELS[DEFAULT_LANG])
    return table.get(key, key)


def style_label(key: str) -> str:
    table = STYLE_LABELS.get(LANG, STYLE_LABELS[DEFAULT_LANG])
    return table.get(key, key)


def _reverse(mapping: dict, default: dict) -> dict:
    return {value: key for key, value in mapping.items()}


def method_key(display: str) -> str:
    table = METHOD_LABELS.get(LANG, METHOD_LABELS[DEFAULT_LANG])
    return _reverse(table, METHOD_LABELS[DEFAULT_LANG]).get(display, display)


def direction_key(display: str) -> str:
    table = DIRECTION_LABELS.get(LANG, DIRECTION_LABELS[DEFAULT_LANG])
    return _reverse(table, DIRECTION_LABELS[DEFAULT_LANG]).get(display, display)


def sep_key(display: str) -> str:
    table = SEP_LABELS.get(LANG, SEP_LABELS[DEFAULT_LANG])
    return _reverse(table, SEP_LABELS[DEFAULT_LANG]).get(display, display)


def style_key(display: str) -> str:
    table = STYLE_LABELS.get(LANG, STYLE_LABELS[DEFAULT_LANG])
    return _reverse(table, STYLE_LABELS[DEFAULT_LANG]).get(display, display)
