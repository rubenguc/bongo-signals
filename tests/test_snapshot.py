"""Tests for the persistable Snapshot builder."""

import pandas as pd

from trading_bot.config import Settings
from trading_bot.engine import analyze, build_snapshot


def _df(high, low):
    n = len(high)
    ts = pd.date_range("2026-12-17", periods=n, freq="1h", tz="UTC")
    return pd.DataFrame({"timestamp": ts, "high": high, "low": low})


def test_build_snapshot_full():
    high = [1, 3, 5, 3, 1, 2]
    low = [1, 2, 4, 2, 0, 1]
    result = analyze(_df(high, low), Settings(interval="1h", zigzag_period=2))

    snap = build_snapshot(result, current_price=2.5, captured_at=123456789)

    assert snap.symbol == "BTCUSDT"
    assert snap.interval == "1h"
    assert snap.captured_at == 123456789
    # current forming phase is UP (most recent pivot is a HIGH)
    assert snap.phase_direction == 1
    # previous phase: start = pivots[2] (HIGH 5), end = pivots[1] (LOW 0)
    assert snap.prev_phase_start_price == 5.0
    assert snap.prev_phase_end_price == 0.0
    # position = (2.5 - 0) / (5 - 0) = 0.5
    assert snap.price_position == 0.5
    assert snap.current_price == 2.5
    # fibo levels present (>= 3 pivots), baseline maps to price0 = 0.0
    ratios = [lv["ratio"] for lv in snap.fibo_levels]
    assert 0.0 in ratios and 0.5 in ratios
    assert len(snap.pivots) == 4


def test_build_snapshot_insufficient_pivots():
    high = [1, 2, 3]
    low = [1, 2, 3]
    result = analyze(_df(high, low), Settings(interval="1h", zigzag_period=2))
    snap = build_snapshot(result, current_price=3.0, captured_at=1)

    assert snap.phase_direction is not None
    assert snap.prev_phase_start_price is None
    assert snap.prev_phase_end_price is None
    assert snap.price_position is None
    assert snap.fibo_levels == []
