"""Main window, stage pipeline. Package ui, file main_window.py.

Stages F, Fo, Fm, Fom in a single registry with a stage filter.
Commands are grouped in menus: File, Analysis, Processing, Service,
every item has a shortcut. The bottom bar holds only the stage
selector, stage statistics and comparison. Language can be switched
at runtime from the Service menu, every panel retranslates itself.

Tabs: tables, statistics, gaps, outliers, residuals, comparison,
reports. Outlier diagnostics only compute and display, data is not
changed. Batch outlier runs carry the edge protection choice from the
dialog down to core/batch.py, where the first and the last valid point
of a column are kept.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from PySide6.QtCore import QSize, Qt, QThreadPool
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDockWidget,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QSplitter,
    QTabWidget,
    QToolBar,
)

import i18n
import texts
from core import schema as S
from core.batch import batch_missing, batch_outliers, batch_spline
from core.compare import compare_stages
from core.loader import load_files
from core.missing import analyze_registry as missing_registry
from core.output_style import OutputStyle
from core.scanner import ScanEntry, scan_directory
from core.sniffer import DATA_EXTENSIONS, sniff_file
from core.spline import residual_stats
from core.stats import StatsStore, describe_group, describe_record
from models.records import Registry
from ui.analysis_panel import AnalysisPanel
from ui.batch_dialog import (
    BatchMissingDialog,
    BatchOutliersDialog,
    BatchSplineDialog,
    OutliersDiagnoseDialog,
)
from ui.icons import icon
from ui.load_dialog import LoadDialog
from ui.registry_panel import RegistryPanel
from ui.style_dialog import StyleDialog
from ui.tree_panel import TreePanel
from ui.viewer import ViewerWindow
from workers.tasks import Worker


def _tr(en: str, ru: str) -> str:
    return ru if i18n.is_russian() else en


def scan_job(root, cancel_event, signals):
    def report(count):
        signals.progress.emit(
            -1, _tr(f"Scanned entries: {count}", f"Найдено записей: {count}")
        )

    return scan_directory(root, cancel_event, report)


def sniff_job(entries, cancel_event, signals):
    files = [
        e for e in entries
        if not e.is_dir and e.path.suffix.lower() in DATA_EXTENSIONS
    ]
    total = len(files)
    results = {}
    for index, entry in enumerate(files):
        if cancel_event.is_set():
            break
        results[entry.path] = sniff_file(entry.path)
        if index % 50 == 0 or index == total - 1:
            percent = int(100 * (index + 1) / max(total, 1))
            signals.progress.emit(
                percent,
                _tr(f"Marking: {index + 1} of {total}",
                    f"Разметка: {index + 1} из {total}"),
            )
    return results


def load_job(selected, defaults, cancel_event, signals):
    return load_files(selected, defaults, cancel_event, signals)


def stats_job(group, stage, cancel_event, signals):
    return describe_group(group, stage, cancel_event, signals)


def missing_job(group, cancel_event, signals):
    return missing_registry(group, cancel_event, signals)


def outliers_job(group, method, threshold, cancel_event, signals):
    from core.outliers import preview_registry
    return preview_registry(group, method, threshold, cancel_event, signals)


def batch_outliers_job(registry, method, threshold, keep_edges, notes,
                       cancel_event, signals):
    return batch_outliers(registry, method, threshold, cancel_event, signals,
                          keep_edges=keep_edges, notes=notes)


def batch_spline_job(registry, per_file, params, passes, keep_edges,
                     cancel_event, signals):
    return batch_spline(registry, per_file, params, passes,
                        cancel_event, signals, keep_edges=keep_edges)


def batch_missing_job(registry, params, cancel_event, signals):
    return batch_missing(registry, cancel_event=cancel_event,
                         signals=signals, **params)


def compare_job(registry, store, stage_a, stage_b, cancel_event, signals):
    return compare_stages(registry, store, stage_a, stage_b,
                          cancel_event, signals)


def _stage_group(registry: Registry, stage: str) -> Registry:
    """Temporary registry holding one stage for diagnostics."""
    group = Registry(stage)
    group.extend(registry.by_stage(stage))
    return group


MENU_TITLES = {
    "file": ("File", "Файл"),
    "analysis": ("Analysis", "Анализ"),
    "process": ("Processing", "Обработка"),
    "service": ("Service", "Сервис"),
    "language": ("Language", "Язык"),
}

ACTION_TITLES = {
    "open": ("Open catalog...", "Открыть каталог..."),
    "load": ("Load selected", "Загрузить выбранные"),
    "remove": ("Remove selected from list", "Удалить выбранные из списка"),
    "save_stage": ("Save stage", "Сохранить стадию"),
    "save_all": ("Save everything", "Сохранить всё"),
    "quit": ("Quit", "Выход"),
    "stats": ("Stage statistics", "Статистика стадии"),
    "missing": ("Gap diagnostics", "Диагностика пропусков"),
    "outliers": ("Outlier diagnostics", "Диагностика выбросов"),
    "compare": ("Compare stages", "Сравнить стадии"),
    "view": ("View and clean", "Просмотр и очистка"),
    "outliers_global": ("Outliers, global", "Выбросы глобально"),
    "outliers_spline": ("Outliers, spline", "Выбросы сплайном"),
    "gaps_batch": ("Gaps, batch", "Пропуски пакетно"),
    "style": ("Output style", "Стиль вывода"),
    "cancel": ("Cancel task", "Отменить задачу"),
}

RAIL_ICONS = {
    "open": "folder", "load": "load", "remove": "trash",
    "save_stage": "disk", "save_all": "disks",
    "stats": "bars", "missing": "grid", "outliers": "scatter",
    "compare": "compare", "view": "search",
    "outliers_global": "circle", "outliers_spline": "curve",
    "gaps_batch": "rows", "style": "sliders", "cancel": "cross",
}

RAIL_GROUPS = [
    ("open", "load", "remove"),
    ("stats", "missing", "outliers", "compare"),
    ("view", "outliers_global", "outliers_spline", "gaps_batch"),
    ("save_stage", "save_all"),
]

BAR_TITLES = {
    "toolbar": ("Diagnostics", "Диагностика"),
    "stage": (" Stage ", " Стадия "),
    "stats": ("Stage statistics", "Статистика стадии"),
    "compare": ("Compare ", "Сравнить "),
    "and": (" and ", " и "),
    "compare_go": ("Compare", "Сравнить"),
}

TAB_KEYS = ["tab_tables", "tab_stats", "tab_missing", "tab_outliers",
            "tab_residuals", "tab_compare", "tab_reports"]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.root: Path | None = None
        self.entries: list[ScanEntry] = []
        self.registry = Registry("Tables")
        self.stats_store = StatsStore()
        self.outlier_report = pd.DataFrame()
        self.missing_report = pd.DataFrame()
        self.residual_report = pd.DataFrame()
        self.spline_fits: dict[str, pd.DataFrame] = {}
        self.edge_notes: list[str] = []
        self.export_fits = True
        self.style = OutputStyle.load()

        self._build_widgets()
        self._build_menu()
        self._build_bar()
        self._build_rail()
        self.retranslate()

    # ------------------------------------------------------------------
    def _build_widgets(self) -> None:
        self.pool = QThreadPool.globalInstance()
        self.workers: list[Worker] = []
        self.viewers: list[ViewerWindow] = []

        self.tree = TreePanel(self)
        self.tree.selectionCountChanged.connect(self._on_selection_count)

        self.registry_panel = RegistryPanel(self.registry, self)
        self.registry_panel.recordActivated.connect(self._on_record_activated)
        self.registry_panel.saveRecordRequested.connect(self._save_record)
        self.registry_panel.recordsRemoveRequested.connect(self._remove_records)
        self.stats_panel = AnalysisPanel("panel_stats", self)
        self.missing_panel = AnalysisPanel("panel_missing", self)
        self.outliers_panel = AnalysisPanel("panel_outliers", self)
        self.residuals_panel = AnalysisPanel("panel_residuals", self)
        self.compare_panel = AnalysisPanel("panel_compare", self)
        self.reports_panel = AnalysisPanel("panel_reports", self)
        for panel in (self.stats_panel, self.missing_panel, self.outliers_panel,
                      self.residuals_panel):
            panel.sourceActivated.connect(self._open_by_name)

        self.tabs = QTabWidget(self)
        for panel in (self.registry_panel, self.stats_panel, self.missing_panel,
                      self.outliers_panel, self.residuals_panel,
                      self.compare_panel, self.reports_panel):
            self.tabs.addTab(panel, "")

        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        splitter.addWidget(self.tree)
        splitter.addWidget(self.tabs)
        splitter.setSizes([500, 800])
        self.setCentralWidget(splitter)

        self.log = QPlainTextEdit(self)
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5000)
        self.dock = QDockWidget("Log", self)
        self.dock.setWidget(self.log)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock)

        self.progress = QProgressBar(self)
        self.progress.setMaximumWidth(220)
        self.progress.setVisible(False)
        self.status_label = QLabel("")
        self.statusBar().addWidget(self.status_label, 1)
        self.statusBar().addPermanentWidget(self.progress)

    # ------------------------------------------------------------------
    def _build_menu(self) -> None:
        bar = self.menuBar()
        self.menus = {}
        self.actions = {}
        for key in MENU_TITLES:
            if key != "language":
                self.menus[key] = bar.addMenu("")

        def add(menu_key, name, slot, shortcut=None):
            action = QAction("", self)
            action.triggered.connect(slot)
            if shortcut is not None:
                action.setShortcut(shortcut)
                action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            self.actions[name] = action
            self.menus[menu_key].addAction(action)
            return action

        add("file", "open", self.open_folder, QKeySequence("Ctrl+O"))
        self.load_action = add("file", "load", self.load_selected,
                               QKeySequence("Ctrl+L"))
        self.load_action.setEnabled(False)
        add("file", "remove", self._remove_from_menu, QKeySequence("Shift+Del"))
        self.menus["file"].addSeparator()
        add("file", "save_stage", self._save_stage, QKeySequence("Ctrl+S"))
        add("file", "save_all", self._save_all, QKeySequence("Ctrl+Shift+S"))
        self.menus["file"].addSeparator()
        add("file", "quit", self.close, QKeySequence("Ctrl+Q"))

        add("analysis", "stats", self._start_stats, QKeySequence("F5"))
        add("analysis", "missing", self._start_missing, QKeySequence("F6"))
        add("analysis", "outliers", self._start_outliers, QKeySequence("F7"))
        self.menus["analysis"].addSeparator()
        add("analysis", "compare", self._start_compare, QKeySequence("F8"))

        add("process", "view", self._clean_selected, QKeySequence("F4"))
        self.menus["process"].addSeparator()
        add("process", "outliers_global", self._start_batch_outliers,
            QKeySequence("Shift+F4"))
        add("process", "outliers_spline", self._start_batch_spline,
            QKeySequence("Shift+F5"))
        add("process", "gaps_batch", self._start_batch_missing,
            QKeySequence("Shift+F6"))

        add("service", "style", self._edit_style, QKeySequence("Ctrl+,"))
        add("service", "cancel", self._cancel_all, QKeySequence("Esc"))

        self.menus["language"] = self.menus["service"].addMenu("")
        group = QActionGroup(self)
        self.lang_actions = {}
        for code in ("en", "ru"):
            action = QAction("", self)
            action.setCheckable(True)
            action.setChecked(code == i18n.LANG)
            action.triggered.connect(lambda checked, c=code: self._switch_lang(c))
            group.addAction(action)
            self.menus["language"].addAction(action)
            self.lang_actions[code] = action
        for name, key in RAIL_ICONS.items():
            self.actions[name].setIcon(icon(key))


    def _build_bar(self) -> None:
        self.bar = QToolBar("Diagnostics", self)
        self.bar.setMovable(False)
        self.addToolBar(Qt.ToolBarArea.BottomToolBarArea, self.bar)

        self.bar_widgets = {}
        self.bar_widgets["stage"] = QLabel("", self)
        self.bar.addWidget(self.bar_widgets["stage"])
        self.stats_stage = QComboBox(self)
        self.bar.addWidget(self.stats_stage)

        self.stats_action = QAction("", self)
        self.stats_action.triggered.connect(self._start_stats)
        self.bar.addAction(self.stats_action)

        self.bar.addSeparator()
        self.bar_widgets["compare"] = QLabel("", self)
        self.bar.addWidget(self.bar_widgets["compare"])
        self.compare_a = QComboBox(self)
        self.bar.addWidget(self.compare_a)
        self.bar_widgets["and"] = QLabel("", self)
        self.bar.addWidget(self.bar_widgets["and"])
        self.compare_b = QComboBox(self)
        self.bar.addWidget(self.compare_b)

        self.compare_action = QAction("", self)
        self.compare_action.triggered.connect(self._start_compare)
        self.bar.addAction(self.compare_action)

    def _build_rail(self) -> None:
        self.rail = QToolBar("Tools", self)
        self.rail.setMovable(False)
        self.rail.setFloatable(False)
        self.rail.setOrientation(Qt.Orientation.Vertical)
        self.rail.setIconSize(QSize(24, 24))
        self.rail.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, self.rail)
        for group in RAIL_GROUPS:
            for name in group:
                self.rail.addAction(self.actions[name])
            self.rail.addSeparator()
        self.lang_toggle = QAction("", self)
        self.lang_toggle.setIcon(icon("globe"))
        self.lang_toggle.triggered.connect(
            lambda: self._switch_lang("ru" if i18n.is_russian() else "en")
        )
        self.rail.addAction(self.lang_toggle)
        self.rail.addAction(self.actions["style"])
        self.rail.addAction(self.actions["cancel"])

    # ------------------------------------------------------------------
    def retranslate(self) -> None:
        self.setWindowTitle(_tr("Data Inspector - stage pipeline",
                                "Data Inspector - конвейер стадий"))
        for key, title in MENU_TITLES.items():
            self.menus[key].setTitle(_tr(*title))
        for name, title in ACTION_TITLES.items():
            self.actions[name].setText(_tr(*title))
        for code, action in self.lang_actions.items():
            action.setText("Русский" if code == "ru" else "English")

        for index, key in enumerate(TAB_KEYS):
            self.tabs.setTabText(index, texts.t(key))
        self.dock.setWindowTitle(_tr("Log", "Журнал"))

        self.rail.setWindowTitle(_tr("Tools", "Инструменты"))
        self.lang_toggle.setText(_tr("Switch language", "Переключить язык"))

        self.registry.name = _tr("Tables", "Таблицы")
        self.tree.retranslate()
        self.registry_panel.retranslate()
        for panel in (self.stats_panel, self.missing_panel, self.outliers_panel,
                      self.residuals_panel, self.compare_panel,
                      self.reports_panel):
            panel.retranslate()

        self.bar.setWindowTitle(_tr(*BAR_TITLES["toolbar"]))
        self.bar_widgets["stage"].setText(_tr(*BAR_TITLES["stage"]))
        self.bar_widgets["compare"].setText(_tr(*BAR_TITLES["compare"]))
        self.bar_widgets["and"].setText(_tr(*BAR_TITLES["and"]))
        self.stats_action.setText(_tr(*BAR_TITLES["stats"]))
        self.compare_action.setText(_tr(*BAR_TITLES["compare_go"]))
        self._rebuild_stage_combos()

        if self.root is None:
            self.status_label.setText(
                _tr("No catalog selected", "Каталог не выбран")
            )

    def _rebuild_stage_combos(self) -> None:
        for combo, default in ((self.stats_stage, "F"),
                               (self.compare_a, "F"),
                               (self.compare_b, "Fo")):
            current = combo.currentData() or default
            combo.blockSignals(True)
            combo.clear()
            for code in i18n.STAGE_CODES:
                combo.addItem(i18n.stage_label(code), code)
            index = combo.findData(current)
            combo.setCurrentIndex(index if index >= 0 else 0)
            combo.blockSignals(False)

    def _switch_lang(self, code: str) -> None:
        i18n.set_language(code)
        for lang, action in self.lang_actions.items():
            action.setChecked(lang == code)
        self.retranslate()
        self._log(_tr(f"Language: {code}", f"Язык интерфейса: {code}"))

    # ------------------------------------------------------------------
    def _log(self, text: str) -> None:
        self.log.appendPlainText(text)

    def _run(self, fn, *args, on_result=None) -> None:
        worker = Worker(fn, *args)
        worker.signals.progress.connect(self._on_progress)
        worker.signals.error.connect(self._on_error)
        worker.signals.finished.connect(lambda: self._on_finished(worker))
        if on_result is not None:
            worker.signals.result.connect(on_result)
        self.workers.append(worker)
        self.progress.setVisible(True)
        self.pool.start(worker)

    def _on_progress(self, percent: int, text: str) -> None:
        if percent < 0:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(percent)
        self.status_label.setText(text)

    def _on_error(self, traceback_text: str) -> None:
        self._log("ERROR\n" + traceback_text)
        self.status_label.setText(
            _tr("Error, see the log", "Ошибка, подробности в журнале")
        )

    def _on_finished(self, worker: Worker) -> None:
        if worker in self.workers:
            self.workers.remove(worker)
        if not self.workers:
            self.progress.setVisible(False)
            self.progress.setRange(0, 100)

    def _cancel_all(self) -> None:
        for worker in self.workers:
            worker.cancel()
        self.status_label.setText(
            _tr("Cancellation requested", "Отмена запрошена")
        )

    # ------------------------------------------------------------------
    def _edit_style(self) -> None:
        dialog = StyleDialog(self.style, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        mode, encoding = dialog.values()
        self.style.mode = mode
        self.style.encoding = encoding
        self.style.save()
        self._log(
            _tr(f"Output style: {mode}, encoding {encoding}",
                f"Стиль вывода: {i18n.style_label(mode)}, кодировка {encoding}")
        )

    # ------------------------------------------------------------------
    def open_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, _tr("Choose the data catalog", "Выберите каталог данных")
        )
        if not folder:
            return
        self._cancel_all()
        self.root = Path(folder)
        self.status_label.setText(
            _tr(f"Scanning: {self.root}", f"Обход: {self.root}")
        )
        self._log(_tr(f"Scanning {self.root}", f"Обход каталога {self.root}"))
        self._run(scan_job, self.root, on_result=self._on_scan_done)

    def _on_scan_done(self, entries) -> None:
        self.entries = entries
        dirs = sum(1 for e in entries if e.is_dir)
        files = len(entries) - dirs
        self.tree.populate(self.root, entries)
        self._log(
            _tr(f"Directories: {dirs}, files: {files}",
                f"Найдено каталогов: {dirs}, файлов: {files}")
        )
        self._run(sniff_job, self.entries, on_result=self._on_sniff_done)

    def _on_sniff_done(self, results) -> None:
        self.tree.set_marks(results)
        data_count = sum(1 for r in results.values() if r.is_data)
        self._log(
            _tr(f"Candidates: {len(results)}, with data: {data_count}",
                f"Размечено кандидатов: {len(results)}, с данными: {data_count}")
        )
        self.status_label.setText(
            _tr(f"Done. Data files: {data_count} of {len(results)}",
                f"Готово. Файлов с данными: {data_count} из {len(results)}")
        )

    def _on_selection_count(self, count: int) -> None:
        self.load_action.setEnabled(count > 0)

    # ------------------------------------------------------------------
    def load_selected(self) -> None:
        selected = self.tree.selected_files()
        if not selected:
            return
        dialog = LoadDialog(len(selected), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._log(
            _tr(f"Loading files: {len(selected)}", f"Загрузка файлов: {len(selected)}")
        )
        self._run(load_job, selected, dialog.defaults(),
                  on_result=self._on_load_done)

    def _on_load_done(self, result) -> None:
        records, errors = result
        self.registry.extend(records)
        self.registry_panel.refresh()
        self._log(
            _tr(f"Loaded tables: {len(records)}, total: {len(self.registry)}",
                f"Загружено таблиц: {len(records)}, всего: {len(self.registry)}")
        )
        for error in errors:
            sheet = f" [{error.sheet}]" if error.sheet else ""
            self._log(
                _tr(f"NOT LOADED {error.path}{sheet}: {error.message}",
                    f"НЕ ЗАГРУЖЕН {error.path}{sheet}: {error.message}")
            )
        if errors:
            QMessageBox.warning(
                self, _tr("Load errors", "Ошибки загрузки"),
                _tr(f"{len(errors)} files were not loaded.\nDetails in the log.",
                    f"Не загружено файлов: {len(errors)}.\nПодробности в журнале."),
            )
        self.status_label.setText(
            _tr(f"Source tables: {len(self.registry)}, errors: {len(errors)}",
                f"Исходных таблиц: {len(self.registry)}, ошибок: {len(errors)}")
        )

    # ------------------------------------------------------------------
    def _cascade_records(self, records: list) -> list:
        """Selected records plus their derived stages."""
        chosen = {id(r) for r in records}
        result = list(records)
        for record in records:
            for child in self.registry.descendants(record):
                if id(child) not in chosen:
                    chosen.add(id(child))
                    result.append(child)
        return result

    def _remove_records(self, records: list) -> None:
        if not records:
            return
        doomed = self._cascade_records(records)
        extra = len(doomed) - len(records)
        if len(records) == 1:
            question = _tr(
                f"Remove {records[0].display_name} from the list?",
                f"Удалить {records[0].display_name} из списка?",
            )
        else:
            question = _tr(
                f"Remove the selected records, total {len(records)}?",
                f"Удалить выбранные записи, всего {len(records)}?",
            )
        if extra > 0:
            question += "\n" + _tr(
                f"Derived stages will be removed as well: {extra}.",
                f"Вместе с ними будут удалены производные стадии: {extra}.",
            )
        answer = QMessageBox.question(
            self, _tr("Remove from list", "Удалить из списка"), question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        stages = {r.stage for r in doomed}
        for record in doomed:
            self.registry.remove(record)
        for stage in stages:
            self.stats_store.invalidate(stage)
        for viewer in list(self.viewers):
            if viewer.record in doomed:
                viewer.close()
        self.registry_panel.refresh()
        self._log(
            _tr(f"Removed {len(records)} records, with derived {len(doomed)}. "
                f"Files on disk are untouched.",
                f"Удалено из списка: {len(records)} записей, с производными "
                f"{len(doomed)}. Файлы на диске не тронуты.")
        )
        self.status_label.setText(
            _tr(f"Tables in registry: {len(self.registry)}",
                f"Таблиц в реестре: {len(self.registry)}")
        )

    def _remove_from_menu(self) -> None:
        records = self.registry_panel.selected_records()
        if not records:
            QMessageBox.information(
                self, _tr("Remove from list", "Удалить из списка"),
                _tr("Select rows on the tables tab.",
                    "Выделите строки на вкладке таблиц."),
            )
            return
        self._remove_records(records)

    # ------------------------------------------------------------------
    def _clean_selected(self) -> None:
        record = self.registry_panel.current_record()
        if record is None:
            QMessageBox.information(
                self, _tr("View and clean", "Просмотр и очистка"),
                _tr("Select a row on the tables tab or double click it.",
                    "Выделите строку на вкладке таблиц или дважды кликните по ней."),
            )
            return
        self._on_record_activated(record)

    def _show_outlier_tab(self, report: pd.DataFrame, source: str) -> None:
        view = report.copy()
        if not view.empty and S.METHOD not in view.columns:
            view.insert(0, S.METHOD, source)
        self.outliers_panel.set_result(view)

    def _start_batch_outliers(self) -> None:
        n_f = len(self.registry.by_stage("F"))
        if n_f == 0:
            QMessageBox.information(
                self, _tr("Outliers", "Выбросы"),
                _tr("No source tables.", "Нет исходных таблиц."),
            )
            return
        dialog = BatchOutliersDialog(n_f, len(self.registry.by_stage("Fo")), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        method, threshold = dialog.values()
        self.edge_notes = []
        self._run(batch_outliers_job, self.registry, method, threshold,
                  dialog.keep_edges(), self.edge_notes,
                  on_result=self._on_batch_outliers_done)

    def _on_batch_outliers_done(self, result) -> None:
        created, report, replaced = result
        self.outlier_report = report
        self.registry_panel.refresh()
        self.reports_panel.set_result(report)
        self._show_outlier_tab(report, "global")
        self.stats_store.invalidate("Fo")
        total = int(report[S.REMOVED].sum()) if not report.empty else 0
        self._log(
            _tr(f"Global outliers: created Fo {len(created)}, removed cells "
                f"{total}, replaced {len(replaced)}",
                f"Выбросы глобально: создано Fo {len(created)}, удалено ячеек "
                f"{total}, заменено прежних {len(replaced)}")
        )
        for note in self.edge_notes:
            self._log(_tr("EDGE: " + note, "КРАЙ: " + note))
        if replaced:
            QMessageBox.warning(
                self, _tr("Results replaced", "Замена результатов"),
                _tr(f"Previous outlier-free results were replaced: {len(replaced)}.",
                    f"Прежние результаты стадии без выбросов заменены: {len(replaced)}."),
            )
        self.tabs.setCurrentWidget(self.outliers_panel)
        self.status_label.setText(
            _tr(f"Outlier-free tables: {len(created)}",
                f"Без выбросов: {len(created)} таблиц")
        )

    def _start_batch_spline(self) -> None:
        sources = [
            r for r in self.registry.by_stage("F")
            if r.df is not None and not r.df.empty
        ]
        if not sources:
            QMessageBox.information(
                self, _tr("Spline", "Сплайн"),
                _tr("No source tables.", "Нет исходных таблиц."),
            )
            return
        dialog = BatchSplineDialog(sources, len(self.registry.by_stage("Fo")), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        per_file, params = dialog.values()
        self.export_fits = dialog.want_fits()
        self._run(batch_spline_job, self.registry, per_file, params,
                  dialog.passes_count(), dialog.keep_edges(),
                  on_result=self._on_batch_spline_done)

    def _on_batch_spline_done(self, result) -> None:
        created, report, replaced, warnings, fits = result
        self.outlier_report = report
        self.spline_fits = fits
        self.registry_panel.refresh()
        self.reports_panel.set_result(report)
        self._show_outlier_tab(report, "spline")
        self.residual_report = self._build_residual_report(fits)
        self.residuals_panel.set_result(self.residual_report)
        self.stats_store.invalidate("Fo")
        total = int(report[S.OUTLIERS].sum()) if not report.empty else 0
        self._log(
            _tr(f"Spline outliers: created Fo {len(created)}, flagged cells "
                f"{total}, fit tables {len(fits)}, replaced {len(replaced)}",
                f"Выбросы сплайном: создано Fo {len(created)}, отмечено ячеек "
                f"{total}, таблиц аппроксимации {len(fits)}, заменено прежних "
                f"{len(replaced)}")
        )
        if not self.residual_report.empty:
            self._log(
                _tr(f"Residual statistics: {len(self.residual_report)} columns "
                    f"on the residuals tab",
                    f"Статистика остатков: {len(self.residual_report)} колонок "
                    f"на вкладке остатки")
            )
        for warning in warnings:
            self._log("SPLINE: " + warning)
        if replaced or warnings:
            QMessageBox.warning(
                self, _tr("Spline results", "Результаты сплайна"),
                _tr(f"Replaced results: {len(replaced)}.\nWarnings: {len(warnings)}."
                    "\nDetails in the log.",
                    f"Заменено прежних результатов: {len(replaced)}.\n"
                    f"Предупреждений: {len(warnings)}.\nПодробности в журнале."),
            )
        self.tabs.setCurrentWidget(self.outliers_panel)
        self.status_label.setText(
            _tr(f"Outlier-free tables: {len(created)}, fits: {len(fits)}",
                f"Без выбросов: {len(created)} таблиц, аппроксимаций: {len(fits)}")
        )

    @staticmethod
    def _build_residual_report(fits: dict) -> pd.DataFrame:
        parts = []
        for name, fit in fits.items():
            part = residual_stats(fit)
            if not part.empty:
                part.insert(0, S.SOURCE, name)
                parts.append(part)
        if not parts:
            return pd.DataFrame()
        return pd.concat(parts, ignore_index=True)

    def _start_batch_missing(self) -> None:
        n_f = len(self.registry.by_stage("F"))
        n_fo = len(self.registry.by_stage("Fo"))
        if n_f == 0 and n_fo == 0:
            QMessageBox.information(
                self, _tr("Gaps", "Пропуски"),
                _tr("No tables to process.", "Нет таблиц для обработки."),
            )
            return
        n_existing = len(self.registry.by_stage("Fm")) \
            + len(self.registry.by_stage("Fom"))
        dialog = BatchMissingDialog(n_f, n_fo, n_existing, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._run(batch_missing_job, self.registry, dialog.values(),
                  on_result=self._on_batch_missing_done)

    def _on_batch_missing_done(self, result) -> None:
        created, report, replaced = result
        self.missing_report = pd.concat(
            [self.missing_report, report], ignore_index=True
        ) if not self.missing_report.empty else report
        self.registry_panel.refresh()
        self.reports_panel.set_result(self.missing_report)
        self.stats_store.invalidate("Fm")
        self.stats_store.invalidate("Fom")
        filled = int(report[S.FILLED].sum()) if not report.empty else 0
        stage = created[0].stage_label if created else ""
        self._log(
            _tr(f"Batch gaps: created {len(created)} records of stage {stage}, "
                f"filled cells {filled}, replaced {len(replaced)}",
                f"Пропуски пакетно: создано {len(created)} записей стадии "
                f"{stage}, заполнено ячеек {filled}, заменено прежних "
                f"{len(replaced)}")
        )
        if replaced:
            QMessageBox.warning(
                self, _tr("Results replaced", "Замена результатов"),
                _tr(f"Previous results were replaced: {len(replaced)}.",
                    f"Прежние результаты заменены: {len(replaced)}."),
            )
        self.tabs.setCurrentWidget(self.reports_panel)
        self.status_label.setText(
            _tr(f"Gap processed tables: {len(created)}",
                f"Обработано пропусков: {len(created)} таблиц")
        )

    # ------------------------------------------------------------------
    def _current_stage(self) -> str:
        return self.stats_stage.currentData()

    def _require_stage(self, title: str) -> Registry | None:
        stage = self._current_stage()
        group = _stage_group(self.registry, stage)
        if len(group) == 0:
            QMessageBox.information(
                self, title,
                _tr(f"No tables in stage {i18n.stage_label(stage)}.",
                    f"Нет таблиц стадии {i18n.stage_label(stage)}."),
            )
            return None
        return group

    def _start_stats(self) -> None:
        stage = self._current_stage()
        group = self._require_stage(_tr("Statistics", "Статистика"))
        if group is None:
            return
        self._run(stats_job, group, stage,
                  on_result=lambda df: self._on_stats_done(stage, df))

    def _on_stats_done(self, stage, df) -> None:
        self.stats_store.put(stage, df)
        self.stats_panel.set_result(self.stats_store.combined())
        self.tabs.setCurrentWidget(self.stats_panel)
        self._log(
            _tr(f"Stage {i18n.stage_label(stage)} statistics: {len(df)} rows, "
                f"snapshot kept in the session",
                f"Статистика стадии {i18n.stage_label(stage)}: {len(df)} строк, "
                f"снимок сохранён в сессии")
        )
        self.status_label.setText(
            _tr(f"Snapshots: {len(self.stats_store.stages())}",
                f"Снимки статистик: {len(self.stats_store.stages())}")
        )

    def _start_missing(self) -> None:
        group = self._require_stage(_tr("Gaps", "Пропуски"))
        if group is None:
            return
        self._run(missing_job, group, on_result=self._on_missing_done)

    def _on_missing_done(self, df) -> None:
        self.missing_panel.set_result(df)
        self.tabs.setCurrentWidget(self.missing_panel)
        with_gaps = int((df[S.MISSING] > 0).sum()) if not df.empty else 0
        self._log(
            _tr(f"Gap diagnostics of stage {i18n.stage_label(self._current_stage())}: "
                f"columns with gaps {with_gaps}",
                f"Диагностика пропусков на стадии "
                f"{i18n.stage_label(self._current_stage())}: с пропусками "
                f"{with_gaps}")
        )
        self.status_label.setText(
            _tr(f"Gaps: {with_gaps} of {len(df)} columns",
                f"Пропуски: {with_gaps} колонок из {len(df)}")
        )

    def _start_outliers(self) -> None:
        group = self._require_stage(_tr("Outliers", "Выбросы"))
        if group is None:
            return
        dialog = OutliersDiagnoseDialog(
            i18n.stage_label(self._current_stage()), self
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        method, threshold = dialog.values()
        self._run(outliers_job, group, method, threshold,
                  on_result=lambda df: self._on_outliers_done(df, method, threshold))

    def _on_outliers_done(self, df, method, threshold) -> None:
        self.outliers_panel.set_result(df)
        self.tabs.setCurrentWidget(self.outliers_panel)
        total = int(df[S.OUTLIERS].sum()) if not df.empty else 0
        self._log(
            _tr(f"Outlier diagnostics of stage "
                f"{i18n.stage_label(self._current_stage())}: {total} cells in "
                f"{len(df)} columns, method {method}, threshold {threshold}. "
                f"Data unchanged.",
                f"Диагностика выбросов на стадии "
                f"{i18n.stage_label(self._current_stage())}: {total} ячеек в "
                f"{len(df)} колонках, метод {method}, порог {threshold}. "
                f"Данные не изменены.")
        )
        self.status_label.setText(
            _tr(f"Outliers found: {total} cells", f"Выбросов найдено: {total} ячеек")
        )

    def _start_compare(self) -> None:
        stage_a = self.compare_a.currentData()
        stage_b = self.compare_b.currentData()
        if stage_a == stage_b:
            QMessageBox.information(
                self, _tr("Comparison", "Сравнение"),
                _tr("Choose different stages.", "Выберите разные стадии."),
            )
            return
        self._run(compare_job, self.registry, self.stats_store,
                  stage_a, stage_b, on_result=self._on_compare_done)

    def _on_compare_done(self, result) -> None:
        comparison, excluded, warnings = result
        self.compare_panel.set_result(comparison)
        self.tabs.setCurrentWidget(self.compare_panel)
        for warning in warnings:
            self._log("COMPARE: " + warning)
        self._log(
            _tr(f"Comparison: {len(comparison)} rows, excluded columns "
                f"{len(excluded)}, warnings {len(warnings)}",
                f"Сравнение: {len(comparison)} строк, исключено колонок "
                f"{len(excluded)}, предупреждений {len(warnings)}")
        )
        if not excluded.empty:
            self._log("Excluded columns:\n" + excluded.to_string(index=False))
        self.status_label.setText(
            _tr(f"Comparison: {len(comparison)} rows",
                f"Сравнение: {len(comparison)} строк")
        )

    # ------------------------------------------------------------------
    def _pick_out_dir(self) -> Path | None:
        folder = QFileDialog.getExistingDirectory(
            self, _tr("Output catalog", "Каталог вывода")
        )
        return Path(folder) if folder else None

    def _export_group(self, records, stage_dir: Path) -> pd.DataFrame:
        rows = []
        for record in records:
            if record.df is None:
                continue
            sep, decimal = self.style.data_separators(record)
            target = stage_dir / record.flat_name(self.root)
            remaining = int(record.df.isna().sum().sum())
            try:
                self.style.write_csv(record.df, target, record=record)
                status = "written"
                if remaining > 0:
                    status = f"written, remaining gaps: {remaining}"
            except OSError as exc:
                status = f"ERROR: {exc}"
            rows.append({
                "source_path": str(record.source_path),
                "sheet": record.sheet or "",
                "output_file": str(target),
                S.ROWS: record.n_rows,
                S.COLS: record.n_cols,
                S.SEP: sep,
                S.DECIMAL: decimal,
                S.ENCODING: self.style.encoding,
                S.LEFT: remaining,
                "transposed": "yes" if record.transposed else "no",
                "status": status,
            })
        return pd.DataFrame(rows)

    def _export_fits(self, records, out_dir: Path) -> int:
        if not self.export_fits or not self.spline_fits:
            return 0
        fits_dir = out_dir / "spline"
        written = 0
        for record in records:
            fit = self.spline_fits.get(record.full_name)
            if fit is None or fit.empty:
                continue
            try:
                self.style.write_csv(
                    fit, fits_dir / record.flat_name(self.root, "_spline.csv")
                )
                residuals = residual_stats(fit)
                if not residuals.empty:
                    residuals.insert(0, S.SOURCE, record.full_name)
                    self.style.write_csv(
                        residuals,
                        fits_dir / record.flat_name(self.root, "_residuals.csv"),
                    )
                written += 1
            except OSError as exc:
                self._log(f"FIT NOT WRITTEN {record.full_name}: {exc}")
        return written

    def _save_record(self, record) -> None:
        if self.root is None:
            return
        out_dir = self._pick_out_dir()
        if out_dir is None:
            return
        stage_dir = out_dir / record.stage
        self._export_group([record], stage_dir)
        self.style.write_csv(
            describe_record(record),
            stage_dir / record.flat_name(self.root, "_stats.csv"),
        )
        fits = self._export_fits([record], out_dir)
        self._log(
            _tr(f"Saved {record.display_name} of stage {record.stage} to "
                f"{stage_dir}, statistics next to it",
                f"Сохранена запись {record.display_name} стадии "
                f"{record.stage_label} в {stage_dir}, статистика рядом")
            + (", " + _tr("fit in spline", ", аппроксимация в spline") if fits else "")
        )
        self.status_label.setText(
            _tr(f"Record saved to {stage_dir}", f"Запись сохранена в {stage_dir}")
        )

    def _save_stage(self) -> None:
        stage = self._current_stage()
        records = self.registry.by_stage(stage)
        if not records:
            QMessageBox.information(
                self, _tr("Save stage", "Сохранить стадию"),
                _tr("The stage is empty.", "Стадия пуста."),
            )
            return
        if self.root is None:
            return
        out_dir = self._pick_out_dir()
        if out_dir is None:
            return
        self._export_group(records, out_dir / stage)
        snap = self.stats_store.get(stage)
        if snap is None:
            snap = describe_group(self.registry, stage)
            self.stats_store.put(stage, snap)
        self.style.write_csv(snap, out_dir / "stats" / f"stats_{stage}.csv")
        fits = self._export_fits(records, out_dir)
        self._log(
            _tr(f"Stage {i18n.stage_label(stage)} saved: {len(records)} files "
                f"to {out_dir / stage}, statistics to stats",
                f"Стадия {i18n.stage_label(stage)} сохранена: {len(records)} "
                f"файлов в {out_dir / stage}, статистика в stats")
            + (f", {fits} fit files" if fits else "")
        )
        self.status_label.setText(
            _tr(f"Stage saved to {out_dir}", f"Стадия сохранена в {out_dir}")
        )

    def _save_all(self) -> None:
        if len(self.registry) == 0:
            QMessageBox.information(
                self, _tr("Save everything", "Сохранить всё"),
                _tr("The registry is empty.", "Реестр пуст."),
            )
            return
        if self.root is None:
            return
        out_dir = self._pick_out_dir()
        if out_dir is None:
            return
        manifests = []
        for stage in i18n.STAGE_CODES:
            records = self.registry.by_stage(stage)
            if not records:
                continue
            part = self._export_group(records, out_dir / stage)
            if not part.empty:
                part.insert(0, S.STAGE, stage)
                manifests.append(part)
        for stage in i18n.STAGE_CODES:
            if self.registry.by_stage(stage) and self.stats_store.get(stage) is None:
                self.stats_store.put(stage, describe_group(self.registry, stage))
        combined = self.stats_store.combined()
        if not combined.empty:
            self.style.write_csv(combined, out_dir / "stats" / "stats_all.csv")
        fits = self._export_fits(self.registry.by_stage("F"), out_dir)
        if self.residual_report.empty and self.spline_fits:
            self.residual_report = self._build_residual_report(self.spline_fits)
            self.residuals_panel.set_result(self.residual_report)
        reports_dir = out_dir / "reports"
        for name, frame in (("outliers_report", self.outlier_report),
                            ("missing_report", self.missing_report),
                            ("residual_stats", self.residual_report),
                            ("comparison", self.compare_panel.result())):
            if not frame.empty:
                self.style.write_csv(frame, reports_dir / f"{name}.csv")
        if manifests:
            manifest = pd.concat(manifests, ignore_index=True)
            self.style.write_csv(manifest, reports_dir / "manifest.csv")
        self._log(
            _tr(f"Everything saved to {out_dir}, style {self.style.mode}",
                f"Сохранено всё в {out_dir}, стиль {self.style.mode}")
            + (f", {fits} fit files" if fits else "")
        )
        self.status_label.setText(
            _tr(f"Everything saved to {out_dir}", f"Всё сохранено в {out_dir}")
        )

    # ------------------------------------------------------------------
    def _on_record_activated(self, record) -> None:
        viewer = ViewerWindow(record, self)
        viewer.recordChanged.connect(self._on_record_changed)
        viewer.cleanedReady.connect(self._on_cleaned_ready)
        viewer.destroyed.connect(lambda *_: self._forget_viewer(viewer))
        self.viewers.append(viewer)
        viewer.show()
        self._log(
            _tr(f"Opened {record.display_name}, stage {record.stage}",
                f"Открыт просмотр {record.display_name} стадии "
                f"{record.stage_label}")
        )

    def _on_cleaned_ready(self, cleaned) -> None:
        sender = self.sender()
        parent = sender.record if sender is not None else None
        if parent is not None and cleaned.parent is None:
            cleaned.parent = parent
            cleaned.stage = "Fo" if parent.stage == "F" else "Fom"
            cleaned.update_passport()
        old = self.registry.replace_or_add(cleaned)
        self.registry_panel.refresh()
        self.stats_store.invalidate(cleaned.stage)
        self._log(
            _tr(f"Saved {cleaned.display_name}, stage {cleaned.stage}",
                f"Сохранена таблица {cleaned.display_name} стадии "
                f"{cleaned.stage_label}")
        )
        if old is not None:
            QMessageBox.warning(
                self, _tr("Result replaced", "Замена результата"),
                _tr("The previous result of this stage for the file was replaced.",
                    "Прежний результат этой стадии для данного файла заменен."),
            )

    def _open_by_name(self, full_name: str) -> None:
        for record in self.registry:
            if record.full_name == full_name or record.display_name == full_name:
                self._on_record_activated(record)
                return
        self._log(_tr(f"Source not found: {full_name}",
                      f"Источник не найден: {full_name}"))

    def _forget_viewer(self, viewer) -> None:
        self.viewers = [v for v in self.viewers if v is not viewer]

    def _on_record_changed(self, record) -> None:
        self.registry_panel.refresh()
        self.stats_store.invalidate(record.stage)
        self._log(
            _tr(f"Record {record.display_name} updated: {record.n_rows} rows "
                f"x {record.n_cols} columns",
                f"Запись {record.display_name} обновлена: {record.n_rows} строк "
                f"x {record.n_cols} колонок")
        )
