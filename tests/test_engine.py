"""End-to-end tests for the analysis engine."""

import pandas as pd

from trading_bot.config import Settings
from trading_bot.engine import analyze


def _df(high, low):
    n = len(high)
    ts = pd.date_range("2026-12-17 00:00", periods=n, freq="1h", tz="UTC")
    return pd.DataFrame({"timestamp": ts, "high": high, "low": low})


def test_analyze_end_to_end():
    high = [1, 3, 5, 3, 1, 2]
    low = [1, 2, 4, 2, 0, 1]
    settings = Settings(interval="1h", zigzag_period=2)
    result = analyze(_df(high, low), settings)

    assert result.symbol == "BTCUSDT"
    assert result.interval == "1h"
    assert result.period == 2
    assert result.bars == 6
    assert len(result.pivots) == 4
    assert len(result.phases) == 3
    # fibo levels exist (>= 3 pivots); baseline ratio 0.0 maps to price0 = 0.0
    assert result.levels[0].ratio == 0.0
    assert result.levels[0].price == 0.0
    # 0.5 retracement of the 0 -> 5 previous phase is 2.5
    half = next(lv for lv in result.levels if round(lv.ratio, 3) == 0.5)
    assert round(half.price, 4) == 2.5


def test_analyze_insufficient_pivots_has_no_levels():
    settings = Settings(interval="1h", zigzag_period=2)
    result = analyze(_df([1, 2, 3], [1, 2, 3]), settings)
    assert result.levels == []
