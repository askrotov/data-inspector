"""Tests for the batch edge protection rule.

keep_edge_points unmarks the first and the last valid reading of a
column, because a series that starts far from the rest is a real
measurement. The usual example is the first mass of a sample that gains
moisture. These tests cover the position logic, the interaction with
leading gaps, the single point case, the copy semantics and the report
alignment.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core import schema as S
from core.batch import _reduce_report, keep_edge_points


def test_first_and_last_point_are_protected():
    df = pd.DataFrame(
        {"mass": [10.0, 20.0, 20.5, 21.0, 90.0, 21.5, 22.0, 300.0]}
    )
    mask = pd.DataFrame(
        {"mass": [True, False, False, False, True, False, False, True]}
    )

    cleaned, protected = keep_edge_points(df, mask)

    assert not bool(cleaned.iat[0, 0])
    assert bool(cleaned.iat[4, 0])
    assert not bool(cleaned.iat[7, 0])
    assert protected == {"mass": 2}


def test_edges_are_positions_and_not_values():
    """The middle reading is the extreme value, yet it stays flagged."""
    df = pd.DataFrame({"mass": [20.0, 21.0, 900.0, 20.5, 1.0]})
    mask = pd.DataFrame({"mass": [True, False, True, False, True]})

    cleaned, protected = keep_edge_points(df, mask)

    assert protected == {"mass": 2}
    assert bool(cleaned.iat[2, 0])
    assert not bool(cleaned.iat[0, 0])
    assert not bool(cleaned.iat[4, 0])


def test_leading_gaps_shift_the_protected_position():
    df = pd.DataFrame({"t": [np.nan, np.nan, 5.0, 6.0, 7.0, np.nan]})
    mask = pd.DataFrame({"t": [False, False, True, True, True, False]})

    cleaned, protected = keep_edge_points(df, mask)

    assert not bool(cleaned.iat[2, 0])
    assert bool(cleaned.iat[3, 0])
    assert not bool(cleaned.iat[4, 0])
    assert protected == {"t": 2}


def test_single_point_column_counts_one_edge():
    df = pd.DataFrame({"only": [42.0]})
    mask = pd.DataFrame({"only": [True]})

    cleaned, protected = keep_edge_points(df, mask)

    assert not bool(cleaned.iat[0, 0])
    assert protected == {"only": 1}


def test_empty_column_is_skipped():
    df = pd.DataFrame({"gap": [np.nan, np.nan, np.nan]})
    mask = pd.DataFrame({"gap": [False, False, False]})

    cleaned, protected = keep_edge_points(df, mask)

    assert protected == {}
    assert not bool(cleaned.to_numpy().any())


def test_mask_without_flagged_edges_is_untouched():
    df = pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [9.0, 1.0, 1.0]})
    mask = pd.DataFrame(
        {"a": [False, False, False], "b": [False, True, False]}
    )

    cleaned, protected = keep_edge_points(df, mask)

    assert protected == {}
    assert bool(cleaned.iat[1, 1])


def test_input_mask_is_not_mutated():
    df = pd.DataFrame({"a": [1.0, 2.0, 3.0]})
    mask = pd.DataFrame({"a": [True, False, True]})

    keep_edge_points(df, mask)

    assert bool(mask.iat[0, 0])
    assert bool(mask.iat[2, 0])


def test_columns_absent_from_the_frame_are_ignored():
    df = pd.DataFrame({"a": [1.0, 2.0, 3.0]})
    mask = pd.DataFrame({"a": [True, False, True], "gone": [True, True, True]})

    cleaned, protected = keep_edge_points(df, mask)

    assert protected == {"a": 2}
    assert bool(cleaned.iat[0, 1])


def test_reduce_report_lowers_only_the_protected_columns():
    report = pd.DataFrame(
        {S.COLUMN: ["mass", "temp"], S.OUTLIERS: [3, 1]}
    )

    adjusted = _reduce_report(report, {"mass": 2})

    assert adjusted[S.OUTLIERS].tolist() == [1, 1]
    assert report[S.OUTLIERS].tolist() == [3, 1]


def test_reduce_report_never_goes_below_zero():
    report = pd.DataFrame({S.COLUMN: ["mass"], S.OUTLIERS: [1]})

    adjusted = _reduce_report(report, {"mass": 2})

    assert adjusted[S.OUTLIERS].tolist() == [0]


def test_reduce_report_without_protection_returns_the_same_frame():
    report = pd.DataFrame({S.COLUMN: ["mass"], S.OUTLIERS: [4]})

    adjusted = _reduce_report(report, {})

    assert adjusted[S.OUTLIERS].tolist() == [4]
