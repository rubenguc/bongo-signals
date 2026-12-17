"""Tests for ZigZag pivot detection."""

import pandas as pd
import pytest

from trading_bot.indicators.zigzag import build_phases, zigzag_pivots


def _series(high, low, period=2):
    high = pd.Series(high, dtype=float)
    low = pd.Series(low, dtype=float)
    return zigzag_pivots(high, low, period)


def test_period_must_be_at_least_two():
    with pytest.raises(ValueError):
        zigzag_pivots(pd.Series([1.0]), pd.Series([1.0]), period=1)


def test_high_and_low_lengths_must_match():
    with pytest.raises(ValueError):
        zigzag_pivots(pd.Series([1.0, 2.0]), pd.Series([1.0]), period=2)


def test_monotonic_increasing_produces_one_high_plus_warmup_pivot():
    high = [1.0, 2.0, 3.0, 4.0, 5.0]
    low = [0.0, 1.0, 2.0, 3.0, 4.0]
    pivots = _series(high, low, period=3)

    # One extended HIGH pivot at the final bar, plus the initial warmup pivot.
    assert len(pivots) == 2
    assert pivots[0].bar_index == 4
    assert pivots[0].price == 5.0
    assert pivots[0].direction == 1
    assert pivots[1].bar_index == 0
    assert pivots[1].direction == 0  # warmup (both high and low on the first bar)


def test_hand_traced_zigzag_sequence():
    # bar:  0   1   2   3   4   5
    high = [1, 3, 5, 3, 1, 2]
    low = [1, 2, 4, 2, 0, 1]
    pivots = _series(high, low, period=2)

    assert len(pivots) == 4
    # newest first
    assert (pivots[0].bar_index, pivots[0].price, pivots[0].direction) == (5, 2.0, 1)
    assert (pivots[1].bar_index, pivots[1].price, pivots[1].direction) == (4, 0.0, -1)
    assert (pivots[2].bar_index, pivots[2].price, pivots[2].direction) == (2, 5.0, 1)
    assert (pivots[3].bar_index, pivots[3].price, pivots[3].direction) == (0, 1.0, 0)


def test_max_pivots_caps_retained_history():
    high = [1, 3, 5, 3, 1, 2]
    low = [1, 2, 4, 2, 0, 1]
    pivots = zigzag_pivots(
        pd.Series(high, dtype=float), pd.Series(low, dtype=float), period=2, max_pivots=2
    )
    assert len(pivots) == 2
    assert pivots[0].bar_index == 5
    assert pivots[1].bar_index == 4


def test_pivot_kind_labels():
    high = [1, 3, 5, 3, 1, 2]
    low = [1, 2, 4, 2, 0, 1]
    pivots = _series(high, low, period=2)
    assert pivots[0].kind == "HIGH"
    assert pivots[1].kind == "LOW"


def test_build_phases_direction_and_forming():
    high = [1, 3, 5, 3, 1, 2]
    low = [1, 2, 4, 2, 0, 1]
    pivots = _series(high, low, period=2)
    phases = build_phases(pivots)

    assert len(phases) == 3
    assert [p.direction for p in phases] == [1, -1, 1]
    assert [p.forming for p in phases] == [False, False, True]
    # UP phase: 1.0 -> 5.0, DOWN phase: 5.0 -> 0.0
    assert phases[0].start.price == 1.0 and phases[0].end.price == 5.0
    assert phases[1].start.price == 5.0 and phases[1].end.price == 0.0
