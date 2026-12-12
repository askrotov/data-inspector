# Data Inspector

[![CI](https://github.com/askrotov/data-inspector/actions/workflows/ci.yml/badge.svg)](https://github.com/askrotov/data-inspector/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A desktop tool for inspecting a directory tree of tabular data files, loading the selected files into pandas, analyzing and cleaning them, and comparing statistics across processing stages. Built on PySide6-Essentials, pandas, numpy, scipy and matplotlib. The Qt dependency is the slim Essentials package, so the installed environment stays around a tenth of the full Qt bundle, no WebEngine or other addons. There is also a headless mode for scripts and cron jobs.

Visual tour with screenshots: docs/PRESENTATION.md

Russian interface and documentation: [README_ru.md](README_ru.md).

## Why

Raw measurement exports usually arrive as a pile of csv, txt and xlsx files spread over nested directories, with mixed encodings, semicolon or comma separators, a decimal comma, service lines before the header, gaps and spikes. Inspecting them one by one is slow and error-prone. Data Inspector walks the tree, marks the files that look like tables, loads the selected ones as DataFrames, and runs a documented cleaning pipeline where every stage keeps its own statistics snapshot, so you can see exactly what cleaning changed.

## Features

- recursive directory scan with a flag marking files that look like tabular data, based on a 64 KB sample
- tree view with tri-state checkboxes, selecting a folder selects everything inside
- automatic detection of encoding, column separator and decimal separator, with manual override
- csv, txt and xlsx input, every non-empty sheet becomes a separate table
- virtual table view, a million-row table opens without copying cells into widgets
- matplotlib plot tab in the view window: chosen X and Y columns, red outlier crosses, blue circles on filled cells, orange ticks on gaps, the spline fit line, PNG export
- manual mark editing: with the edit mode switched on, a click on a plot point adds or removes its outlier flag
- transposition that moves the first column into the header, without mutating the source
- per column statistics: count, mean, std, min, max, median, q25, q75, skew, kurtosis; for categorical columns count, unique, top, freq
- gap diagnostics with the length of the longest continuous run of empty cells
- outlier detection by IQR, robust MAD and z-score, each with its own threshold
- outlier detection by spline residuals, which finds anomalies inside a trend that global methods miss
- red highlighting of flagged cells before deletion, deletion replaces the cell with NaN and never drops a row
- batch runs keep the first and the last valid point of a column by default, the rule is switchable in the dialogs and with `--no-keep-edges`
- gap filling by eight methods with a direction and a run limit
- batch processing of the whole selected group with one scenario
- large result tables open in modal dialogs with CSV export
- statistics comparison across stages, snapshots are recomputed automatically
- export of data, statistics, spline fits and reports with a configurable separator style
- interface in English and Russian, switchable at runtime or with `--lang`
- headless pipeline mode without any GUI
- launcher scripts for Windows, install.bat and run.bat

## Installation

The project uses [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/askrotov/data-inspector.git
cd data-inspector
uv venv
uv sync --extra dev
```

Without uv:

```bash
python -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
```

Every package directory needs an empty `__init__.py`, otherwise the imports do not resolve.

### Windows

Two batch files sit in the project root: install.bat and run.bat. Double-click install.bat on any machine, even one without Python at all. The script works in four tiers: it uses uv when uv is on PATH, then a uv installed by an earlier run under the user profile, then a system Python through venv and pip, and on a clean machine it downloads uv itself with the official PowerShell installer and lets uv fetch a standalone CPython 3.12, all without administrator rights. The install needs an internet connection, for a fully offline machine keep the manual route through python.org. The script finishes with an import check of pandas, numpy, scipy, PySide6, matplotlib and chardet. Double-click run.bat to open the interface, arguments pass through, so run.bat --lang ru starts the Russian interface. If the console script is not registered, the batch falls back to python main.py.

## Usage

```bash
uv run data-inspector            # English interface
uv run data-inspector --lang ru  # Russian interface
uv run python main.py            # the same without installation
```

Typical session: open a catalog, tick the files or folders, load them with the detected or overridden read parameters, run stage statistics, clean outliers globally or by spline, compare the stages, handle the gaps, save everything to disk.

Headless mode runs the same pipeline from a script:

```bash
uv run data-inspector-cli --demo data
uv run data-inspector-cli data out
uv run data-inspector-cli data out --spline --axis timestamp --passes 2 --fill median
uv run data-inspector-cli data out --lang ru
```

## Pipeline stages

Every record stores its stage and a link to its parent, so lineage does not depend on file names.

| Code | Meaning |
|---|---|
| F | source, as read |
| Fo | outlier-free |
| Fm | gap-free, imputed straight from F, outliers kept |
| Fom | outlier-free and gap-free |

The Fm branch exists on purpose: it lets you compare the effect of the order of operations. Reprocessing the same file into the same stage replaces the previous result and warns you.

## Outlier detection

Global methods look at the distribution of the whole column: IQR with a default threshold of 1.5, MAD with 3.5, z-score with 3.0. Columns with fewer than four points or zero spread are left alone.

The spline method fits a smoothing spline to each selected column along a user-chosen axis column, computes residuals and applies a symmetric criterion to their distribution. It catches anomalies inside a growing series that global criteria miss. Smoothing is either a relative coefficient, where s equals the coefficient times the number of points times the variance, or an absolute s as in scipy. Duplicate axis values are averaged, at least eight points are required, gaps are bypassed during the fit without touching the data, and flags near the edges of the series are counted separately because they are less reliable. Each pass rebuilds the spline without the points flagged before, and you decide whether to run again or move on.

Batch cleaning protects the edges. The first and the last valid point of a column are never deleted by a batch run or by the CLI, because a series that starts far from the rest, like the first mass of a sample that gains moisture, is a real reading rather than an error. The protection is a checkbox in both batch dialogs and the `--keep-edges` flag, on by default, and the report counts match what was actually deleted. In the view window the marks stay under manual control: switch on the edit mode and click a point on the plot to add or remove its flag.

## Interface

Menus: File, Analysis, Processing, Service. The bottom bar holds the stage selector, stage statistics and comparison. Tabs: Tables, Statistics, Gaps, Outliers, Residuals, Comparison, Reports. The view window has two tabs, Tables and Plot.

| Shortcut | Action |
|---|---|
| Ctrl+O | Open catalog |
| Ctrl+L | Load selected |
| Shift+Del | Remove selected from the list |
| Ctrl+S | Save stage |
| Ctrl+Shift+S | Save everything |
| F4 | View and clean |
| F5 | Stage statistics |
| F6 | Gap diagnostics |
| F7 | Outlier diagnostics |
| F8 | Compare stages |
| Shift+F4 | Outliers, global |
| Shift+F5 | Outliers, spline |
| Shift+F6 | Gaps, batch |
| Ctrl+, | Output style |
| Esc | Cancel task |

Removing records from the list is cascading: deleting a source record also drops its derived stages. Files on disk are never touched.

## Output style

One choice for the whole export, remembered between runs in `.data_inspector.json` in your home directory, on Windows that is `%USERPROFILE%`.

| Key | Effect |
|---|---|
| inherit | data files keep the separators of the source file, reports use semicolon and decimal comma |
| regional | every output file uses `;` and a decimal comma |
| dot | every output file uses `,` and a decimal point |

Spaces and tabs never appear in the output. A comma separator combined with a decimal comma is impossible, in that case the decimal sign becomes a point. The default encoding is `utf-8-sig`, that is UTF-8 with a BOM, which lets Excel open Cyrillic text without an import wizard; older tools may show the BOM as stray characters in the first cell, choose `utf-8` or `cp1251` for them.

## Export layout

```
out/
├── F/  Fo/  Fm/  Fom/     data files per stage
├── stats/                 snapshots and stats_all.csv
├── spline/                file_spline.csv, file_residuals.csv
└── reports/               manifest, outliers_report, missing_report,
                           residual_stats, comparison
```

`file_spline.csv` holds the axis, then for every processed column the experiment, the fit, the residual and a 0/1 flag, plus a final total mask. Default naming is flat, the relative path with directory separators replaced by underscores; mirroring the source tree is available as an option.

## Windows specifics

- Nothing to install by hand: install.bat bootstraps uv and a standalone Python on a clean machine. The python.org route with Add python.exe to PATH stays as the offline fallback, and the Microsoft Store build works too, the batch files find it through the py alias.
- Excel keeps an opened csv locked. Close the file before saving the same stage again, otherwise the export reports a permission error and the log line starts with ERROR.
- Windows file names are case-insensitive, so two source files named Data.csv and data.csv in one folder collide under the flat export naming. Use the mirror layout or rename one of them.
- Paths longer than 260 characters fail on a default Windows install. Enable the Win32LongPath policy or keep the data root near the drive letter.
- Cyrillic folder names and spaces in paths work everywhere, including the catalog tree and the export names.
- Antivirus scanning makes the first pass over a large tree slower. The sniffer reads only 64 KB per file, so the cost is one-time per directory.
- The launcher scripts set PYTHONUTF8 and PYTHONIOENCODING, so the console log prints Cyrillic text instead of question marks on the default cp866 code page.
- High DPI scaling is handled by Qt. Blurry widget fonts on a 4k panel usually come from the Windows compatibility setting for the app rather than from the code.

## Related tools

Several established projects cover parts of this workflow, none of them covers the whole path from scanning a directory tree to comparing statistics between cleaning stages.

| Tool | Strengths | Outside its scope here |
|---|---|---|
| [OpenRefine](https://openrefine.org) | interactive column transformations, reconciliation, clustering | no directory scan, no stage lineage, no statistics comparison |
| [VisiData](https://www.visidata.org) | fast terminal browsing and filtering of large tables | no batch cleaning scenario, no per stage snapshots |
| [YData Profiling](https://github.com/data-centric-ai-community/fg-data-profiling) | rich HTML profiles with missing value and distribution reports | one-shot report, not interactive, no cleaning |
| [sweetviz](https://github.com/fbdesignpro/sweetviz) | comparing two data sets, target analysis | comparison only, no tree scan, no GUI cleaning |
| [PyOD](https://github.com/yzhao062/pyod) | many outlier algorithms for scripts | a library, no file workflow, no highlighting |
| [tsod](https://github.com/DHI/tsod) | outlier detection in time series via smoothing | a library, no GUI, no lineage |
| [pandasgui](https://github.com/adamerose/pandasgui) | desktop viewer and editor for a DataFrame | single frame, no catalog scan, no stages |
| [datacleaner](https://github.com/rhiever/datacleaner) | simple GUI cleanup of one csv file | no batch mode, no statistics comparison |
| [Orange](https://orangedatamining.com/), [KNIME](https://www.knime.com) | visual machine learning pipelines | heavyweight, aimed at modeling rather than quick inspection |

The value of this project is the combination rather than any single feature: the tree scan with automatic data marking, the stage model with lineage, spline residual detection with cell highlighting, and automatic statistics comparison between stages, all reachable from a desktop window or from one command line without a display.

The closest overlap is with YData Profiling and sweetviz, both worth using for reporting. Export into their formats is on the roadmap.

Projects evolve, so check the upstream documentation before drawing conclusions from this table.

## Development

```bash
uv run pytest        # 126 tests over the core, no display needed
uv run ruff check .
```

The core package never imports PySide6, so all logic is testable and reusable from scripts. Machine names of the internal report columns live in `core/schema.py`, human-readable captions in `i18n.py` and `texts.py`; widgets store machine keys as item data, so switching the language cannot change what the core receives.

Two guided verification tasks live in `docs/tasks/`: `gaps.md` with
`data/gaps_check.csv` and `outliers.md` with `data/outliers_check.csv`, each with a
table of expected numbers per step. English versions are `gaps_en.md` and
`outliers_en.md`. The `.pytest_cache` directory is generated by pytest and
must stay out of version control.

## Limitations

- stage comparison is table based, the plot shows one stage at a time
- symmetric tail thresholds only
- legacy binary xls files are not supported
- all loaded tables live in memory, export and clear the list in parts for very large volumes
- cancellation is checked between files, so one large file finishes before the task stops
- in the CLI the spline axis is one column name for all files, in the GUI it is per file

## License

MIT, see [LICENSE](LICENSE). PySide6 is LGPL, install it as a normal package dependency rather than bundling it into a single binary, so that users can replace the Qt library.
