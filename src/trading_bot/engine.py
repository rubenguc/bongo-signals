"""Analysis engine: load OHLC -> ZigZag -> Fibonacci -> result."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from .config import Settings
from .indicators.fibo import FiboLevel, build_fibo_ratios, fibo_levels
from .indicators.zigzag import Phase, Pivot, build_phases, zigzag_pivots


@dataclass
class AnalysisResult:
    symbol: str
    interval: str
    period: int
    bars: int
    first_time: datetime | None
    last_time: datetime | None
    pivots: list[Pivot]  # newest first
    phases: list[Phase]  # oldest first
    ratios: list[float]
    levels: list[FiboLevel]  # empty if fewer than 3 pivots


def analyze(df: pd.DataFrame, settings: Settings) -> AnalysisResult:
    """Run the ZigZag + Fibonacci pipeline over a kline DataFrame."""
    high = df["high"]
    low = df["low"]
    ts_col = "timestamp" if "timestamp" in df.columns else "open_time"
    timestamps = df[ts_col]

    pivots = zigzag_pivots(high, low, settings.zigzag_period, timestamps, settings.max_pivots)
    phases = build_phases(pivots)
    ratios = build_fibo_ratios(
        enable_382=settings.enable_382,
        enable_500=settings.enable_500,
        enable_618=settings.enable_618,
        enable_786=settings.enable_786,
        enable_ext=settings.enable_ext,
        max_extension=settings.max_extension,
        enable_ext_25=settings.enable_ext_25,
        enable_ext_50=settings.enable_ext_50,
        enable_ext_618=settings.enable_ext_618,
    )
    levels = fibo_levels(pivots, ratios) if len(pivots) >= 3 else []

    first_time = timestamps.iloc[0] if len(timestamps) else None
    last_time = timestamps.iloc[-1] if len(timestamps) else None

    return AnalysisResult(
        symbol=settings.symbol,
        interval=settings.interval,
        period=settings.zigzag_period,
        bars=len(df),
        first_time=first_time,
        last_time=last_time,
        pivots=pivots,
        phases=phases,
        ratios=ratios,
        levels=levels,
    )


def result_to_dict(result: AnalysisResult, settings: Settings) -> dict:
    """Serialize an AnalysisResult to JSON-friendly plain dicts."""
    return {
        "symbol": result.symbol,
        "interval": result.interval,
        "period": result.period,
        "bars": result.bars,
        "first_time": _iso(result.first_time),
        "last_time": _iso(result.last_time),
        "pivots": [
            {
                "bar_index": p.bar_index,
                "price": p.price,
                "direction": p.direction,
                "kind": p.kind,
                "timestamp": _iso(p.timestamp),
            }
            for p in result.pivots
        ],
        "phases": [
            {
                "direction": ph.direction,
                "forming": ph.forming,
                "pct_change": ph.pct_change,
                "start": {
                    "bar_index": ph.start.bar_index,
                    "price": ph.start.price,
                    "timestamp": _iso(ph.start.timestamp),
                },
                "end": {
                    "bar_index": ph.end.bar_index,
                    "price": ph.end.price,
                    "timestamp": _iso(ph.end.timestamp),
                },
            }
            for ph in result.phases
        ],
        "fibo": [
            {
                "ratio": round(lv.ratio, 3),
                "price": round(lv.price, settings.price_precision),
            }
            for lv in result.levels
        ],
    }


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None
