"""Build a snapshot for one asset × timeframe from OHLC bars (pure Python)."""

from __future__ import annotations

import time

from .indicators import build_fibo_ratios, detect_divergence, fibo_levels, rsi, zigzag_pivots


def compute_snapshot(asset: dict, interval: str, bars: list[dict], settings) -> dict:
    high = [b["high"] for b in bars]
    low = [b["low"] for b in bars]
    close = [b["close"] for b in bars]

    pivots = zigzag_pivots(high, low, settings.zigzag_period, settings.max_pivots)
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
    levels = fibo_levels(pivots, ratios)

    rsi_series = rsi(close, settings.rsi_length)
    rsi_val = rsi_series[-1]
    if rsi_val != rsi_val:  # NaN
        rsi_val = None

    divergence = None
    if settings.divergence_enabled:
        divergence = detect_divergence(rsi_series, high, low)

    current = close[-1]
    prev_end = pivots[1]["price"] if len(pivots) >= 3 else None
    prev_start = pivots[2]["price"] if len(pivots) >= 3 else None
    price_position = None
    if prev_end is not None and prev_start is not None:
        diff = prev_start - prev_end
        if diff != 0:
            price_position = (current - prev_end) / diff

    return {
        "symbol": asset["symbol"],
        "interval": interval,
        "captured_at": int(time.time() * 1000),
        "phase_direction": pivots[0]["direction"] if pivots else None,
        "prev_phase_start_price": prev_start,
        "prev_phase_start_time": None,
        "prev_phase_end_price": prev_end,
        "prev_phase_end_time": None,
        "current_price": current,
        "price_position": price_position,
        "fibo_levels": levels,
        "pivots": pivots,
        "rsi": rsi_val,
        "rsi_divergence": divergence,
        "candle_time": bars[-1]["open_time"],
    }
