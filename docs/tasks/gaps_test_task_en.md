# Test task - verifying gap handling

Goal: cover the whole gap path: diagnostics, filling with every method, row dropping, gap and fill rendering on the plot, batch mode and reports.

## Data

File `gaps_check.csv`, 30 rows, columns `id, mass, temp, note, pressure`. Row numbers in this task match the id values.

Planted defects:

| Column | Gaps | Runs | Max run | Comment |
|---|---|---|---|---|
| id | 0 | 0 | 0 | control, never filled |
| mass | 5 | 3 | 3 | rows 4, 8, 9, 10, 29 |
| temp | 0 | 0 | 0 | clean column, must not change |
| note | 2 | 1 | 2 | text column, rows 6, 7 |
| pressure | 30 | 1 | 30 | fully empty column |

Control numbers: mass sums to 2690 over the 25 filled rows, mean 107.6, min 100.0, max 114.5. All 25 mass values are distinct, so the column mode is the first value in sorted order, 100.0.

## Part 1. Diagnostics

1. Open the catalog with the file, load it, select stage F.
2. F6 - gap diagnostics.
3. Expect a 5-row table with exactly the numbers above. The runs column for mass must be 3, not 5: consecutive gaps count as one run.
4. Double-clicking the mass row opens the file view.

## Part 2. Filling in the viewer

Open the file (F4), Tables tab, Gaps block. Press Reset working copy between items.

1. Method mean, Fill gaps. Expect: 5 mass cells filled with 107.6; the status mentions the unfilled note and pressure columns. Mean does not apply to text or to a fully empty column - this is the behaviour under test, not a bug.
2. Reset. Method mode, Fill gaps. Expect: 7 cells filled - note gets ok in rows 6 and 7, mass gets 100.0 in five rows because every value is distinct and the first mode equals the minimum; pressure stays unfilled and is mentioned in the status.
3. Reset. Method ffill, limit 0, Fill gaps. Expect: 7 cells filled, mass and note complete, pressure untouched. Mass row 4 takes 101.0, rows 8-10 take 103.0, row 29 takes 113.5.
4. Reset. Method ffill, limit 1, Fill gaps. Expect: 4 cells filled - mass rows 4, 8, 29 and note row 6; mass rows 9 and 10 and note row 7 stay empty.
5. Reset. Method constant, value 0, Fill gaps. Expect: 37 cells filled, no gaps left in any column, including pressure.
6. Reset. Drop rows with any gap. Expect all 30 rows removed: pressure is empty in every row, so every row has a gap. This is the intended trap of the task.
7. Reset. Drop fully empty rows. Expect: 0 rows removed, the id column is filled everywhere, an empty column alone does not drop a row.

## Part 3. Plot

Gap ticks are built into ui/plot_widget.py, no separate patch is needed.

1. Plot tab, Y = mass. Before any filling, orange ticks stand on the bottom edge at rows 4, 8, 9, 10, 29, the legend has a Missing entry.
2. X = id - ticks sit exactly on those axis marks; X = Position - ticks sit on zero-based indices 3, 7, 8, 9, 28.
3. Y = pressure - no value points, ticks on all 30 positions, the Y axis is bounded near zero.
4. Run Fill gaps with mean. Orange ticks disappear, blue circles appear on the filled cells, exactly 5, the legend has a Filled entry.
5. Delete outliers or transpose - the blue circles disappear together with the fill mask, no stale marks stay on screen.

## Part 4. Batch mode

1. Load `gaps_check.csv` together with the demo files from `--demo`.
2. Shift+F6, source F, mode fill, method mean, limit 0.
3. Expected report rows for gaps_check.csv: mass before 5, filled 5, left 0, method mean; note before 2, filled 0, left 2, method `mean,unfilled`; pressure before 30, filled 0, left 30, method `mean,unfilled`; id and temp before 0.
4. Stage Fm is created with the same 30 rows: filling never drops rows, the record parent is the source table F.
5. Compare F against Fm, F8: mass count grows from 25 to 30, min and max unchanged, std shrinks; note unique stays 1, pressure count stays 0.
6. Repeat the same run - the previous Fm result is replaced with a warning.

## Part 5. CLI

```bash
python pipeline.py gapsdir outg --fill mean --limit 40
```

Expect: the Gap diagnostics section shows the same numbers as part 1; the fill section works on stage Fo and writes Fom, including cells that became NaN after outlier deletion; `outg/Fom/` holds a 30-row file; reports are in `outg/reports/`. The pressure column stays empty in Fom: the default constant is not applied and the mean of an empty column does not fill it.

## Acceptance criteria

- Every number matched the expected values.
- Orange ticks are visible before filling and gone after.
- Blue circles appear only on cells that were really filled.
- A fully empty column is never silently filled by mean, median, mode, ffill, bfill or interpolation, only by constant.
- The batch report marks unfilled columns with the unfilled label.
