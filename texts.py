"""Extra UI strings for the interface layer.

Machine keys live in core/schema.py, generic captions in i18n.py. This
module holds the strings that belong to the widgets only: tab titles,
group titles, buttons, status messages. Language is resolved at call
time, so a language switch takes effect on the next retranslate.
"""
from __future__ import annotations

import i18n

STRINGS = {
    "en": {
        # tab and dock titles
        "tab_tables": "Tables", "tab_stats": "Statistics",
        "tab_missing": "Gaps", "tab_outliers": "Outliers",
        "tab_residuals": "Residuals", "tab_compare": "Comparison",
        "tab_reports": "Reports",
        # panel titles
        "panel_stats": "Stage statistics",
        "panel_missing": "Gap diagnostics",
        "panel_outliers": "Outlier diagnostics",
        "panel_residuals": "Spline residual statistics",
        "panel_compare": "Statistics comparison",
        "panel_reports": "Processing reports",
        # tree panel
        "name": "Source", "stage": "Stage", "rows": "Rows", "cols": "Columns",
        "types": "Types", "read_params": "Read parameters",
        "data_flag": "Data", "size": "Size",
        "all_stages": "all stages",
        "selected_files": "Selected files: {}",
        "search_placeholder": "Search by name",
        "registry_count": "{}: {} of {}",
        "no_data": "no data",
        "yes": "yes", "no": "no", "unknown": "?",
        "rows_count": "{} rows",
        # viewer chrome
        "viewer_title": "View and clean - {}",
        "slice_top": "Top slice",
        "transpose": "Transpose",
        "transpose_back": "Restore orientation",
        "apply_record": "Apply to record",
        "to_cleaned": "To cleaned data",
        "reset_copy": "Reset working copy",
        "shown_of": "Showing {} of {} rows",
        "shape_gaps": "Rows: {}, columns: {}, gaps: {}",
        "outliers_global": "Outliers, global methods",
        "outliers_spline": "Outliers, spline residuals",
        "gaps_block": "Gaps",
        "mark_outliers": "Mark outliers",
        "delete_outliers": "Delete outliers",
        "clear_mark": "Clear marks",
        "preview_outliers": "Preview outliers",
        "method": "Method", "threshold": "Threshold",
        "axis_column": "Axis X - column",
        "smoothing": "Smoothing", "smoothing_relative": "relative",
        "smoothing_absolute": "absolute",
        "coefficient": "Coefficient", "s_scipy": "s scipy",
        "criterion": "Criterion", "columns": "Columns",
        "run_spline": "Run spline", "repeat_spline": "Run again",
        "export_fit": "Export fit to csv",
        "fill_method": "Method", "direction": "Direction",
        "run_limit": "Run limit", "constant": "Constant",
        "fill_gaps": "Fill gaps",
        "drop_any": "Drop rows with any gap",
        "drop_all": "Drop fully empty rows",
        "outlier_summary": "Outlier summary per column",
        "residual_stats": "Residual statistics",
        "save_record": "Save record",
        "remove_selected": "Remove selected",
        # viewer status messages
        "marked_note": "Marked: {}. {}",
        "red_cells": "Red cells. Delete replaces them with NaN.",
        "marks_cleared": "Marks cleared, data unchanged",
        "params_changed": "Parameters changed, mark again",
        "deleted_outliers": "Outliers deleted: {}, cells replaced with NaN. "
                            "Filling is in the gaps block.",
        "filled_cells": "Gaps filled: {}",
        "unfilled_cols": ". Columns not filled: {}",
        "dropped_rows": "Rows dropped: {}",
        "copy_reset": "Working copy reset",
        "no_columns": "No columns selected for the spline",
        "no_axis": "Choose the axis column",
        "spline_failed": "Spline not built: {}",
        "spline_empty": "Spline produced nothing, check the axis column",
        "repeat_note": "Repeated pass without the marked points, s={}. ",
        "first_note": "Run again to refine, or delete. ",
        "edge_note": "Edge flags: {}, the ends of the series are less reliable. ",
        "residual_note": "Residual statistics below.",
        "fit_exported": "Fit exported: {}, columns {}",
        "fit_failed": "Not written: {}",
        "record_applied": "Record updated, passport recalculated",
        "added_cleaned": "Result added to cleaned data",
    },
    "ru": {
        "tab_tables": "Таблицы", "tab_stats": "Статистика",
        "tab_missing": "Пропуски", "tab_outliers": "Выбросы",
        "tab_residuals": "Остатки", "tab_compare": "Сравнение",
        "tab_reports": "Отчёты",
        "panel_stats": "Статистика по стадии",
        "panel_missing": "Диагностика пропусков",
        "panel_outliers": "Диагностика выбросов",
        "panel_residuals": "Статистика остатков сплайна",
        "panel_compare": "Сравнение статистик",
        "panel_reports": "Отчёты обработки",
        "name": "Источник", "stage": "Стадия", "rows": "Строк",
        "cols": "Колонок", "types": "Типы", "read_params": "Параметры чтения",
        "data_flag": "Данные", "size": "Размер",
        "all_stages": "все стадии",
        "selected_files": "Выбрано файлов: {}",
        "search_placeholder": "Поиск по имени",
        "registry_count": "{}: {} из {}",
        "no_data": "нет",
        "yes": "да", "no": "нет", "unknown": "?",
        "rows_count": "{} строк",
        "viewer_title": "Просмотр и очистка - {}",
        "slice_top": "Верхний срез",
        "transpose": "Транспонировать",
        "transpose_back": "Вернуть исходную форму",
        "apply_record": "Применить к записи",
        "to_cleaned": "В очищенные данные",
        "reset_copy": "Вернуть исходную копию",
        "shown_of": "Показано {} из {} строк",
        "shape_gaps": "Строк: {}, колонок: {}, пропусков: {}",
        "outliers_global": "Выбросы, глобальные методы",
        "outliers_spline": "Выбросы, сплайн-остатки",
        "gaps_block": "Пропуски",
        "mark_outliers": "Отметить выбросы",
        "delete_outliers": "Удалить выбросы",
        "clear_mark": "Снять отметку",
        "preview_outliers": "Предпросмотр выбросов",
        "method": "Метод", "threshold": "Порог",
        "axis_column": "Ось X - колонка",
        "smoothing": "Сглаживание", "smoothing_relative": "относительное",
        "smoothing_absolute": "абсолютное",
        "coefficient": "Коэффициент", "s_scipy": "s scipy",
        "criterion": "Критерий", "columns": "Колонки",
        "run_spline": "Прогнать сплайн", "repeat_spline": "Повторить прогон",
        "export_fit": "Выгрузить аппроксимацию в csv",
        "fill_method": "Метод", "direction": "Направление",
        "run_limit": "Лимит серии", "constant": "Константа",
        "fill_gaps": "Заполнить пропуски",
        "drop_any": "Удалить строки с любым пропуском",
        "drop_all": "Удалить полностью пустые строки",
        "outlier_summary": "Сводка выбросов по колонкам",
        "residual_stats": "Статистика остатков",
        "save_record": "Сохранить запись",
        "remove_selected": "Удалить выбранные",
        "marked_note": "Отмечено: {}. {}",
        "red_cells": "Красные ячейки. Удаление заменит их на NaN.",
        "marks_cleared": "Отметка снята, данные не изменены",
        "params_changed": "Параметры изменены, отметьте заново",
        "deleted_outliers": "Удалено выбросов: {}, ячейки заменены на NaN. "
                            "Заполнение - в блоке пропусков.",
        "filled_cells": "Заполнено пропусков: {}",
        "unfilled_cols": ". Не заполнены колонки: {}",
        "dropped_rows": "Удалено строк: {}",
        "copy_reset": "Рабочая копия сброшена",
        "no_columns": "Не выбраны колонки для сплайна",
        "no_axis": "Выберите колонку оси X",
        "spline_failed": "Сплайн не построен: {}",
        "spline_empty": "Сплайн не дал результатов, проверьте ось X",
        "repeat_note": "Повторный прогон без отмеченных, s={}. ",
        "first_note": "Повторите прогон для уточнения или удалите. ",
        "edge_note": "Краевых отметок {}, края ряда менее надёжны. ",
        "residual_note": "Ниже статистика остатков.",
        "fit_exported": "Аппроксимация выгружена: {}, колонок {}",
        "fit_failed": "Не записано: {}",
        "record_applied": "Запись обновлена, паспорт структуры пересчитан",
        "added_cleaned": "Результат добавлен в очищенные данные",
    },
}


def t(key: str, *args) -> str:
    table = STRINGS.get(i18n.LANG, STRINGS["en"])
    text = table.get(key) or STRINGS["en"].get(key, key)
    if args:
        try:
            return text.format(*args)
        except (IndexError, KeyError):
            return text
    return text


def headers(df_columns) -> dict:
    """Map of machine column names to localized captions."""
    return {str(c): i18n.column_label(str(c)) for c in df_columns}
