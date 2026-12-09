"""Transposition. Package core, file transpose.py.

Rotate the whole matrix together with the first column, per the
documented example:

  i\\a,aaa,bbb,ccc   ->T->   a\\i,i1,i2,i3
  i1,11,12,13              aaa,11,21,31
  i2,21,22,23              bbb,12,22,32
  i3,31,32,33              ccc,13,23,33

The old header becomes the first column, the old first column becomes
the header, the corner cell is preserved. The source is not mutated,
a new table is returned. Calling the function twice restores the
original shape. Column types are re-inferred after the rotation.

Columns are addressed positionally through iloc only: the new column
names come from the data and may repeat, indexing by a duplicated
label would return a DataFrame instead of a Series.
"""
from __future__ import annotations

import pandas as pd


def transpose_table(df: pd.DataFrame) -> pd.DataFrame:
    if df.shape[1] == 0:
        return df.copy()
    first_col = df.columns[0]
    corner = str(first_col)
    work = df.set_index(first_col)
    turned = work.T.reset_index()
    # new column names come from the former first column as they are
    turned.columns = [corner] + [str(v) for v in work.index]
    # re-infer types: after rotation columns may have become numeric
    for position in range(1, turned.shape[1]):
        column = turned.iloc[:, position]
        converted = pd.to_numeric(column, errors="coerce")
        if (
            converted.notna().any()
            and converted.notna().sum() == column.notna().sum()
        ):
            turned.isetitem(position, converted)
    return turned
