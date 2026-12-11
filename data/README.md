# Example data

Small files for trying the tool without preparing anything. The numbers below come from `uv run python pipeline.py data cliout --fill mean --limit 40`, so a fresh run should reproduce them.

| File | Shape | Read parameters | Planted defects |
|---|---|---|---|
| station_a/2024.csv | 400 rows, 4 columns: timestamp, temp, wind, status | `;` separator, decimal comma, UTF-8-SIG | 14 single-cell gaps in temp, 6 IQR outliers in temp, 10 in wind |
| lab/run1.txt | 400 rows, 3 columns: timestamp, pressure, note | `,` separator, decimal point, ascii | no gaps, 4 IQR outliers in pressure, max 9000 against a median near 1001 |
| gaps_check.csv | 30 rows, 5 columns: id, mass, temp, note, pressure | `,` separator, UTF-8-SIG | 5 gaps in mass across 3 runs, 2 gaps in the text column note, pressure empty in all 30 rows |
| outliers_check.csv | 40 rows, 7 columns: id, mass, trend, spikes, flat, sparse, note | `,` separator, UTF-8-SIG | first mass reading 100 and an inner 200, three spikes of 200 and one of -500, a hidden trend jump 163 in row 20, a zero-spread column, a column with three values |

The first two files are written by `make_demo` in `pipeline.py`, so the generated part of the catalog can be rebuilt:

```bash
uv run data-inspector-cli --demo data
```

Then point the GUI at this directory, or run the whole pipeline headless:

```bash
uv run python pipeline.py data cliout --fill mean --limit 40
```

`gaps_check.csv` and `outliers_check.csv` back the guided verification tasks in `docs/tasks/`. Those tasks list the expected counts per step, so a regression shows up as a single wrong number rather than a vague difference.
