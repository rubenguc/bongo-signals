"""Tests for pure-Python ZigZag pivot detection."""

import pytest

from bongo_signals.indicators.zigzag import zigzag_pivots


def test_period_must_be_at_least_two():
    with pytest.raises(ValueError):
        zigzag_pivots([1.0], [1.0], period=1)


def test_high_and_low_lengths_must_match():
    with pytest.raises(ValueError):
        zigzag_pivots([1.0, 2.0], [1.0], period=2)


def test_monotonic_increasing_produces_extended_high_pivot():
    high = [1.0, 2.0, 3.0, 4.0, 5.0]
    low = [0.0, 1.0, 2.0, 3.0, 4.0]
    pivots = zigzag_pivots(high, low, period=3)

    assert len(pivots) == 2
    assert pivots[0] == {"bar_index": 4, "price": 5.0, "direction": 1}
    assert pivots[1]["bar_index"] == 0
    assert pivots[1]["direction"] == 0  # warmup (both high and low on first bar)


def test_hand_traced_zigzag_sequence():
    # bar:  0   1   2   3   4   5
    high = [1, 3, 5, 3, 1, 2]
    low = [1, 2, 4, 2, 0, 1]
    pivots = zigzag_pivots(high, low, period=2)

    assert len(pivots) == 4
    assert pivots[0] == {"bar_index": 5, "price": 2.0, "direction": 1}
    assert pivots[1] == {"bar_index": 4, "price": 0.0, "direction": -1}
    assert pivots[2] == {"bar_index": 2, "price": 5.0, "direction": 1}
    assert pivots[3]["bar_index"] == 0
    assert pivots[3]["direction"] == 0


def test_max_pivots_caps_retained_history():
    high = [1, 3, 5, 3, 1, 2]
    low = [1, 2, 4, 2, 0, 1]
    pivots = zigzag_pivots(high, low, period=2, max_pivots=2)
    assert len(pivots) == 2
    assert pivots[0]["bar_index"] == 5
    assert pivots[1]["bar_index"] == 4
