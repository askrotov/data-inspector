# User guide

Step-by-step walkthrough of a full session. The interface is available in English and Russian, switch with `--lang` or the Service menu.

## Setup

```bash
uv venv
uv sync --extra dev
uv run data-inspector
```

Sanity check of the code layout:

```bash
python -c "import conftest; print(len(conftest.COL))"   # 39
python -c "from ui.viewer import ViewerWindow; print(hasattr(ViewerWindow, 'cleanedReady'))"   # True
uv run pytest -q        # 126 passed
```

### Setup on Windows

Double-click install.bat in the project root, even on a machine without Python. The script takes uv when it is installed, otherwise a system Python through venv and pip, and on a clean machine it downloads uv with the official PowerShell installer and lets uv fetch a standalone CPython 3.12, no administrator rights needed. The only requirement is an internet connection, offline machines fall back to a manual Python 3.11 or newer from python.org with Add python.exe to PATH ticked. The script ends with an import check of the six dependencies. Start the program by double-clicking run.bat, or from cmd with arguments:

```bat
run.bat
run.bat --lang ru
.venv\Scripts\data-inspector-cli.exe data out --fill mean
```

`run.bat` sets PYTHONUTF8 and PYTHONIOENCODING, so Cyrillic text in the log and in the CLI output prints correctly on the default cp866 console code page. Everything below in this guide is identical on Windows, only the path separator in examples differs.

## Step 1. Choose the catalog

File, Open catalog, Ctrl+O. Pick the root, for example `data`. The program walks every nested directory and puts a value into the Data column of each file: yes, no, or a question mark while marking is in progress. Hover the mark to see the reason: column count, detected separator, binary content, too few lines. Marking reads only the first 64 KB, so tens of thousands of files take seconds.

Service directories such as `.git` and `__pycache__` and hidden files are skipped.

## Step 2. Select files

Tick files with checkboxes. Ticking a folder selects everything inside, unticking clears it. A folder with a partial selection shows an indeterminate checkbox. The counter above the tree shows the number of selected files.

The search field filters the tree by name. The filter applies 300 ms after the last keystroke, so typing does not rebuild the tree on every character.

## Step 3. Load

File, Load selected, Ctrl+L. Four parameters in the dialog.

- Encoding. `auto` detects it from a sample with chardet. Manual options: utf-8, utf-8-sig, cp1251
- Column separator. `auto` picks the separator by column-count stability, candidates are `;`, `,`, tab and space alignment
- Decimal separator. `auto` decides between comma and point from the content
- Skip lines. Number of leading lines dropped before the header, default 0

The header is always a single row, multi-row headers are not supported. If you pick `,` as the separator and a comma as the decimal sign, the decimal sign switches to a point, otherwise numbers would split into two columns.

Loading runs in a background thread with progress and cancellation. Every non-empty xlsx sheet becomes a separate record named `file.xlsx [sheet]`. Failed files are listed in the log with the error text, and a summary dialog appears if there were failures.

Records appear on the Tables tab with the stage `source`.

## Step 4. View a table

Double-click a row to open the view and clean window. The window has two tabs: Tables and Plot. Tables over 5000 rows get a top slice of 1000 rows automatically, the header shows `Showing 1000 of 250000 rows`. Untick the slice to browse the whole table virtually, or change the slice size.

Transpose rotates the working copy together with the first column: the old header becomes the first column, the old first column becomes the header, the corner cell is kept.

```
i\a,aaa,bbb,ccc      a\i,i1,i2,i3
i1,11,12,13   ->     aaa,11,21,31
i2,21,22,23         bbb,12,22,32
i3,31,32,33         ccc,13,23,33
```

Column types are re-inferred after the rotation. The button becomes `Restore orientation`, pressing it again returns the original shape. Nothing changes in the registry until you press `Apply to record`.

## Step 5. The plot tab

The Plot tab draws one numeric column of the working copy with matplotlib. Choose the Y column and the X column, or `Position` to plot against row numbers. The drawing shows:

- ordinary points as dots
- flagged outliers as red crosses
- cells filled by the gap command as blue circles
- missing cells as orange ticks along the bottom edge, so a gap is visible as a place with no point
- the spline line in green when a spline run has just been made for that column

`Save plot` writes a PNG file. The plot follows the table: marking, deleting, filling, transposing and resetting all redraw it.

With `Edit marks by click` switched on, a click on a point toggles its outlier flag: an unflagged point becomes marked, a red cross loses its mark. The status line names the column, the row and the total number of marks. This is how you rescue a legitimate first reading that a criterion flagged, without touching the rest of the series. After the first manual edit the mask counts as mixed, and changing the method or the threshold no longer drops it. `Clear marks` removes everything, manual marks included.

## Step 6. Statistics

Analysis, Stage statistics, F5. The stage comes from the selector on the bottom bar. One row per column.

- numeric columns: count, mean, std, min, max, median, q25, q75, skew, kurtosis
- categorical columns: count, unique, top, freq

Skew describes asymmetry, kurtosis describes tail weight. Both are zero for a normal distribution, a large positive kurtosis means heavy tails, that is probable outliers.

The snapshot lives in the session, a repeated calculation replaces it. Double-click a row to open that table.

## Step 7. Gap diagnostics

Analysis, Gap diagnostics, F6, for the selected stage. Per column: number and share of empty cells, number of gaps, length of the longest continuous gap. An empty cell is NaN and a blank string after trimming, not only NaN.

A long gap means the series was interrupted for a while, and linear filling across such a run may be wrong.

## Step 8. Outlier diagnostics

Analysis, Outlier diagnostics, F7. Choose method and threshold, the program computes a per column summary and changes nothing. The result goes to the Outliers tab.

Methods: IQR with threshold 1.5, MAD with 3.5, z-score with 3.0. A threshold of 1.5 for z-score would cut roughly 13 percent of normal data, which is why each method has its own sane default and thresholds must not be mixed.

## Step 9. Clean outliers

Batch mode, one method and threshold for the whole group.

- Processing, Outliers global, Shift+F4. Every numeric column of every source file, flagged cells become NaN, results appear on the outlier-free stage
- Processing, Outliers spline, Shift+F5. Shared smoothing and criterion settings plus a per file table where you choose the axis column and the columns. The button in a row shows `columns 5 of 12`, clicking it opens a checkbox list

Both dialogs carry a `Keep edge points` checkbox, on by default. The first and the last valid point of a column are then never deleted, because a series that starts far from the rest, like the first mass of a sample that gains moisture, is a real reading. The report counts match what was actually deleted, and the log lists the saved points per file.

Single-table mode in the view window.

- Block `Outliers, global methods`: `Mark outliers` highlights anomalous cells in red, `Delete outliers` is enabled only after marking, `Clear marks` removes the highlight without touching data, `Show summary` opens the per column summary in a modal dialog with CSV export
- Block `Outliers, spline residuals`: the axis is a column of the file, smoothing is a relative coefficient or an absolute s as in scipy, the criterion is symmetric over the residuals. `Run spline` highlights cells, `Run again` rebuilds the spline without the previously flagged points, `Export fit to csv` saves the table with axis, experiment, fit, residual and mask, `Show residuals` opens the residual statistics in a modal dialog

Changing method, threshold, orientation, filling or row dropping clears the mark, so you cannot delete a mask computed from other data. The exception is a mask you edited by hand: it survives a parameter change, because dropping the user's clicks would be worse than a stale method label. Deleting replaces cells with NaN, a whole row is never dropped.

## Step 10. Compare statistics

Bottom bar, two stage selectors and `Compare`, or Analysis, F8. Only columns present in both stages are compared, per metric you get before, after, delta and relative change.

A correct outlier cleanup is visible here: std, skew and kurtosis should shrink, count drops by the number of deleted cells, min and max narrow. If kurtosis grew, the threshold was too soft and the tails remain. If count dropped a lot, the threshold was too hard.

A missing snapshot is computed automatically before comparison, so pressing F5 first is not required.

## Step 11. Handle gaps

Processing, Gaps batch, Shift+F6. Choose the source: source files give a gap-free branch that keeps outliers, outlier-free files give a fully cleaned branch. Mode: filling or row dropping.

Filling methods: column mean, the default; column median, robust when outliers remain; column mode; constant; forward fill; backward fill; linear interpolation; spline interpolation.

Direction matters for measurement series: along a column fills a break in time, along a row fills a missing sensor from its neighbours at the same moment. The run limit bounds the gap length that gets filled, zero means no bound, so one point must not stretch across a thousand empty rows.

A fully empty column is not filled silently, it appears in the report as unfilled. In the view window the filled cells get blue circles on the plot.

## Step 12. Save

- Save record, button in the Tables panel header. The file into the stage subdirectory plus `file_stats.csv` with its statistics
- Save stage, Ctrl+S. All files of the selected stage plus `stats/stats_STAGE.csv`
- Save everything, Ctrl+Shift+S. All stages, stats_all.csv, reports, manifest, spline fits and residual statistics

On Windows, close the exported file in Excel before saving the same stage again, otherwise the write fails with a permission error and the log records it.

## Headless mode

`pipeline.py` runs the same stages without windows and without Qt.

```bash
uv run data-inspector-cli --demo data
uv run data-inspector-cli data out
uv run data-inspector-cli data out --spline --axis timestamp --passes 2 --fill median
uv run data-inspector-cli data out --no-keep-edges
```

On Windows the same is `.venv\Scripts\data-inspector-cli.exe data out` or `uv run data-inspector-cli data out`.

Output of the global run:

```
=== Outlier diagnostics of stage F ===
  rule: edge points protected
  preview ignores the edge rule, it shows the raw method
             file    column  outliers  share
  .../2024.csv      temp         6  0.015
  .../run1.txt   pressure         4  0.010
             file    column  removed  share method  threshold
  .../2024.csv      temp         6  0.015    IQR        1.5
  .../run1.txt   pressure         4  0.010    IQR        1.5
```

The preview keeps the raw method result, the report shows what was deleted after the edge rule, and every file with saved points gets a `EDGE:` line in the output.

Spline run:

```
        column  outliers  share  s        resid_std  edge_flags
             temp       6 0.015  1729.4   1.19        0
             wind       3 0.0075   901.2   2.11        1

  residuals .../2024.csv:
        column  count  mean   std   min   max  median  skew  kurtosis
             temp   398  0.002 1.19  -3.9   3.6   0.01   0.04     0.11
```

A residual mean near zero with small skew and kurtosis means the spline captured the trend and the remaining noise is symmetric.

Options: `--lang`, `--method`, `--threshold`, `--spline`, `--axis`, `--passes`, `--keep-edges` and its negation `--no-keep-edges`, `--fill`, `--style`, `--limit`, `--demo`. The CLI uses one spline axis for all files, in the GUI it is per file, so run the script per subdirectory for heterogeneous sets.

## Output style

Service, Output style, Ctrl+comma. The choice applies to the whole export and is remembered between runs; in the CLI the same is `--style`.

- inherit, data files keep the source separators, reports use `;` and a decimal comma
- regional, every file uses `;` and a decimal comma
- dot, every file uses `,` and a decimal point

For input files with a point and a comma, the `dot` mode is the most consistent, the whole export then opens with the same tools as the input.

The default encoding is utf-8-sig, UTF-8 with a BOM. Excel opens such files with Cyrillic text without an import wizard, but older tools may show the BOM as stray characters in the first cell. Choose utf-8 or cp1251 for them.

## Removing records

On the Tables tab, select rows with the mouse plus Ctrl or Shift and press Delete, or use the `Remove selected` button, the context menu, or File with Shift+Del. The dialog shows how many derived records go with them, because removal is cascading: deleting a source record removes its outlier-free and gap-free variants. Only in-memory records are removed, files on disk are untouched. Snapshots of the affected stage are dropped, open view windows for removed records are closed.

## Cancellation

Service, Cancel task, Esc. Stops background tasks: scanning, marking, loading, batch processing, statistics, comparison. The flag is checked between files, so one large file finishes first. After a cancelled batch, already processed files stay in the registry and snapshots may be inconsistent, recompute the stage statistics.

## Verification tasks

Two guided tasks live in `docs/tasks/` and check the whole cleaning path against known numbers: `gaps_test_task.md` with the data file `data/gaps_check.csv`, and `outliers_test_task.md` with `data/outliers_check.csv`. Each task lists the expected counts per step, so a regression is visible as a single wrong number. English versions: `gaps_test_task_en.md` and `outliers_test_task_en.md`.

## Troubleshooting

Numbers load as text. Check the decimal separator in the load dialog, for a comma the column separator must be `;`, not `,`.

A file is marked as not data. Open it in a text editor and look at the start: if lines have different field counts or it is a log, the mark is right. For unusual files set the parameters manually.

The spline does not build. At least eight points with finite values on the axis and in the column are required, duplicate axis values are averaged. Make sure the axis column is numeric or datetime, not text.

The plot shows nothing. The Y column must be numeric. If it is a text column, convert it on load or transpose the table so that the series become columns.

The first point of a series is flagged although it is real. Switch on `Edit marks by click` and click that point to remove its mark, or keep the default `Keep edge points` rule in batch mode.

Many edge flags. Increase smoothing or run again. The ends of a series are always less reliable, and the report counts them separately.

Comparison is empty. Check that two different stages are selected and both contain tables. A pair with different orientation is skipped with a warning.

Excel shows mojibake. Switch the output encoding to cp1251, and if you see stray characters in the first cell, drop the BOM by choosing utf-8.

Windows says the file is in use during export. Excel keeps an open csv locked, close it and save again. Cyrillic in the console turned into question marks: start through `run.bat`, which sets UTF-8, or run `chcp 65001` in your own terminal. An export name collides although the source names differ: Windows ignores letter case, so Data.csv and data.csv in one folder map to the same flat output name, switch to the mirror layout or rename.
