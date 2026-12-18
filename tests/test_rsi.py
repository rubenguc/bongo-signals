"""Tests for the Wilder RSI and divergence detection."""

import numpy as np
import pandas as pd

from trading_bot.indicators.rsi import detect_divergence, rsi


def test_rsi_monotonic_up_is_100():
    close = pd.Series(np.linspace(100.0, 200.0, 30))
    out = rsi(close, length=14)
    assert out.iloc[-1] == 100.0


def test_rsi_monotonic_down_is_0():
    close = pd.Series(np.linspace(200.0, 100.0, 30))
    out = rsi(close, length=14)
    assert out.iloc[-1] == 0.0


def test_rsi_flat_is_100():
    # no movement -> avg_loss == 0 -> RSI 100 (Pine: down == 0 -> 100)
    close = pd.Series([10.0] * 20)
    out = rsi(close, length=14)
    assert out.iloc[-1] == 100.0


def test_rsi_warmup_is_nan():
    close = pd.Series(np.linspace(100.0, 200.0, 30))
    out = rsi(close, length=14)
    assert out.iloc[:14].isna().all()
    assert not np.isnan(out.iloc[14])


def test_rsi_classic_dataset_high_first_value():
    # First 20 closes of the classic Wilder RSI example (strong early uptrend).
    close = pd.Series(
        [
            44.3389,
            44.0902,
            44.1497,
            43.6124,
            44.3278,
            44.8264,
            45.0955,
            45.4245,
            45.8433,
            46.0826,
            45.8931,
            46.0328,
            45.6140,
            46.2820,
            46.2820,
            46.0028,
            46.0328,
            46.4116,
            46.2222,
            45.6439,
        ]
    )
    out = rsi(close, length=14)
    # first valid RSI (bar 14) is elevated for this uptrend
    assert out.iloc[14] > 60.0
    assert 0.0 <= out.iloc[-1] <= 100.0


def test_rsi_bounded_for_realistic_series():
    rng = np.random.default_rng(7)
    close = pd.Series(100.0 + np.cumsum(rng.normal(0.0, 2.0, 200)))
    out = rsi(close, length=14)
    assert np.isfinite(out.iloc[-1])
    assert 0.0 <= out.iloc[-1] <= 100.0


def test_bearish_divergence_detected():
    # RSI makes a lower high while price makes a higher high.
    rsi_series = pd.Series([50.0, 70.0, 60.0, 65.0, 58.0])
    high = pd.Series([100.0, 110.0, 105.0, 125.0, 115.0])
    low = pd.Series([95.0, 100.0, 100.0, 100.0, 100.0])
    div = detect_divergence(
        rsi_series, high, low, lookback_left=1, lookback_right=1, range_lower=1, range_upper=60
    )
    assert bool(div["bear"].iloc[-1]) is True
    assert not div["bull"].any()


def test_bullish_divergence_detected():
    # RSI makes a higher low while price makes a lower low.
    rsi_series = pd.Series([50.0, 30.0, 40.0, 35.0, 45.0])
    high = pd.Series([105.0, 105.0, 105.0, 105.0, 105.0])
    low = pd.Series([100.0, 90.0, 95.0, 85.0, 92.0])
    div = detect_divergence(
        rsi_series, high, low, lookback_left=1, lookback_right=1, range_lower=1, range_upper=60
    )
    assert bool(div["bull"].iloc[-1]) is True
    assert not div["bear"].any()


def test_no_divergence_when_pivots_too_close():
    rsi_series = pd.Series([50.0, 70.0, 60.0, 65.0, 58.0])
    high = pd.Series([100.0, 110.0, 105.0, 125.0, 115.0])
    low = pd.Series([95.0, 100.0, 100.0, 100.0, 100.0])
    # range_lower=3 rejects the gap of 2 bars
    div = detect_divergence(
        rsi_series, high, low, lookback_left=1, lookback_right=1, range_lower=3, range_upper=60
    )
    assert not div["bull"].any()
    assert not div["bear"].any()
