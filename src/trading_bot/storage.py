"""SQLite persistence (D1-portable).

Plain `sqlite3` (stdlib) with a schema that ports to Cloudflare D1, which is
SQLite under the hood. Tables:

- `assets`              — synced copy of the assets config
- `klines`              — OHLCV bars, keyed by (symbol, interval, open_time ms)
- `analysis_snapshots`  — per-timeframe ZigZag/Fibonacci state over time
- `signals`             — uniquely emitted signals (deduped by signal id)
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from .engine import Snapshot

SCHEMA = """
CREATE TABLE IF NOT EXISTS assets (
    symbol          TEXT NOT NULL,
    source          TEXT NOT NULL DEFAULT 'binance',
    name            TEXT,
    kind            TEXT NOT NULL DEFAULT 'crypto',
    timeframes      TEXT NOT NULL DEFAULT '["1h","4h","1d"]',
    zigzag_period   INTEGER,
    price_precision INTEGER,
    enabled         INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (symbol, source)
);

CREATE TABLE IF NOT EXISTS klines (
    symbol    TEXT NOT NULL,
    interval  TEXT NOT NULL,
    open_time INTEGER NOT NULL,   -- unix milliseconds
    open      REAL NOT NULL,
    high      REAL NOT NULL,
    low       REAL NOT NULL,
    close     REAL NOT NULL,
    volume    REAL NOT NULL,
    PRIMARY KEY (symbol, interval, open_time)
);

CREATE TABLE IF NOT EXISTS analysis_snapshots (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol                 TEXT NOT NULL,
    interval               TEXT NOT NULL,
    captured_at            INTEGER NOT NULL,   -- unix milliseconds
    phase_direction        INTEGER,            -- +1 UP, -1 DOWN (current forming phase)
    prev_phase_start_price REAL,
    prev_phase_start_time  INTEGER,
    prev_phase_end_price   REAL,
    prev_phase_end_time    INTEGER,
    current_price          REAL,
    price_position         REAL,               -- ratio within previous phase (0..1, >1 = extension)
    fibo_levels            TEXT,               -- JSON [{ratio, price}]
    pivots                 TEXT,               -- JSON [{bar_index, price, direction, timestamp_ms}]
    rsi                    REAL,
    rsi_divergence         TEXT,               -- 'bull' | 'bear'
    candle_time            INTEGER,            -- open time (unix ms) of the last bar
    UNIQUE (symbol, interval, captured_at)
);

CREATE TABLE IF NOT EXISTS signals (
    id          TEXT PRIMARY KEY,              -- hash of symbol + timeframe + candle + direction
    symbol      TEXT NOT NULL,
    interval    TEXT NOT NULL,
    candle_time INTEGER NOT NULL,              -- open time (unix ms) of the trigger candle
    direction   TEXT NOT NULL,                 -- 'LONG' | 'SHORT'
    score       INTEGER NOT NULL,
    confluences TEXT NOT NULL,                 -- JSON list of confluence strings
    created_at  INTEGER NOT NULL               -- unix milliseconds
);
"""


class Database:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
            self._conn.execute("PRAGMA journal_mode=WAL")

    def init_schema(self) -> None:
        self._conn.executescript(SCHEMA)
        self._migrate()
        self._conn.commit()

    def _migrate(self) -> None:
        """Add columns added after the initial schema (keeps existing DBs working)."""
        cols = {row["name"] for row in self._conn.execute("PRAGMA table_info(analysis_snapshots)")}
        if "rsi" not in cols:
            self._conn.execute("ALTER TABLE analysis_snapshots ADD COLUMN rsi REAL")
        if "rsi_divergence" not in cols:
            self._conn.execute("ALTER TABLE analysis_snapshots ADD COLUMN rsi_divergence TEXT")
        if "candle_time" not in cols:
            self._conn.execute("ALTER TABLE analysis_snapshots ADD COLUMN candle_time INTEGER")

    # ---- assets ----
    def upsert_assets(self, assets: list) -> None:
        rows = [
            (
                a.symbol,
                a.source,
                a.name,
                a.kind,
                json.dumps(a.timeframes),
                a.zigzag_period,
                a.price_precision,
                1 if a.enabled else 0,
            )
            for a in assets
        ]
        self._conn.executemany(
            """INSERT INTO assets
               (symbol, source, name, kind, timeframes, zigzag_period, price_precision, enabled)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT (symbol, source) DO UPDATE SET
                 name = excluded.name,
                 kind = excluded.kind,
                 timeframes = excluded.timeframes,
                 zigzag_period = excluded.zigzag_period,
                 price_precision = excluded.price_precision,
                 enabled = excluded.enabled""",
            rows,
        )
        self._conn.commit()

    def get_asset(self, symbol: str, source: str = "binance") -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM assets WHERE symbol = ? AND source = ?", (symbol, source)
        ).fetchone()
        return dict(row) if row else None

    # ---- klines ----
    def upsert_klines(self, symbol: str, interval: str, df) -> int:
        rows = [
            (
                symbol,
                interval,
                _to_ms(r["timestamp"]),
                float(r["open"]),
                float(r["high"]),
                float(r["low"]),
                float(r["close"]),
                float(r["volume"]),
            )
            for _, r in df.iterrows()
        ]
        self._conn.executemany(
            """INSERT INTO klines
               (symbol, interval, open_time, open, high, low, close, volume)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT (symbol, interval, open_time) DO UPDATE SET
                 open = excluded.open,
                 high = excluded.high,
                 low = excluded.low,
                 close = excluded.close,
                 volume = excluded.volume""",
            rows,
        )
        self._conn.commit()
        return len(rows)

    def count_klines(self, symbol: str, interval: str) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) AS n FROM klines WHERE symbol = ? AND interval = ?",
            (symbol, interval),
        ).fetchone()
        return int(row["n"])

    # ---- snapshots ----
    def save_snapshot(self, snap: Snapshot) -> None:
        self._conn.execute(
            """INSERT INTO analysis_snapshots
               (symbol, interval, captured_at, phase_direction,
                prev_phase_start_price, prev_phase_start_time,
                prev_phase_end_price, prev_phase_end_time,
                current_price, price_position, fibo_levels, pivots, rsi, rsi_divergence,
                candle_time)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT (symbol, interval, captured_at) DO UPDATE SET
                 phase_direction = excluded.phase_direction,
                 prev_phase_start_price = excluded.prev_phase_start_price,
                 prev_phase_start_time = excluded.prev_phase_start_time,
                 prev_phase_end_price = excluded.prev_phase_end_price,
                 prev_phase_end_time = excluded.prev_phase_end_time,
                 current_price = excluded.current_price,
                 price_position = excluded.price_position,
                 fibo_levels = excluded.fibo_levels,
                 pivots = excluded.pivots,
                 rsi = excluded.rsi,
                 rsi_divergence = excluded.rsi_divergence,
                  candle_time = excluded.candle_time""",
            (
                snap.symbol,
                snap.interval,
                snap.captured_at,
                snap.phase_direction,
                snap.prev_phase_start_price,
                snap.prev_phase_start_time,
                snap.prev_phase_end_price,
                snap.prev_phase_end_time,
                snap.current_price,
                snap.price_position,
                json.dumps(snap.fibo_levels),
                json.dumps(snap.pivots),
                snap.rsi,
                snap.rsi_divergence,
                snap.candle_time,
            ),
        )
        self._conn.commit()

    def latest_snapshot(self, symbol: str, interval: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            """SELECT * FROM analysis_snapshots
               WHERE symbol = ? AND interval = ?
               ORDER BY captured_at DESC LIMIT 1""",
            (symbol, interval),
        ).fetchone()
        return dict(row) if row else None

    # ---- signals ----
    def signal_exists(self, signal_id: str) -> bool:
        row = self._conn.execute("SELECT 1 FROM signals WHERE id = ?", (signal_id,)).fetchone()
        return row is not None

    def record_signal(
        self,
        signal_id: str,
        symbol: str,
        interval: str,
        candle_time: int,
        direction: str,
        score: int,
        confluences: list[str],
        created_at: int | None = None,
    ) -> bool:
        """Persist a signal. Returns True if it was newly recorded (deduped)."""
        cur = self._conn.execute(
            """INSERT OR IGNORE INTO signals
               (id, symbol, interval, candle_time, direction, score, confluences, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                signal_id,
                symbol,
                interval,
                candle_time,
                direction,
                score,
                json.dumps(confluences),
                created_at if created_at is not None else int(time.time() * 1000),
            ),
        )
        self._conn.commit()
        return cur.rowcount > 0

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def _to_ms(value) -> int:
    import pandas as pd

    ts = pd.Timestamp(value)
    return int(ts.timestamp() * 1000)
