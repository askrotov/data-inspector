"""Machine names of the internal report columns. Package core, file schema.py.

Single source of truth for the column names used by every report table:
statistics, gaps, outliers, batch reports, comparison and the spline fit
table. The names are ASCII and are never translated, localized captions
for the interface live in i18n.py and texts.py.

Any core module or test must take a column name from here instead of
writing a literal. This prevents the kind of drift that earlier made
comparison and double click on the summaries fail to find their pair.
"""
from __future__ import annotations

# --- identification columns, common to all report tables ---
STAGE = "stage"
SOURCE = "file"
COLUMN = "column"
DTYPE = "dtype"

# --- describe fields, numeric columns ---
COUNT = "count"
MEAN = "mean"
STD = "std"
MIN = "min"
MAX = "max"
MEDIAN = "median"
Q25 = "q25"
Q75 = "q75"
SKEW = "skew"
KURTOSIS = "kurtosis"

# --- describe fields, categorical columns ---
UNIQUE = "unique"
TOP = "top"
FREQ = "freq"

NUMERIC_METRICS = [COUNT, MEAN, STD, MIN, MAX, MEDIAN, Q25, Q75, SKEW, KURTOSIS]
CATEGORICAL_METRICS = [COUNT, UNIQUE, TOP, FREQ]

# --- missing diagnostics ---
TOTAL = "total"
MISSING = "missing"
SHARE = "share"
RUNS = "runs"
MAX_RUN = "max_run"

# --- outlier detection and reports ---
OUTLIERS = "outliers"
REMOVED = "removed"
METHOD = "method"
THRESHOLD = "threshold"
S_VALUE = "s"
RESID_STD = "resid_std"
EDGE_FLAGS = "edge_flags"

# --- imputation report ---
BEFORE = "missing_before"
FILLED = "filled"
LEFT = "missing_left"

# --- comparison report ---
INDICATOR = "metric"
VALUE_BEFORE = "before"
VALUE_AFTER = "after"
DELTA = "delta"
CHANGE_PCT = "change_pct"
REASON = "reason"

# --- spline fit table ---
AXIS = "axis"
MASK = "mask"
SPLINE_SUFFIX = "_spline"
RESID_SUFFIX = "_residual"
FLAG_SUFFIX = "_flag"

# --- table passport ---
ROWS = "rows"
COLS = "columns"
SEP = "sep"
DECIMAL = "decimal"
ENCODING = "encoding"

# --- column type markers stored in the dtype column ---
TYPE_NUMERIC = "numeric"
TYPE_CATEGORICAL = "categorical"

# --- full column orders of the report tables ---
STATS_COLUMNS = [
    STAGE, SOURCE, COLUMN, DTYPE,
    COUNT, MEAN, STD, MIN, MAX, MEDIAN, Q25, Q75, SKEW, KURTOSIS,
    UNIQUE, TOP, FREQ,
]
MISSING_COLUMNS = [SOURCE, COLUMN, TOTAL, MISSING, SHARE, RUNS, MAX_RUN]
OUTLIER_PREVIEW_COLUMNS = [SOURCE, COLUMN, OUTLIERS, SHARE]
OUTLIER_REPORT_COLUMNS = [SOURCE, COLUMN, REMOVED, SHARE, METHOD, THRESHOLD]
SPLINE_REPORT_COLUMNS = [SOURCE, COLUMN, OUTLIERS, SHARE, S_VALUE,
                         RESID_STD, EDGE_FLAGS]
MISSING_REPORT_COLUMNS = [SOURCE, COLUMN, BEFORE, FILLED, LEFT, METHOD]
RESIDUAL_STATS_COLUMNS = [COLUMN] + NUMERIC_METRICS
COMPARE_COLUMNS = [SOURCE, COLUMN, INDICATOR,
                   VALUE_BEFORE, VALUE_AFTER, DELTA, CHANGE_PCT]
EXCLUDED_COLUMNS = [SOURCE, COLUMN, REASON]
