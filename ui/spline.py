"""Сплайн-детекция выбросов. Каталог core, файл spline.py.

Алгоритм: сплайн-аппроксимация выбранной колонки по выбранной
оси X, остатки = значение минус сплайн, симметричный критерий
по распределению остатков, маска аномальных ячеек.

Ось X - колонка файла, выбирается пользователем из списка колонок.

Защитные механизмы:
- ось обязана быть числовой или приводимой к числу, дубликаты
  агрегируются усреднением
- пропуски обходятся при построении сплайна, исходные данные
  не меняются
- сглаживание относительное или абсолютное s как в scipy
- один прогон за вызов, повторный прогон строит сплайн уже
  без отмеченных точек, решение о повторе принимает пользователь
- краевые отметки считаются отдельно и попадают в отчёт

detect_table возвращает маску, отчёт по колонкам и таблицу
аппроксимации. Структура таблицы: ось, затем по каждой выбранной
колонке эксперимент, сплайн, разность и маска 0 или 1, где 1
означает выброс. Последняя колонка "маска" - итог по всем
выбранным колонкам, 1 если в строке отмечена хотя бы одна.
Таблица аппроксимации собирается из словаря массивов одним
конструктором, поэлементное добавление колонок фрагментирует
DataFrame и вызывает PerformanceWarning.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.interpolate import UnivariateSpline

from core.outliers import column_mask

MIN_POINTS = 8
EDGE_FRACTION = 0.05
SPLINE_SUFFIX = "_сплайн"
RESID_SUFFIX = "_разность"
MASK_SUFFIX = "_маска"
TOTAL_MASK = "маска"


@dataclass
class SplineParams:
    x_column: str = ""          # колонка оси, обязателен в UI
    smoothing_mode: str = "относительное"
    relative: float = 1.0       # множитель N * var
    absolute: float = 0.0       # s как в scipy
    criterion: str = "Z-Score"
    threshold: float = 3.0


def _axis_values(df: pd.DataFrame, x_column: str) -> np.ndarray:
    if not x_column or x_column not in df.columns:
        return np.arange(len(df), dtype=float)
    values = pd.to_numeric(df[x_column], errors="coerce")
    return values.to_numpy(dtype=float)


def spline_residuals(series: pd.Series, x: np.ndarray,
                     params: SplineParams,
                     exclude: np.ndarray | None = None
                     ) -> tuple[np.ndarray, np.ndarray, float]:
    """Остатки, значения сплайна и фактическое s.
    exclude - точки, не участвующие в построении сплайна."""
    y = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
    valid = np.isfinite(x) & np.isfinite(y)
    if exclude is not None:
        valid = valid & ~exclude
    if valid.sum() < MIN_POINTS:
        empty = np.full(len(y), np.nan)
        return empty, empty, 0.0
    xv, yv = x[valid], y[valid]
    order = np.argsort(xv)
    xv, yv = xv[order], yv[order]
    unique_x, counts_index = np.unique(xv, return_inverse=True)
    if len(unique_x) < MIN_POINTS:
        empty = np.full(len(y), np.nan)
        return empty, empty, 0.0
    sums = np.bincount(counts_index, weights=yv)
    counts = np.bincount(counts_index)
    unique_y = sums / counts

    if params.smoothing_mode == "абсолютное":
        s_value = max(params.absolute, 0.0)
    else:
        s_value = max(params.relative, 1e-9) * len(unique_x) * float(np.var(unique_y))

    degree = min(3, len(unique_x) - 1)
    spline = UnivariateSpline(unique_x, unique_y, s=s_value, k=degree)
    fitted = spline(x)
    residuals = y - fitted
    residuals[~np.isfinite(y)] = np.nan
    fitted[~np.isfinite(x)] = np.nan
    return residuals, fitted, s_value


def detect_column(series: pd.Series, x: np.ndarray,
                  params: SplineParams,
                  exclude: np.ndarray | None = None
                  ) -> tuple[np.ndarray, dict, np.ndarray]:
    """Маска выбросов одной колонки, диагностика и сплайн."""
    residuals, fitted, s_used = spline_residuals(series, x, params, exclude)
    finite = np.isfinite(residuals)
    mask = np.zeros(len(series), dtype=bool)
    info = {
        "s": s_used,
        "остатков": int(finite.sum()),
        "std_остатков": float(np.nanstd(residuals)) if finite.any() else 0.0,
        "краевых_отметок": 0,
    }
    if finite.sum() < MIN_POINTS:
        return mask, info, fitted
    residual_series = pd.Series(residuals)
    mask = column_mask(residual_series, params.criterion, params.threshold)
    edge = max(int(len(series) * EDGE_FRACTION), 1)
    edge_zone = np.zeros(len(series), dtype=bool)
    edge_zone[:edge] = True
    edge_zone[-edge:] = True
    info["краевых_отметок"] = int((mask & edge_zone).sum())
    return mask, info, fitted


def detect_table(df: pd.DataFrame, columns: list,
                 params: SplineParams,
                 previous_mask: pd.DataFrame | None = None
                 ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Прогон по выбранным колонкам таблицы.

    previous_mask задан - повторный прогон, отмеченные ранее
    точки исключаются из построения сплайна.
    Возвращает маску, отчёт по колонкам и таблицу аппроксимации
    с колонками ось, эксперимент, сплайн, разность, маска.
    """
    x = _axis_values(df, params.x_column)
    mask = pd.DataFrame(False, index=df.index, columns=df.columns)
    fit_columns: dict[str, np.ndarray] = {"ось": x}
    rows = []
    any_mask = np.zeros(len(df), dtype=bool)
    for column in columns:
        if column not in df.columns:
            continue
        exclude = None
        if previous_mask is not None and column in previous_mask.columns:
            exclude = previous_mask[column].to_numpy(dtype=bool)
        col_mask, info, fitted = detect_column(df[column], x, params, exclude)
        mask[column] = col_mask
        name = str(column)
        values = pd.to_numeric(df[column], errors="coerce").to_numpy(dtype=float)
        fit_columns[name] = values
        fit_columns[name + SPLINE_SUFFIX] = fitted
        fit_columns[name + RESID_SUFFIX] = values - fitted
        fit_columns[name + MASK_SUFFIX] = col_mask.astype(int)
        any_mask = any_mask | col_mask
        rows.append({
            "колонка": name,
            "выбросов": int(col_mask.sum()),
            "доля": round(float(col_mask.mean()), 4) if len(col_mask) else 0.0,
            "s": round(info["s"], 6),
            "std_остатков": round(info["std_остатков"], 6),
            "краевых_отметок": info["краевых_отметок"],
        })
    fit_columns[TOTAL_MASK] = any_mask.astype(int)
    fit = pd.DataFrame(fit_columns, index=df.index)
    report = pd.DataFrame(rows, columns=[
        "колонка", "выбросов", "доля", "s", "std_остатков", "краевых_отметок",
    ])
    return mask, report, fit
