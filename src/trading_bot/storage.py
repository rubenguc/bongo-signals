"""D1 persistence wrapper for the Python Worker (async, via env.DB binding).

Stores only the current setup: assets, the latest snapshot per asset × timeframe,
and deduped signals (prunable). Schema mirrors migrations/0001_init.sql.
"""

from __future__ import annotations

import json
import time

SCHEMA_STATEMENTS = [
    """CREATE TABLE IF NOT EXISTS assets (
        symbol TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'binance_futures',
        name TEXT, kind TEXT NOT NULL DEFAULT 'crypto',
        timeframes TEXT NOT NULL DEFAULT '["1h","4h","1d"]',
        zigzag_period INTEGER, price_precision INTEGER,
        enabled INTEGER NOT NULL DEFAULT 1, PRIMARY KEY (symbol, source)
    )""",
    """CREATE TABLE IF NOT EXISTS analysis_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT NOT NULL,
        interval TEXT NOT NULL, captured_at INTEGER NOT NULL,
        phase_direction INTEGER, prev_phase_start_price REAL,
        prev_phase_start_time INTEGER, prev_phase_end_price REAL,
        prev_phase_end_time INTEGER, current_price REAL, price_position REAL,
        fibo_levels TEXT, pivots TEXT, rsi REAL, rsi_divergence TEXT,
        candle_time INTEGER, UNIQUE (symbol, interval, captured_at)
    )""",
    """CREATE TABLE IF NOT EXISTS signals (
        id TEXT PRIMARY KEY, symbol TEXT NOT NULL, interval TEXT NOT NULL,
        candle_time INTEGER NOT NULL, direction TEXT NOT NULL, score INTEGER NOT NULL,
        confluences TEXT NOT NULL, created_at INTEGER NOT NULL
    )""",
]


class D1Store:
    def __init__(self, db) -> None:
        self.db = db  # the env.DB binding

    async def init_schema(self) -> None:
        for stmt in SCHEMA_STATEMENTS:
            await self.db.prepare(stmt).run()

    async def upsert_assets(self, assets: list[dict]) -> None:
        for a in assets:
            await (
                self.db.prepare(
                    """INSERT INTO assets
                   (symbol, source, name, kind, timeframes, zigzag_period, price_precision, enabled)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                   ON CONFLICT (symbol, source) DO UPDATE SET
                     name = excluded.name, kind = excluded.kind,
                     timeframes = excluded.timeframes,
                     zigzag_period = excluded.zigzag_period,
                     price_precision = excluded.price_precision""",
                )
                .bind(
                    a["symbol"],
                    a["source"],
                    a.get("name"),
                    a.get("kind", "crypto"),
                    json.dumps(a.get("timeframes", ["1h", "4h", "1d"])),
                    a.get("zigzag_period"),
                    a.get("price_precision"),
                )
                .run()
            )

    async def save_snapshot(self, snap: dict) -> None:
        """Persist the latest snapshot for (symbol, interval) — no history kept."""
        await (
            self.db.prepare("DELETE FROM analysis_snapshots WHERE symbol = ? AND interval = ?")
            .bind(snap["symbol"], snap["interval"])
            .run()
        )
        await (
            self.db.prepare(
                """INSERT INTO analysis_snapshots
               (symbol, interval, captured_at, phase_direction,
                prev_phase_start_price, prev_phase_start_time,
                prev_phase_end_price, prev_phase_end_time,
                current_price, price_position, fibo_levels, pivots, rsi, rsi_divergence,
                candle_time)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
            )
            .bind(
                snap["symbol"],
                snap["interval"],
                snap["captured_at"],
                snap["phase_direction"],
                snap["prev_phase_start_price"],
                snap["prev_phase_start_time"],
                snap["prev_phase_end_price"],
                snap["prev_phase_end_time"],
                snap["current_price"],
                snap["price_position"],
                json.dumps(snap["fibo_levels"]),
                json.dumps(snap["pivots"]),
                snap["rsi"],
                snap["rsi_divergence"],
                snap["candle_time"],
            )
            .run()
        )

    async def signal_exists(self, signal_id: str) -> bool:
        row = await self.db.prepare("SELECT 1 FROM signals WHERE id = ?").bind(signal_id).first()
        return row is not None

    async def record_signal(self, signal_id: str, signal: dict, timeframe: str) -> bool:
        """Persist a signal if new. Returns True when it was newly recorded."""
        if await self.signal_exists(signal_id):
            return False
        await (
            self.db.prepare(
                """INSERT OR IGNORE INTO signals
               (id, symbol, interval, candle_time, direction, score, confluences, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)"""
            )
            .bind(
                signal_id,
                signal["symbol"],
                timeframe,
                signal.get("candle_time") or 0,
                signal.get("direction") or "",
                signal["score"],
                json.dumps(signal["confluences"]),
                int(time.time() * 1000),
            )
            .run()
        )
        return True
