# Data Inspector, visual tour

Screenshots of the real interface, captured headless by `make_shots.py` from the demo catalog. Regenerate them with:

```bash
uv run python make_shots.py --ru
```

Data Inspector inspects a catalog of tabular files, loads the selected ones into pandas, cleans them through four documented stages and compares the statistics before and after. Desktop GUI on PySide6 and Matplotlib, plus a headless CLI for scripts. Python 3.11 to 3.14, MIT license.

---

## 1. A pile of files is not a data set yet

Raw measurement exports arrive spread over nested folders, with mixed encodings, both separators in the same batch and service lines before the header. The tool walks the tree, marks what looks like data, and keeps a statistics snapshot for every cleaning stage, so you can see exactly what cleaning changed.

| Capability | What it means here |
|---|---|
| Scan | recursive walk, 64 KB sample per file, encoding and separator detection |
| Load | csv, txt and xlsx, one record per non-empty sheet, virtual table view |
| Analyze | column statistics, gap runs, outlier counts |
| Clean | IQR, MAD, z-score and spline residuals, eight fill methods |
| Prove | statistics compared between stages, reports exported |
| Automate | the same pipeline from one command line, no display |

---

## 2. The window

Empty window at startup: menus on top, tree and tabs in the middle, the stage bar at the bottom, the log dock below it.

![Main window at startup](img/01_main_empty.png)

A narrow vertical rail on the left duplicates the main menu commands as icons, so every action is one click away. The icons share the same QAction objects as the menus, which keeps shortcuts, tooltips and enabled states in sync for free.

![Icon rail](img/02_rail.png)

### Step 1, scan the catalog

The Data column answers yes, no or a question mark while marking is in progress. Hover a mark to read the reason: column count, detected separator, binary content, too few lines.

![Directory tree with data marks](img/03_main_tree.png)

### Step 2, load

Four parameters, each with an auto option. Encoding is detected with chardet, the separator is picked by column-count stability, the decimal sign is inferred from the content, leading service lines can be skipped.

| Load dialog | Output style |
|---|---|
| ![Load dialog](img/11_dialog_load.png) | ![Output style dialog](img/16_dialog_style.png) |

### Step 3, the registry

Every record stores its stage and a link to its parent, so lineage does not depend on file names.

![Registry of loaded records](img/04_main_tables.png)

---

## 3. Analysis

All of this is read-only until you ask for a change.

### Stage statistics, F5

One row per column. Numeric columns give count, mean, std, min, max, median, q25, q75, skew and kurtosis; categorical columns give count, unique, top and freq.

![Column statistics](img/05_tab_stats.png)

### Gap diagnostics, F6

Consecutive empty cells count as one run. The longest run tells you where linear filling would invent a trend that never existed.

![Gap diagnostics](img/06_tab_gaps.png)

### Outlier diagnostics, F7

Three methods with their own sane defaults: IQR at 1.5, MAD at 3.5, z-score at 3.0. A threshold of 1.5 for z-score would cut roughly 13 percent of normal data, which is why thresholds must not be mixed between methods. The summary changes nothing.

![Outlier diagnostics](img/07_tab_outliers.png)

### Compare stages, F8

Only columns present in both stages are compared, per metric you get before, after, delta and relative change. A correct cleanup shrinks std, skew and kurtosis; a grown kurtosis means the threshold was too soft.

![Stage comparison](img/08_tab_compare.png)

### Reports and log

| Report rows per file | Run log with errors and saved edge points |
|---|---|
| ![Reports tab](img/09_tab_reports.png) | ![Log dock](img/10_main_log.png) |

---

## 4. Cleaning

Mark first, look at the red cells, delete second. Deletion replaces cells with NaN and never drops a row.

| Working copy in the viewer | Outliers highlighted in red |
|---|---|
| ![Viewer table](img/17_viewer_table.png) | ![Marked outliers](img/18_viewer_marked.png) |

### The plot tab

Four kinds of marks on one chart: ordinary measurements as dots, flagged outliers as red crosses, filled cells as blue circles, missing values as orange ticks along the bottom edge, so a gap is visible as a place with no point.

![Plot with marked outliers](img/19_plot_marked.png)

![Viewer with the plot tab open](img/20_viewer_plot.png)

### Spline residuals

Global methods look at the whole distribution and miss a spike hidden inside a growing series. The spline fit gives residuals, a symmetric criterion flags their tails, and each pass rebuilds the fit without the flagged points. Edge flags are counted apart, because the ends of a series are less reliable.

![Spline fit with residuals](img/22_plot_spline.png)

![Spline run inside the viewer](img/23_viewer_spline.png)

### Manual control

With edit mode switched on, a click on a point toggles its outlier flag. This is how you rescue a legitimate first reading that a criterion flagged, without touching the rest of the series. After the first manual edit the mask counts as mixed and survives a threshold change.

![Edit marks by click](img/21_viewer_edit_mode.png)

### Gap filling

Mean, median, mode, constant, forward and backward fill, linear and spline interpolation. A fully empty column is reported as unfilled instead of being filled by magic. The run limit stops one point from stretching across a thousand empty rows.

![Filled cells as blue circles](img/26_plot_filled.png)

![Viewer after filling](img/27_viewer_filled.png)

### Result tables open in dialogs

Large passive tables were moved out of the side panel into modal dialogs with CSV export.

| Outlier summary per column | Residual statistics per column |
|---|---|
| ![Summary dialog](img/24_dialog_summary.png) | ![Residuals dialog](img/25_dialog_residuals.png) |

---

## 5. Batch mode and the edge rule

One scenario for the whole selected group.

| Outliers, global | Outliers, spline | Gaps, batch |
|---|---|---|
| ![Batch outliers dialog](img/12_dialog_outliers_batch.png) | ![Batch spline dialog](img/13_dialog_spline_batch.png) | ![Batch gaps dialog](img/14_dialog_gaps_batch.png) |

### Keep the first and the last valid point

The first reading of a sample that gains moisture sits far from the rest and a criterion flags it, yet it is a real measurement. Batch runs and the CLI therefore protect the first and the last valid position of every column. The rule is a checkbox in both batch dialogs, on by default, and `--keep-edges` or `--no-keep-edges` in the CLI. The report counts only what was actually deleted, the log lists every saved point, and the stage comparison shows the surviving extreme.

![Diagnostics preview keeps the raw method result](img/15_dialog_diagnose.png)

---

## 6. Two languages at runtime

English is the default, Russian is one click away from the Service menu or the rail, or the flag `--lang ru`. No restart, every panel retranslates itself.

![Russian interface](img/28_main_ru.png)

---

## 7. Try it in three commands

```bash
git clone https://github.com/askrotov/data-inspector.git
cd data-inspector
uv venv && uv sync --extra dev
uv run data-inspector --lang ru
```

Windows users run `install.bat` once, then start the program with `run.bat`.

Headless mode runs the same pipeline without a display:

```bash
uv run data-inspector-cli data out --spline --fill median
```

126 core tests, ruff clean, CI on Python 3.11 to 3.14. Full walkthrough in [USAGE.md](../USAGE.md), feature list in [README.md](../README.md).
