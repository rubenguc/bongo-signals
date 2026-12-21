"""Tests for the SQLite persistence layer."""

import json

import pandas as pd

from trading_bot.assets import AssetConfig
from trading_bot.engine import Snapshot
from trading_bot.storage import Database


def _db(tmp_path):
    db = Database(tmp_path / "test.db")
    db.init_schema()
    return db


def _klines_df():
    ts = pd.date_range("2026-01-01", periods=3, freq="1h", tz="UTC")
    return pd.DataFrame(
        {
            "timestamp": ts,
            "open": [100.0, 101.0, 102.0],
            "high": [102.0, 103.0, 104.0],
            "low": [99.0, 100.0, 101.0],
            "close": [101.0, 102.0, 103.0],
            "volume": [10.0, 11.0, 12.0],
        }
    )


def _asset():
    return AssetConfig(symbol="BTCUSDT", name="Bitcoin", timeframes=["1h", "4h", "1d"])


def test_upsert_klines_dedupes(tmp_path):
    db = _db(tmp_path)
    df = _klines_df()
    db.upsert_klines("BTCUSDT", "1h", df)
    db.upsert_klines("BTCUSDT", "1h", df)  # same keys -> upsert, no duplicates
    assert db.count_klines("BTCUSDT", "1h") == 3
    db.close()


def test_assets_roundtrip(tmp_path):
    db = _db(tmp_path)
    db.upsert_assets([_asset()])
    row = db.get_asset("BTCUSDT")
    assert row is not None
    assert row["kind"] == "crypto"
    assert json.loads(row["timeframes"]) == ["1h", "4h", "1d"]
    db.close()


def test_snapshot_roundtrip(tmp_path):
    db = _db(tmp_path)
    snap = Snapshot(
        symbol="BTCUSDT",
        interval="1h",
        captured_at=1700000000000,
        phase_direction=1,
        prev_phase_start_price=50000.0,
        prev_phase_start_time=1699990000000,
        prev_phase_end_price=40000.0,
        prev_phase_end_time=1699980000000,
        current_price=45000.0,
        price_position=0.5,
        fibo_levels=[{"ratio": 0.5, "price": 45000.0}],
        pivots=[
            {
                "bar_index": 10,
                "price": 50000.0,
                "direction": 1,
                "timestamp_ms": 1699990000000,
            }
        ],
    )
    db.save_snapshot(snap)
    got = db.latest_snapshot("BTCUSDT", "1h")
    assert got is not None
    assert got["price_position"] == 0.5
    assert got["phase_direction"] == 1
    assert json.loads(got["fibo_levels"]) == [{"ratio": 0.5, "price": 45000.0}]
    assert len(json.loads(got["pivots"])) == 1
    db.close()


def test_latest_snapshot_none_when_empty(tmp_path):
    db = _db(tmp_path)
    assert db.latest_snapshot("BTCUSDT", "1h") is None
    db.close()


def test_record_signal_dedupes(tmp_path):
    db = _db(tmp_path)
    sig_id = "abc123"
    first = db.record_signal(
        sig_id, "BTCUSDT", "4h", 1700000000000, "SHORT", 2, ["1h RSI 72.0 (OB)"]
    )
    second = db.record_signal(
        sig_id, "BTCUSDT", "4h", 1700000000000, "SHORT", 2, ["1h RSI 72.0 (OB)"]
    )
    assert first is True
    assert second is False  # duplicate id ignored
    assert db.signal_exists(sig_id) is True
    assert db.signal_exists("nope") is False
    db.close()
