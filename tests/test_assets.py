"""Tests for the assets config loader."""

from pathlib import Path

import pytest

from trading_bot.assets import load_assets

SHIPPED_CONFIG = Path(__file__).resolve().parent.parent / "config" / "assets.yaml"


def test_load_assets_from_yaml(tmp_path):
    p = tmp_path / "assets.yaml"
    p.write_text(
        """
assets:
  - symbol: BTCUSDT
    name: Bitcoin
    kind: crypto
    source: binance
    timeframes: [1h, 4h, 1D]
  - symbol: ETHUSDT
    source: binance
    timeframes: [4h]
    enabled: false
"""
    )
    assets = load_assets(p)
    assert len(assets) == 1  # ETH is disabled
    btc = assets[0]
    assert btc.symbol == "BTCUSDT"
    assert btc.kind == "crypto"
    assert btc.timeframes == ["1h", "4h", "1d"]  # normalized to lowercase
    assert btc.zigzag_period is None  # falls back to global default (25)


def test_load_assets_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_assets(tmp_path / "nope.yaml")


def test_load_assets_missing_list(tmp_path):
    p = tmp_path / "a.yaml"
    p.write_text("foo: bar\n")
    with pytest.raises(ValueError):
        load_assets(p)


def test_duplicate_symbols_rejected(tmp_path):
    p = tmp_path / "a.yaml"
    p.write_text("assets:\n  - symbol: BTCUSDT\n  - symbol: BTCUSDT\n")
    with pytest.raises(ValueError):
        load_assets(p)


def test_shipped_assets_config_is_valid():
    assets = load_assets(SHIPPED_CONFIG)
    symbols = {a.symbol for a in assets}
    assert {"BTCUSDT", "ETHUSDT", "DOGEUSDT", "QQQUSDT", "SPYUSDT"} <= symbols
    for a in assets:
        assert a.timeframes == ["1h", "4h", "1d"]
    qqq = next(a for a in assets if a.symbol == "QQQUSDT")
    assert qqq.source == "binance_futures"
    assert qqq.kind == "etf"
    for symbol in ("BTCUSDT", "ETHUSDT", "DOGEUSDT"):
        assert next(a for a in assets if a.symbol == symbol).source == "binance_futures"
