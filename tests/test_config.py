"""Tests for the configuration/asset list."""

from bongo_signals.config import ASSETS, Settings


def test_settings_defaults():
    s = Settings()
    assert s.confluence_timeframe == "4h"
    assert s.zigzag_period == 25
    assert s.trigger_rsi_short == 65.0
    assert s.trigger_rsi_long == 35.0


def test_assets_config():
    symbols = {a["symbol"] for a in ASSETS}
    assert {
        "BTCUSDT",
        "ETHUSDT",
        "DOGEUSDT",
        "QQQUSDT",
        "SPYUSDT",
        "XAUTUSDT",
        "XAGUSDT",
        "CLUSDT",
    } <= symbols
    for a in ASSETS:
        assert a["timeframes"] == ["1h", "4h", "1d"]
        assert a["source"] == "binance_futures"
