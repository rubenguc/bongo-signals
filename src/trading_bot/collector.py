"""Data collection loop: fetch + analyze + store one asset across timeframes."""

from __future__ import annotations

import logging

import pandas as pd

from .config import Settings
from .engine import Snapshot, analyze, build_snapshot
from .indicators.rsi import detect_divergence, rsi
from .storage import Database

logger = logging.getLogger("trading_bot.collector")


def collect_asset(
    asset, settings: Settings, db: Database, client, quiet: bool = False
) -> dict[str, Snapshot]:
    """Fetch, analyze, and persist every timeframe for one asset.

    Returns the fresh snapshots keyed by interval (e.g. ``{"1h": ..., "4h": ...}``).
    When ``quiet`` is set, the per-timeframe "collected" log lines are suppressed
    (used by `check`, which only reports the confluence verdict).
    """
    snapshots: dict[str, Snapshot] = {}
    for tf in asset.timeframes:
        s = settings.model_copy(
            update={
                "symbol": asset.symbol,
                "interval": tf,
                "zigzag_period": asset.zigzag_period or settings.zigzag_period,
                "price_precision": (
                    asset.price_precision
                    if asset.price_precision is not None
                    else settings.price_precision
                ),
            }
        )
        df = client.fetch_klines(asset.symbol, tf, settings.limit)
        db.upsert_klines(asset.symbol, tf, df)
        result = analyze(df, s)

        rsi_series = rsi(df["close"], settings.rsi_length)
        rsi_value = None if pd.isna(rsi_series.iloc[-1]) else float(rsi_series.iloc[-1])
        divergence = None
        if settings.divergence_enabled:
            div_df = detect_divergence(rsi_series, df["high"], df["low"])
            if div_df["bull"].iloc[-1]:
                divergence = "bull"
            elif div_df["bear"].iloc[-1]:
                divergence = "bear"

        snap = build_snapshot(
            result,
            float(df["close"].iloc[-1]),
            rsi_value=rsi_value,
            divergence=divergence,
        )
        db.save_snapshot(snap)
        snapshots[tf] = snap
        if not quiet:
            logger.info(
                "collected %s %s: %d bars, phase=%s pos=%s",
                asset.symbol,
                tf,
                len(df),
                _phase_label(snap.phase_direction),
                _pos_label(snap.price_position),
            )
    return snapshots


def _phase_label(direction: int | None) -> str:
    return {1: "UP", -1: "DOWN"}.get(direction, "?")


def _pos_label(position: float | None) -> str:
    return f"{position:.3f}" if position is not None else "?"
