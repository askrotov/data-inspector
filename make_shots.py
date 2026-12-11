#!/usr/bin/env python3
"""Deterministic interface screenshots for Data Inspector.

Run:
    uv run python make_shots.py
    uv run python make_shots.py --ru

Output: numbered PNG files in docs/img/, one per window state, plus
clean matplotlib figures saved straight from the canvas at 160 dpi.

The script drives the real widgets through the same code paths the GUI
uses, but every core call is synchronous, so no worker thread has to
finish before a frame is grabbed. Message boxes are stubbed to accept
silently, otherwise a modal dialog would block the whole run.

Requires the left rail in ui/main_window.py: _build_rail, RAIL_ICONS,
RAIL_GROUPS and ui/icons.py. Without them the rail shot fails with
AttributeError on purpose, because the rail is documented UI.
"""
from __future__ import annotations

import argparse
import faulthandler
import os
import pathlib
import sys
import tempfile
import time

from PySide6.QtCore import Qt, qInstallMessageHandler
from PySide6.QtWidgets import QApplication, QMessageBox

import i18n
from core.batch import batch_outliers
from core.compare import compare_stages
from core.loader import LoadDefaults, load_files
from core.missing import analyze_registry
from core.outliers import preview_registry
from core.output_style import OutputStyle
from core.scanner import scan_directory
from core.sniffer import DATA_EXTENSIONS, sniff_file
from core.stats import describe_group
from models.records import Registry
from pipeline import make_demo
from ui.batch_dialog import (
    BatchMissingDialog,
    BatchOutliersDialog,
    BatchSplineDialog,
    OutliersDiagnoseDialog,
)
from ui.dialogs import ResidualsDialog, SummaryDialog
from ui.load_dialog import LoadDialog
from ui.main_window import MainWindow
from ui.style_dialog import StyleDialog
from ui.viewer import ViewerWindow

parser = argparse.ArgumentParser(description="interface screenshots")
parser.add_argument("--lang", choices=["en", "ru"], default="en")
parser.add_argument("--out", default="docs/img")
parser.add_argument("--ru", action="store_true",
                    help="also capture the Russian main window")
args = parser.parse_args()

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / args.out
OUT.mkdir(parents=True, exist_ok=True)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
i18n.set_language(args.lang)
faulthandler.enable()
faulthandler.dump_traceback_later(180, exit=True)

# Modal dialogs must not block the run.
for _name in ("information", "warning", "critical", "about"):
    setattr(QMessageBox, _name,
            staticmethod(lambda *a, **kw: QMessageBox.StandardButton.Ok))
QMessageBox.question = staticmethod(
    lambda *a, **kw: QMessageBox.StandardButton.Yes
)


def _quiet(mode, context, message):
    if "does not support" in message:
        return
    print(message, flush=True)


qInstallMessageHandler(_quiet)

app = QApplication(sys.argv[:1])
created: list[str] = []


def log(*parts) -> None:
    print(*parts, flush=True)


def pump(rounds: int = 8, pause: float = 0.03) -> None:
    for _ in range(rounds):
        app.processEvents()
        time.sleep(pause)


def grab(name: str, widget) -> None:
    """Save one widget to docs/img/name.png. The widget is mandatory."""
    if widget is None:
        raise SystemExit(f"[FAIL] no widget for {name}")
    widget.raise_()
    widget.activateWindow()
    pump()
    widget.repaint()
    pump(2)
    pixmap = widget.grab()
    path = OUT / f"{name}.png"
    if pixmap.isNull() or not pixmap.save(str(path)):
        raise SystemExit(f"[FAIL] cannot save {path}")
    created.append(path.name)
    log(f"saved {path.name}  {pixmap.width()}x{pixmap.height()}")


def plot_figure(widget):
    """The matplotlib Figure of a PlotWidget, whatever the attribute name."""
    figure = getattr(widget, "figure", None)
    if figure is not None and hasattr(figure, "savefig"):
        return figure
    canvas = getattr(widget, "canvas", None)
    return getattr(canvas, "figure", None)


def save_fig(name: str, figure, dpi: int = 160) -> None:
    if figure is None:
        log(f"skip {name}: no figure")
        return
    try:
        figure.canvas.draw()
    except Exception as exc:
        log(f"skip {name}: draw failed {exc}")
        return
    path = OUT / f"{name}.png"
    figure.savefig(path, dpi=dpi, bbox_inches="tight")
    created.append(path.name)
    log(f"saved {path.name}  (figure, {dpi} dpi)")


def shot_dialog(name: str, dialog, size=None) -> None:
    if size:
        dialog.resize(*size)
    dialog.show()
    pump()
    grab(name, dialog)
    dialog.close()
    pump(2)


def show_tab(widget, panel) -> None:
    widget.setCurrentWidget(panel)
    pump()


def select_combo(combo, wanted: str) -> None:
    """Pick an item by text or by data, silently keep current on miss."""
    index = combo.findText(wanted)
    if index < 0:
        index = combo.findData(wanted)
    if index >= 0:
        combo.setCurrentIndex(index)


def load_demo() -> tuple[Registry, pathlib.Path, list]:
    """Demo catalog, scanned, sniffed and loaded without threads."""
    work = pathlib.Path(tempfile.mkdtemp(prefix="di_shots_"))
    data = work / "data"
    make_demo(data)
    entries = scan_directory(data)
    files = [e for e in entries
             if not e.is_dir and e.path.suffix.lower() in DATA_EXTENSIONS]
    marks = {e.path: sniff_file(e.path) for e in files}
    records, errors = load_files([(p, s) for p, s in marks.items()],
                                 LoadDefaults())
    if errors:
        raise SystemExit(f"[FAIL] load errors: {[e.message for e in errors]}")
    registry = Registry("Tables")
    registry.extend(records)
    return registry, data, entries


# ------------------------------------------------------------------ main
registry, data_root, entries = load_demo()
window = MainWindow()
window.resize(1500, 900)
window.show()
pump()

grab("01_main_empty", window)
grab("02_rail", window.rail)

window.root = data_root
window.entries = entries
window.tree.populate(data_root, entries)
window.tree.set_marks({e.path: sniff_file(e.path) for e in entries
                       if not e.is_dir})
window.registry.extend(registry)
window.registry_panel.refresh()
window.load_action.setEnabled(True)
window.status_label.setText("Source tables: 2, errors: 0")
grab("03_main_tree", window.tree)
grab("04_main_tables", window.registry_panel)

stats_f = describe_group(window.registry, "F")
window.stats_store.put("F", stats_f)
window.stats_panel.set_result(stats_f)
show_tab(window.tabs, window.stats_panel)
grab("05_tab_stats", window)

window.missing_panel.set_result(analyze_registry(window.registry))
show_tab(window.tabs, window.missing_panel)
grab("06_tab_gaps", window)

window.outliers_panel.set_result(
    preview_registry(window.registry, "IQR", 1.5)
)
show_tab(window.tabs, window.outliers_panel)
grab("07_tab_outliers", window)

batch_outliers(window.registry, "IQR", 1.5)
window.registry_panel.refresh()
window.stats_store.put("Fo", describe_group(window.registry, "Fo"))
comparison, _excluded, _warnings = compare_stages(
    window.registry, window.stats_store, "F", "Fo"
)
window.compare_panel.set_result(comparison)
show_tab(window.tabs, window.compare_panel)
grab("08_tab_compare", window)

report = window.outlier_report
if report is None or report.empty:
    report = window.stats_store.get("Fo")
window.reports_panel.set_result(report)
show_tab(window.tabs, window.reports_panel)
grab("09_tab_reports", window)

window.log.appendPlainText("Spline outliers: created Fo 2, flagged cells 9")
window.dock.show()
grab("10_main_log", window)

# ---------------------------------------------------------------- dialogs
shot_dialog("11_dialog_load", LoadDialog(2, window), (460, 360))
shot_dialog("12_dialog_outliers_batch", BatchOutliersDialog(2, 0, window),
            (480, 380))
shot_dialog("13_dialog_spline_batch",
            BatchSplineDialog(window.registry.by_stage("F"), 0, window),
            (940, 640))
shot_dialog("14_dialog_gaps_batch", BatchMissingDialog(2, 2, 0, window),
            (520, 420))
shot_dialog("15_dialog_diagnose", OutliersDiagnoseDialog("source", window),
            (420, 300))
shot_dialog("16_dialog_style", StyleDialog(OutputStyle(), window), (460, 340))

# ---------------------------------------------------------------- viewer
source = window.registry.by_stage("F")[0]
viewer = ViewerWindow(source, window)
viewer.resize(1280, 800)
viewer.show()
pump()
grab("17_viewer_table", viewer)

select_combo(viewer.method, "IQR")
viewer._on_mark()
pump()
grab("18_viewer_marked", viewer)

show_tab(viewer.data_tabs, viewer.plot_widget)
select_combo(viewer.plot_widget.y_combo, "temp")
pump()
save_fig("19_plot_marked", plot_figure(viewer.plot_widget))
grab("20_viewer_plot", viewer)

viewer.plot_widget.edit_check.setChecked(True)
pump()
grab("21_viewer_edit_mode", viewer)

if viewer.columns_list.count() > 0:
    select_combo(viewer.x_axis, "timestamp")
    for row in range(viewer.columns_list.count()):
        item = viewer.columns_list.item(row)
        item.setCheckState(
            Qt.CheckState.Checked if item.text() == "temp"
            else Qt.CheckState.Unchecked
        )
    viewer._on_run_spline()
    pump()
show_tab(viewer.data_tabs, viewer.plot_widget)
pump()
save_fig("22_plot_spline", plot_figure(viewer.plot_widget))
grab("23_viewer_spline", viewer)

if getattr(viewer, "_summary", None) is not None \
        and not viewer._summary.empty:
    shot_dialog("24_dialog_summary", SummaryDialog(viewer._summary, viewer),
                (820, 480))
if getattr(viewer, "_residuals", None) is not None \
        and not viewer._residuals.empty:
    shot_dialog("25_dialog_residuals", ResidualsDialog(viewer._residuals, viewer),
                (820, 480))

viewer._on_reset()
select_combo(viewer.fill_method, "mean")
viewer._on_fill()
show_tab(viewer.data_tabs, viewer.plot_widget)
pump()
save_fig("26_plot_filled", plot_figure(viewer.plot_widget))
grab("27_viewer_filled", viewer)

viewer.close()
pump(2)

# ------------------------------------------------------------------- ru
if args.ru or args.lang == "ru":
    other = "ru" if args.lang == "en" else "en"
    i18n.set_language(other)
    second = MainWindow()
    second.resize(1500, 900)
    second.show()
    pump()
    grab(f"28_main_{other}", second)
    second.close()
    pump(2)

window.close()
pump(2)
faulthandler.cancel_dump_traceback_later()
log(f"\nDONE: {len(created)} files in {OUT}")
sys.exit(0)
