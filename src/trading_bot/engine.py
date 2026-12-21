"""Analysis engine: load OHLC -> ZigZag -> Fibonacci -> result + snapshot."""

from __future__ import annotations

import time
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


@dataclass
class Snapshot:
    """Persistable per-timeframe state used for the confluence signal."""

    symbol: str
    interval: str
    captured_at: int  # unix ms
    phase_direction: int | None  # +1 UP / -1 DOWN (current forming phase)
    prev_phase_start_price: float | None
    prev_phase_start_time: int | None
    prev_phase_end_price: float | None
    prev_phase_end_time: int | None
    current_price: float | None
    price_position: float | None  # ratio within previous phase
    fibo_levels: list[dict]  # [{ratio, price}]
    pivots: list[dict]  # [{bar_index, price, direction, timestamp_ms}]
    rsi: float | None = None
    rsi_divergence: str | None = None  # "bull" | "bear"
    candle_time: int | None = None  # open time (unix ms) of the last bar in this timeframe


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


def build_snapshot(
    result: AnalysisResult,
    current_price: float,
    captured_at: int | None = None,
    rsi_value: float | None = None,
    divergence: str | None = None,
) -> Snapshot:
    """Derive the persistable snapshot from an AnalysisResult.

    `price_position` is the continuous ratio of where the current price sits
    within the previous phase: 0 = at the phase start (the pivot where the
    current phase begins), 1 = at the opposite pivot (full extension), >1 or
    <0 = beyond. It compares directly to the Fibonacci ratios.
    """
    pivots = result.pivots
    phase_direction = pivots[0].direction if pivots else None

    prev_end = pivots[1] if len(pivots) >= 3 else None  # end of previous phase
    prev_start = pivots[2] if len(pivots) >= 3 else None  # start of previous phase

    price_position: float | None = None
    if prev_end is not None and prev_start is not None:
        diff = prev_start.price - prev_end.price
        if diff != 0:
            price_position = (current_price - prev_end.price) / diff

    return Snapshot(
        symbol=result.symbol,
        interval=result.interval,
        captured_at=captured_at if captured_at is not None else _now_ms(),
        phase_direction=phase_direction,
        prev_phase_start_price=prev_start.price if prev_start else None,
        prev_phase_start_time=_to_ms(prev_start.timestamp) if prev_start else None,
        prev_phase_end_price=prev_end.price if prev_end else None,
        prev_phase_end_time=_to_ms(prev_end.timestamp) if prev_end else None,
        current_price=current_price,
        price_position=price_position,
        fibo_levels=[{"ratio": round(lv.ratio, 3), "price": lv.price} for lv in result.levels],
        pivots=[
            {
                "bar_index": p.bar_index,
                "price": p.price,
                "direction": p.direction,
                "timestamp_ms": _to_ms(p.timestamp),
            }
            for p in pivots
        ],
        rsi=rsi_value,
        rsi_divergence=divergence,
        candle_time=_to_ms(result.last_time) if result.last_time is not None else None,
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


def _now_ms() -> int:
    return int(time.time() * 1000)


def _to_ms(value) -> int | None:
    if value is None:
        return None
    return int(pd.Timestamp(value).timestamp() * 1000)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None
