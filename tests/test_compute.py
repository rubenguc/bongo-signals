"""Tests for the pure-Python snapshot builder."""

from bongo_signals.compute import compute_snapshot
from bongo_signals.config import Settings

ASSET = {"symbol": "BTCUSDT", "timeframes": ["1h", "4h", "1d"]}


def _bars(high, low, close):
    return [
        {"open_time": 1700000000000 + i * 3600_000, "high": h, "low": low_v, "close": c}
        for i, (h, low_v, c) in enumerate(zip(high, low, close, strict=True))
    ]


def test_compute_snapshot_position_and_fields():
    high = [1, 3, 5, 3, 1, 2]
    low = [1, 2, 4, 2, 0, 1]
    close = [1, 2, 4, 2, 0, 1]
    settings = Settings(zigzag_period=2)

    snap = compute_snapshot(ASSET, "1h", _bars(high, low, close), settings)

    assert snap["symbol"] == "BTCUSDT"
    assert snap["interval"] == "1h"
    assert snap["current_price"] == 1.0
    # prev phase: start = pivots[2] (5.0), end = pivots[1] (0.0); pos = (1 - 0) / 5
    assert snap["prev_phase_start_price"] == 5.0
    assert snap["prev_phase_end_price"] == 0.0
    assert snap["price_position"] == 0.2
    assert snap["candle_time"] == 1700000000000 + 5 * 3600_000
    # 6 bars are below the RSI warmup -> None, no divergence
    assert snap["rsi"] is None
    assert snap["rsi_divergence"] is None
    # fibo levels exist (>= 3 pivots); 0.5 level of the 0..5 phase is 2.5
    half = next(lv for lv in snap["fibo_levels"] if round(lv["ratio"], 3) == 0.5)
    assert round(half["price"], 4) == 2.5


def test_compute_snapshot_few_bars_has_no_levels():
    bars = _bars([1, 2, 3], [1, 2, 3], [1, 2, 3])
    snap = compute_snapshot(ASSET, "1h", bars, Settings(zigzag_period=2))
    assert snap["fibo_levels"] == []
    assert snap["price_position"] is None
