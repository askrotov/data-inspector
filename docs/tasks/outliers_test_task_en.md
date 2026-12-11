# Test task - verifying outlier handling

Goal: cover the whole outlier path: diagnostics with three methods, marking and deleting in the viewer, manual mark editing by clicking on the plot, spline detection, the edge protection rule in batch mode and in the CLI.

## Data

File `outliers_check.csv`, 40 rows, columns `id, mass, trend, spikes, flat, sparse, note`. Row numbers in this task match the id values.

Planted defects and the expected results of the global methods at the default thresholds:

| Column | Design | IQR 1.5 | MAD 3.5 | Z-Score 3.0 |
|---|---|---|---|---|
| id | even series 1..40 | 0 | 0 | 0 |
| mass | first point 100, an inner 200, the rest a 120..139 series | 2: rows 1, 21 | 2: rows 1, 21 | 1: row 21 |
| trend | linear growth 15..210, a hidden spike 163 in row 20 | 0 | 0 | 0 |
| spikes | a narrow band 50.2..57.8, three values 200 in rows 5, 25, 40 and -500 in row 12 | 4: rows 5, 12, 25, 40 | 4: the same | 1: row 12 |
| flat | all values 42, zero spread | 0 | 0 | 0 |
| sparse | only three values, rows 10, 20, 30 | 0 | 0 | 0 |

Control numbers: mass mean 130.525, median 129.5; spikes median 53.9. The note column is text and never enters numeric selections.

Note: the MAD column assumes the scaled robust z fix, `(values - median) / mad` without the extra 0.6745 factor, in `core/outliers.py`. With the older double-scaled formula expect mass MAD = 1, row 21 only.

Three dataset features the task checks:
- IQR and MAD flag the 100 in the first mass row while Z-Score does not - method thresholds are not interchangeable;
- no global method sees the 163 spike in trend, only the spline catches it;
- sparse holds three values, below the minimum of four, and its 37 gaps are not outliers.

## Part 1. Diagnostics

1. Open the catalog with the file, load it, select stage F.
2. F7, method IQR, threshold 1.5. Expect the summary exactly as the table above: mass 2, spikes 4, the rest zero, note absent. Data unchanged, no Fo stage appeared.
3. Switch the method to Z-Score. Expect: mass 1, spikes 1.
4. Switch the method to MAD. Expect: mass 2, spikes 4.
5. Double-clicking the spikes row opens the file view.

## Part 2. Marking and deleting in the viewer

Open the file (F4), Tables tab, Outliers global block.

1. IQR, 1.5, Mark outliers. Expect: exactly 6 red cells - mass rows 1 and 21, spikes rows 5, 12, 25, 40. The status shows Marked: 6.
2. Show summary. The modal window lists per column: mass outliers 2, spikes outliers 4, id, trend, flat, sparse zero.
3. Delete outliers. Expect: the status reports 6 deleted, the same six cells became NaN, the table still has 40 rows - deletion never drops a row. The sparse gaps stayed exactly its original ones, no new ones appeared.
4. Reset working copy. Mark outliers again, then Clear marks. Expect: the highlight removed, data unchanged, the Delete button inactive.
5. Mark outliers, then change the threshold. Expect: the mark dropped, the status explains the parameter change - a classic mask does not survive a method change.

## Part 3. Manual mark editing on the plot

1. Reset working copy, Mark outliers with IQR. Plot tab: Y = mass, X = id. Expect: two red crosses at X = 1 and X = 21, no orange ticks - mass has no gaps.
2. Switch on Edit marks by click, click the cross at row 1. Expect: the cross became an ordinary point, the status names column mass, row 1, unmarked, total marks 5.
3. Change the threshold to 2.0 without turning the edit mode off. Expect: the marks survive - a mixed mask outlives a parameter change.
4. Turn the edit mode off, click any ordinary point. Expect: nothing happens, the mode is off.
5. Delete outliers. Expect: 5 cells deleted, row 1 with mass 100 survived - this is how a legitimate first reading is rescued in single-table mode.

## Part 4. Spline

1. Reset working copy. Plot tab, Y = trend: the 163 spike in row 20 is obvious to the eye, yet no red crosses - the global method missed it.
2. Outliers spline block: axis X = id, leave only trend and spikes checked in the column list, criterion Z-Score, threshold 3.0, Run spline. Expect: trend flagged in row 20 and spikes in rows 5, 12, 25, 40; the status mentions edge flags - row 40 sits in the edge zone.
3. Show residuals. The modal window shows residual statistics for trend and spikes, the trend residual mean is close to zero.
4. Export fit to csv. The file holds the columns axis, trend, trend_spline, trend_residual, trend_flag, the same set for spikes, and the final mask.
5. Run again. Expect: the spline rebuilt without the flagged points, no more marks than before.
6. Plot tab: the green spline line follows the trend series, the row 20 spike sticks above it.

## Part 5. Batch mode and edge protection

1. Reset, close the window. Shift+F4, method IQR, threshold 1.5, Keep edge points on. Expect in the report: mass removed 1, spikes removed 3, total 4. The log has an EDGE line with 2 - row 1 of mass and row 40 of spikes were saved. The inner mass outlier in row 21 was deleted.
2. Check the Fo record: mass[1] = 100 and spikes[40] = 200 are in place, the other four cells are gone.
3. The same run with the checkbox off. Expect: mass removed 2, spikes removed 4, total 6, no EDGE lines, the previous Fo result replaced with a warning.
4. Shift+F5, spline on the file: axis id, columns trend and spikes, Z-Score 3.0, Keep edge points on. Expect: the report shows outliers 1 for trend and 3 for spikes - row 40 protected; edge_flags for spikes is 1; the log warns about saved points; the report sum equals the number of cells that became NaN.
5. Compare F against Fo, F8: mass count 40 against 39, min stayed 100, max fell from 200 to 139; spikes count 40 against 37, min rose from -500 to 50.2, max stayed 200 - the saved edge point.

## Part 6. CLI

```bash
mkdir outl && cp outliers_check.csv outl/
python pipeline.py outl cliout --method IQR --limit 40
python pipeline.py outl cliout2 --method IQR --no-keep-edges --limit 40
```

Expect: the first run prints rule: edge points protected, the preview shows the raw 2 and 4, the report shows 1 and 3 removed, an EDGE line is present; the second run reports 2 and 4, no EDGE line. In `cliout/Fo/` the edge values 100 and 200 survived, in `cliout2/Fo/` they did not.

## Acceptance criteria

- The F7 summaries matched the expected table for all three methods.
- The 163 spike in trend escaped every global method and was caught by the spline.
- Deletion replaces cells with NaN and never drops rows, the row count stays 40.
- The gaps in sparse are not outliers for any method.
- A click in edit mode removes and restores a mark, the mixed mask survives a threshold change.
- A batch run with edge protection deletes exactly two points fewer, report and log agree.
- The CLI preview stays raw, the report applies the rule, the difference is explained by the preview note.
