"""Tests for the Binance klines client."""

import pandas as pd

from trading_bot.exchange.binance import BinanceClient

RAW_ROW = [
    1700000000000,  # open_time (ms)
    "40000.0",  # open
    "41000.0",  # high
    "39000.0",  # low
    "40500.0",  # close
    "100.5",  # volume
    1700003599999,  # close_time
    "4050000.0",  # quote_volume
    100,  # trades
    "50.0",  # taker_base_volume
    "2025000.0",  # taker_quote_volume
    "0",  # ignore
]


def test_to_frame_shapes_and_types():
    df = BinanceClient._to_frame([RAW_ROW])
    assert list(df.columns)[:6] == [
        "open_time",
        "open",
        "high",
        "low",
        "close",
        "volume",
    ]
    assert df.loc[0, "open"] == 40000.0
    assert df.loc[0, "high"] == 41000.0
    assert df.loc[0, "low"] == 39000.0
    assert df.loc[0, "close"] == 40500.0
    assert df.loc[0, "volume"] == 100.5
    assert df.loc[0, "open_time"] == pd.Timestamp("2023-11-14 22:13:20+00:00")
    assert df.loc[0, "timestamp"] == df.loc[0, "open_time"]
    assert str(df.loc[0, "open_time"].tzinfo) == "UTC"
