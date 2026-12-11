"""Pipeline without a GUI.

The core package does not import PySide6, so the whole workflow is
available from a script. Core functions accept cancel_event and signals
as optional parameters; in a terminal they are simply not passed.

Run:

    python pipeline.py data out
    python pipeline.py data out --spline --axis timestamp --fill mean
    python pipeline.py --demo data && python pipeline.py data out --lang ru

Arguments:

    data_dir   catalog with the source files
    out_dir    catalog for the results

    --lang en|ru        interface language of this script, default en
    --method IQR|MAD|Z-Score    global outlier method
    --threshold FLOAT   method threshold
    --spline            spline residual detection instead of global
    --axis NAME         axis column for the spline, default is the first
                        numeric column of each file
    --passes 1..5       number of spline passes
    --keep-edges        protect the first and the last valid point of a
                        column, this is the default
    --no-keep-edges     delete edge points too
    --fill KEY          fill gaps after outliers, method key such as mean,
                        median, mode, constant, ffill, bfill, linear
    --style KEY         output style: inherit, regional or dot
    --limit N           print at most N rows of every summary
    --demo PATH         create a demo catalog PATH and exit
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import i18n
from core import schema as S
from core.batch import batch_missing, batch_outliers, batch_spline
from core.compare import compare_stages
from core.loader import LoadDefaults, load_files
from core.missing import analyze_registry
from core.output_style import OutputStyle
from core.scanner import scan_directory
from core.sniffer import DATA_EXTENSIONS, sniff_file
from core.spline import SplineParams, residual_stats
from core.stats import StatsStore, describe_group
from models.records import Registry


# ----------------------------------------------------------------------
def ru() -> bool:
    return i18n.is_russian()


def pick_axis(df: pd.DataFrame) -> str:
    """First numeric column, otherwise the first column of the table."""
    for column in df.columns:
        if pd.api.types.is_numeric_dtype(df[column]):
            return str(column)
    return str(df.columns[0]) if len(df.columns) else ""


TITLES = {
    "scan": ("Обход", "Scanning"),
    "load": ("Загрузка в list_df0", "Loading into the source list"),
    "stats": ("Статистика F, describe по колонкам",
              "Stage F statistics, describe per column"),
    "missing": ("Диагностика пропусков F", "Gap diagnostics of stage F"),
    "outliers": ("Диагностика выбросов F", "Outlier diagnostics of stage F"),
    "compare": ("Статистика Fo и сравнение F против Fo",
                "Stage Fo statistics and comparison of F against Fo"),
    "fill": ("Заполнение пропусков Fo -> Fom, метод: {}",
             "Filling gaps Fo -> Fom, method: {}"),
    "compare2": ("Сравнение F против Fom", "Comparison of F against Fom"),
    "export": ("Выгрузка в {}", "Exporting to {}"),
}


def section(key: str, *args) -> None:
    ru_title, en_title = TITLES[key]
    title = (ru_title if ru() else en_title)
    if args:
        title = title.format(*args)
    print()
    print(f"=== {title} ===")


def show(df: pd.DataFrame, limit: int, note: str = "") -> None:
    if df.empty:
        print("пусто" if ru() else "empty")
        return
    print(df.head(limit).to_string(index=False))
    if len(df) > limit:
        more = (f"... ещё {len(df) - limit} строк" if ru()
                else f"... {len(df) - limit} more rows")
        print(more)
    if note:
        print(note)


# ----------------------------------------------------------------------
def make_demo(root: Path) -> None:
    """Demo catalog with a trend, noise, outliers and gaps."""
    rng = np.random.default_rng(7)
    root.mkdir(parents=True, exist_ok=True)
    (root / "station_a").mkdir(exist_ok=True)
    (root / "lab").mkdir(exist_ok=True)

    n = 400
    t = np.arange(n, dtype=float)
    temp = 15.0 + 0.02 * t + rng.normal(0.0, 1.2, n)
    temp[rng.integers(0, n, 6)] += 25.0
    mask = rng.random(n) < 0.04
    temp[mask] = np.nan
    frame = pd.DataFrame({
        "timestamp": t,
        "temp": np.round(temp, 3),
        "wind": np.round(rng.gamma(2.0, 1.5, n), 3),
        "status": np.where(rng.random(n) < 0.1, "fault", "ok"),
    })
    frame.to_csv(root / "station_a" / "2024.csv", sep=";", decimal=",",
                 index=False, encoding="utf-8-sig")

    frame2 = pd.DataFrame({
        "timestamp": t,
        "pressure": np.round(1000.0 + 5.0 * np.sin(t / 40.0)
                              + rng.normal(0.0, 0.8, n), 3),
        "note": ["calib"] * n,
    })
    frame2.loc[rng.integers(0, n, 4), "pressure"] = 9000.0
    frame2.to_csv(root / "lab" / "run1.txt", sep=",", decimal=".",
                  index=False, encoding="cp1251")
    print(f"демонстрационный каталог создан: {root}" if ru()
          else f"demo catalog created: {root}")


# ----------------------------------------------------------------------
def run(data_dir: Path, out_dir: Path, args) -> int:
    style = OutputStyle(mode=args.style) if args.style else OutputStyle.load()
    keep_edges = args.keep_edges
    edges_note = ("крайние точки защищены" if ru()
                  else "edge points protected") if keep_edges else (
                      "крайние точки тоже удаляются" if ru()
                      else "edge points are deleted as well")

    # 1. catalog inspection, task 1
    section("scan")
    entries = scan_directory(data_dir)
    files = [e for e in entries
             if not e.is_dir and e.path.suffix.lower() in DATA_EXTENSIONS]
    sniffed = {e.path: sniff_file(e.path) for e in files}
    data_files = [(p, r) for p, r in sniffed.items() if r.is_data]
    dirs = sum(1 for e in entries if e.is_dir)
    print(f"каталогов: {dirs}, файлов: {len(files)}, с данными: {len(data_files)}"
          if ru() else
          f"directories: {dirs}, files: {len(files)}, with data: {len(data_files)}")
    for path, result in list(sniffed.items())[: args.limit]:
        flag = "да" if result.is_data else "нет"
        if not ru():
            flag = "yes" if result.is_data else "no"
        print(f"  [{flag}] {path.relative_to(data_dir)}  {result.reason}")

    if not data_files:
        print("файлов с данными не найдено" if ru() else "no data files found")
        return 1

    # 2. loading, the source list
    section("load")
    records, errors = load_files(data_files, LoadDefaults())
    registry = Registry("Tables")
    registry.extend(records)
    print(f"таблиц: {len(records)}, ошибок: {len(errors)}" if ru()
          else f"tables: {len(records)}, errors: {len(errors)}")
    for error in errors:
        print(f"  НЕ ЗАГРУЖЕН {error.path}: {error.message}" if ru()
              else f"  NOT LOADED {error.path}: {error.message}")
    show(pd.DataFrame([{
        S.SOURCE: r.display_name, S.ROWS: r.n_rows, S.COLS: r.n_cols,
        S.SEP: r.params.sep, S.DECIMAL: r.params.decimal,
        S.ENCODING: r.params.encoding,
    } for r in registry]), args.limit)

    # 3. statistics of the source stage
    section("stats")
    store = StatsStore()
    stats_f = describe_group(registry, "F")
    store.put("F", stats_f)
    show(stats_f, args.limit)

    # 4. gap diagnostics
    section("missing")
    missing_f = analyze_registry(registry)
    show(missing_f[missing_f[S.MISSING] > 0], args.limit)

    # 5. outlier detection before cleaning
    section("outliers")
    print(f"  правило: {edges_note}" if ru() else f"  rule: {edges_note}")
    fits: dict[str, pd.DataFrame] = {}
    if args.spline:
        per_file = {}
        for source in registry.by_stage("F"):
            axis = args.axis or pick_axis(source.df)
            columns = [str(c) for c in source.df.columns
                       if pd.api.types.is_numeric_dtype(source.df[c])
                       and str(c) != axis]
            per_file[source.full_name] = {"x_column": axis, "columns": columns}
        params = SplineParams(
            criterion=args.method or "Z-Score",
            threshold=args.threshold if args.threshold is not None else 3.0,
        )
        created, report, replaced, warnings, fits = batch_spline(
            registry, per_file, params, passes=args.passes,
            keep_edges=keep_edges,
        )
        for warning in warnings:
            print(f"  СПЛАЙН: {warning}" if ru() else f"  SPLINE: {warning}")
        show(report, args.limit)
        for name, fit in fits.items():
            print(f"\n  {'остатки' if ru() else 'residuals'} {name}:")
            show(residual_stats(fit), args.limit)
    else:
        method = args.method or "IQR"
        threshold = args.threshold if args.threshold is not None else 1.5
        from core.outliers import preview_registry
        notes: list[str] = []
        if keep_edges:
            print("  предпросмотр считается без защиты краёв, "
                  "он только показывает сырой результат метода" if ru() else
                  "  preview ignores the edge rule, it shows the raw method")
        show(preview_registry(registry, method, threshold), args.limit)
        created, report, replaced = batch_outliers(
            registry, method, threshold, keep_edges=keep_edges, notes=notes
        )
        for note in notes:
            print(f"  КРАЙ: {note}" if ru() else f"  EDGE: {note}")
        show(report, args.limit)

    # 6. statistics of the outlier-free stage and comparison
    section("compare")
    stats_fo = describe_group(registry, "Fo")
    store.put("Fo", stats_fo)
    comparison, excluded, warnings = compare_stages(registry, store, "F", "Fo")
    for warning in warnings:
        print("  СРАВНЕНИЕ: " + warning if ru() else "  COMPARE: " + warning)
    interesting = [S.STD, S.SKEW, S.KURTOSIS, S.COUNT, S.MIN, S.MAX]
    show(comparison[comparison[S.INDICATOR].isin(interesting)], args.limit * 2)
    if not excluded.empty:
        show(excluded, args.limit)

    # 7. gap handling
    if args.fill:
        section("fill", args.fill)
        created, report, replaced = batch_missing(
            registry, "Fo", args.fill, "column", 0, 0.0
        )
        show(report[report[S.BEFORE] > 0], args.limit)
        store.put("Fom", describe_group(registry, "Fom"))
        section("compare2")
        comparison2, _, _ = compare_stages(registry, store, "F", "Fom")
        show(comparison2[comparison2[S.INDICATOR] == S.COUNT], args.limit)

    # 8. export
    section("export", out_dir)
    stages = ["F", "Fo"] + (["Fom"] if args.fill else [])
    for stage in stages:
        for record in registry.by_stage(stage):
            style.write_csv(
                record.df, out_dir / stage / record.flat_name(data_dir),
                record=record,
            )
        snap = store.get(stage)
        if snap is not None:
            style.write_csv(snap, out_dir / "stats" / f"stats_{stage}.csv")
    if args.spline:
        for record in registry.by_stage("F"):
            fit = fits.get(record.full_name)
            if fit is None:
                continue
            style.write_csv(
                fit, out_dir / "spline" / record.flat_name(data_dir, "_spline.csv")
            )
            residuals = residual_stats(fit)
            if not residuals.empty:
                residuals.insert(0, S.SOURCE, record.full_name)
                style.write_csv(
                    residuals,
                    out_dir / "spline" / record.flat_name(data_dir, "_residuals.csv"),
                )
    style.write_csv(comparison, out_dir / "reports" / "comparison.csv")
    written = sum(1 for _ in out_dir.rglob("*.csv"))
    print(f"файлов csv записано: {written}" if ru()
          else f"csv files written: {written}")
    print("готово" if ru() else "done")
    return 0


# ----------------------------------------------------------------------
def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Pipeline without a GUI")
    parser.add_argument("data_dir", nargs="?", type=Path)
    parser.add_argument("out_dir", nargs="?", type=Path)
    parser.add_argument("--lang", choices=["en", "ru"], default="en")
    parser.add_argument("--method", choices=list(i18n.CRITERIA_KEYS))
    parser.add_argument("--threshold", type=float)
    parser.add_argument("--spline", action="store_true")
    parser.add_argument("--axis", default="")
    parser.add_argument("--passes", type=int, default=1)
    parser.add_argument(
        "--keep-edges",
        dest="keep_edges",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="protect the first and the last valid point of a column",
    )
    parser.add_argument("--fill", default="")
    parser.add_argument("--style", default="")
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--demo", type=Path)
    args = parser.parse_args(argv)

    i18n.set_language(args.lang)

    if args.demo is not None:
        make_demo(args.demo)
        return 0
    if args.data_dir is None or args.out_dir is None:
        parser.print_help()
        return 2
    if not args.data_dir.is_dir():
        message = (f"каталог не найден: {args.data_dir}" if ru()
                   else f"catalog not found: {args.data_dir}")
        print(message, file=sys.stderr)
        return 2
    return run(args.data_dir, args.out_dir, args)


if __name__ == "__main__":
    sys.exit(main())
