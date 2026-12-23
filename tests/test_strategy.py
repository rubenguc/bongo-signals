"""Tests for the strategy: 4H trigger + 1H/1D confluence scoring (dict snapshots)."""

from bongo_signals.config import Settings
from bongo_signals.strategy import evaluate_strategy, format_analysis, make_signal_id

CANDLE = 1700000000000


def _snap(symbol, tf, start, end, pos, rsi, price=100.0):
    return {
        "symbol": symbol,
        "interval": tf,
        "price_position": pos,
        "rsi": rsi,
        "prev_phase_start_price": start,
        "prev_phase_end_price": end,
        "candle_time": CANDLE,
        "current_price": price,
    }


def test_short_signal_with_confluence():
    snaps = {
        "4h": _snap("BTCUSDT", "4h", start=100.0, end=80.0, pos=0.6, rsi=70.0),  # prev DOWN
        "1h": _snap("BTCUSDT", "1h", start=100.0, end=80.0, pos=0.4, rsi=72.0),
        "1d": _snap("BTCUSDT", "1d", start=100.0, end=80.0, pos=0.4, rsi=50.0),
    }
    sig = evaluate_strategy(snaps, Settings())
    assert sig["direction"] == "SHORT"
    assert sig["triggered"] is True
    assert sig["score"] == 2  # 4h fibo band + 1h RSI OB
    assert "4h fibo [0.5,0.618]" in sig["confluences"]


def test_long_signal_with_confluences():
    snaps = {
        "4h": _snap("BTCUSDT", "4h", start=80.0, end=100.0, pos=0.3, rsi=30.0),  # prev UP
        "1h": _snap("BTCUSDT", "1h", start=80.0, end=100.0, pos=0.2, rsi=28.0),
        "1d": _snap("BTCUSDT", "1d", start=80.0, end=100.0, pos=0.8, rsi=50.0),
    }
    sig = evaluate_strategy(snaps, Settings())
    assert sig["direction"] == "LONG"
    assert sig["triggered"] is True
    assert sig["score"] == 3  # 4h fibo + 1h RSI OS + 1d fibo past 0.5


def test_no_trigger_when_rsi_not_extreme():
    snaps = {
        "4h": _snap("BTCUSDT", "4h", start=100.0, end=80.0, pos=0.6, rsi=50.0),
        "1h": _snap("BTCUSDT", "1h", start=100.0, end=80.0, pos=0.6, rsi=72.0),
        "1d": _snap("BTCUSDT", "1d", start=100.0, end=80.0, pos=0.6, rsi=72.0),
    }
    sig = evaluate_strategy(snaps, Settings())
    assert sig["triggered"] is False


def test_long_trigger_requires_position_below_half():
    # prev UP, but position 0.8 (> 0.5) -> no trigger even with oversold RSI
    snaps = {
        "4h": _snap("BTCUSDT", "4h", start=80.0, end=100.0, pos=0.8, rsi=30.0),
        "1h": _snap("BTCUSDT", "1h", start=80.0, end=100.0, pos=0.8, rsi=28.0),
        "1d": _snap("BTCUSDT", "1d", start=80.0, end=100.0, pos=0.8, rsi=28.0),
    }
    sig = evaluate_strategy(snaps, Settings())
    assert sig["direction"] == "LONG"
    assert sig["triggered"] is False


def test_extension_band_trigger():
    snaps = {
        "4h": _snap("BTCUSDT", "4h", start=100.0, end=80.0, pos=1.55, rsi=70.0),
        "1h": _snap("BTCUSDT", "1h", start=100.0, end=80.0, pos=0.4, rsi=72.0),
        "1d": _snap("BTCUSDT", "1d", start=100.0, end=80.0, pos=0.4, rsi=50.0),
    }
    sig = evaluate_strategy(snaps, Settings())
    assert sig["extension"] is True
    assert sig["triggered"] is True
    assert "4h fibo [1.5,1.618]" in sig["confluences"]


def test_extension_out_of_band_no_trigger():
    snaps = {
        "4h": _snap("BTCUSDT", "4h", start=100.0, end=80.0, pos=1.30, rsi=70.0),
        "1h": _snap("BTCUSDT", "1h", start=100.0, end=80.0, pos=0.4, rsi=72.0),
        "1d": _snap("BTCUSDT", "1d", start=100.0, end=80.0, pos=0.4, rsi=50.0),
    }
    sig = evaluate_strategy(snaps, Settings())
    assert sig["extension"] is True
    assert sig["triggered"] is False


def test_flat_phase_no_direction():
    snaps = {"4h": _snap("BTCUSDT", "4h", start=100.0, end=100.0, pos=0.5, rsi=70.0)}
    sig = evaluate_strategy(snaps, Settings())
    assert sig["direction"] is None
    assert sig["triggered"] is False


def test_trigger_alone_counts_4h_fibo_confluence():
    # trigger holds; 1h/1d have no confluences, but the 4h fibo band counts as one
    snaps = {
        "4h": _snap("BTCUSDT", "4h", start=100.0, end=80.0, pos=0.6, rsi=70.0),
        "1h": _snap("BTCUSDT", "1h", start=100.0, end=80.0, pos=0.4, rsi=50.0),
        "1d": _snap("BTCUSDT", "1d", start=100.0, end=80.0, pos=0.4, rsi=50.0),
    }
    sig = evaluate_strategy(snaps, Settings())
    assert sig["triggered"] is True
    assert sig["score"] == 1
    assert sig["confluences"] == ["4h fibo [0.5,0.618]"]


def test_all_confluences_counted():
    snaps = {
        "4h": _snap("BTCUSDT", "4h", start=100.0, end=80.0, pos=0.6, rsi=70.0),
        "1h": _snap("BTCUSDT", "1h", start=100.0, end=80.0, pos=0.6, rsi=72.0),
        "1d": _snap("BTCUSDT", "1d", start=100.0, end=80.0, pos=0.6, rsi=28.0),
    }
    sig = evaluate_strategy(snaps, Settings())
    assert sig["triggered"] is True
    assert sig["score"] == 5  # 4h fibo + 1h RSI + 1h fibo + 1d RSI + 1d fibo


def test_fibo_confluence_reports_range_not_position():
    snaps = {
        "4h": _snap("BTCUSDT", "4h", start=100.0, end=80.0, pos=0.6, rsi=70.0),
        "1h": _snap("BTCUSDT", "1h", start=100.0, end=80.0, pos=1.40, rsi=50.0),
        "1d": _snap("BTCUSDT", "1d", start=100.0, end=80.0, pos=0.60, rsi=50.0),
    }
    sig = evaluate_strategy(snaps, Settings())
    assert "4h fibo [0.5,0.618]" in sig["confluences"]
    assert "1h fibo [1.25,1.5]" in sig["confluences"]
    assert "1d fibo [0.5,0.618]" in sig["confluences"]
    # the raw position value is not shown
    assert all("1.40" not in c and "0.60" not in c for c in sig["confluences"])


def test_make_signal_id_is_deterministic_and_unique_per_candle():
    a = make_signal_id("BTCUSDT", "4h", 1700000000000, "SHORT")
    b = make_signal_id("BTCUSDT", "4h", 1700000000000, "SHORT")
    c = make_signal_id("BTCUSDT", "4h", 1700000000000 + 4 * 3600_000, "SHORT")
    d = make_signal_id("BTCUSDT", "4h", 1700000000000, "LONG")
    assert a == b  # deterministic
    assert a != c  # different 4h candle
    assert a != d  # different direction
    assert len(a) == 12


def test_signal_id_set_when_triggered():
    snaps = {
        "4h": _snap("BTCUSDT", "4h", start=100.0, end=80.0, pos=0.6, rsi=70.0),
        "1h": _snap("BTCUSDT", "1h", start=100.0, end=80.0, pos=0.4, rsi=50.0),
        "1d": _snap("BTCUSDT", "1d", start=100.0, end=80.0, pos=0.4, rsi=50.0),
    }
    sig = evaluate_strategy(snaps, Settings())
    assert sig["id"] == make_signal_id("BTCUSDT", "4h", CANDLE, "SHORT")


def test_format_analysis_line():
    # snapshots are built in asset timeframe order (1h, 4h, 1d)
    snaps = {
        "1h": _snap("BTCUSDT", "1h", start=100.0, end=80.0, pos=0.4, rsi=72.0),
        "4h": _snap("BTCUSDT", "4h", start=100.0, end=80.0, pos=0.6, rsi=70.0),
        "1d": _snap("BTCUSDT", "1d", start=100.0, end=80.0, pos=0.4, rsi=50.0),
    }
    settings = Settings()
    sig = evaluate_strategy(snaps, settings)
    line = format_analysis(snaps, sig, settings)
    assert line == (
        "BTCUSDT @ 100.00: 1h fibo [0.382,0.5] rsi 72.0 | "
        "4h prev=SHORT fibo [0.5,0.618] rsi 70.0 | "
        "1d fibo [0.382,0.5] rsi 50.0 -> SIGNAL SHORT score=2"
    )


def test_format_analysis_respects_price_precision():
    snaps = {
        "1h": _snap("DOGEUSDT", "1h", start=100.0, end=80.0, pos=0.4, rsi=50.0, price=0.123456),
    }
    settings = Settings()
    sig = evaluate_strategy(snaps, settings)
    line = format_analysis(snaps, sig, settings, price_precision=5)
    assert line.startswith("DOGEUSDT @ 0.12346: ")


def test_format_analysis_no_signal():
    snaps = {
        "4h": _snap("BTCUSDT", "4h", start=100.0, end=80.0, pos=0.6, rsi=50.0),
        "1h": _snap("BTCUSDT", "1h", start=100.0, end=80.0, pos=0.4, rsi=50.0),
        "1d": _snap("BTCUSDT", "1d", start=100.0, end=80.0, pos=0.4, rsi=50.0),
    }
    settings = Settings()
    sig = evaluate_strategy(snaps, settings)
    line = format_analysis(snaps, sig, settings)
    assert line.endswith("-> no signal")
    assert "4h prev=SHORT fibo [0.5,0.618] rsi 50.0" in line
