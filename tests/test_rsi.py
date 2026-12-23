"""Tests for pure-Python Wilder RSI and divergence detection."""

from bongo_signals.indicators.rsi import detect_divergence, rsi


def test_rsi_monotonic_up_is_100():
    close = [100.0 + 100.0 * i / 29 for i in range(30)]
    out = rsi(close, length=14)
    assert out[-1] == 100.0


def test_rsi_monotonic_down_is_0():
    close = [200.0 - 100.0 * i / 29 for i in range(30)]
    out = rsi(close, length=14)
    assert out[-1] == 0.0


def test_rsi_flat_is_100():
    # no movement -> avg_loss == 0 -> RSI 100 (Pine: down == 0 -> 100)
    close = [10.0] * 20
    out = rsi(close, length=14)
    assert out[-1] == 100.0


def test_rsi_warmup_is_nan():
    close = [100.0 + 100.0 * i / 29 for i in range(30)]
    out = rsi(close, length=14)
    assert all(v != v for v in out[:14])  # first 14 are NaN
    assert out[14] == out[14]  # first valid at index 14


def test_rsi_classic_dataset_first_value_elevated():
    close = [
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
    out = rsi(close, length=14)
    assert out[14] > 60.0
    assert 0.0 <= out[-1] <= 100.0


def test_bearish_divergence_detected():
    # RSI makes a lower high while price makes a higher high.
    rsi_series = [50.0, 70.0, 60.0, 65.0, 58.0]
    high = [100.0, 110.0, 105.0, 125.0, 115.0]
    low = [95.0, 100.0, 100.0, 100.0, 100.0]
    assert detect_divergence(rsi_series, high, low, 1, 1, 1, 60) == "bear"


def test_bullish_divergence_detected():
    # RSI makes a higher low while price makes a lower low.
    rsi_series = [50.0, 30.0, 40.0, 35.0, 45.0]
    high = [105.0, 105.0, 105.0, 105.0, 105.0]
    low = [100.0, 90.0, 95.0, 85.0, 92.0]
    assert detect_divergence(rsi_series, high, low, 1, 1, 1, 60) == "bull"


def test_no_divergence_when_pivots_too_close():
    rsi_series = [50.0, 70.0, 60.0, 65.0, 58.0]
    high = [100.0, 110.0, 105.0, 125.0, 115.0]
    low = [95.0, 100.0, 100.0, 100.0, 100.0]
    # range_lower=3 rejects the gap of 2 bars
    assert detect_divergence(rsi_series, high, low, 1, 1, 3, 60) is None
