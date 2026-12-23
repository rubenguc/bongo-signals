"""Signal strategy: 4H trigger + 1H/1D confluence scoring (pure Python).

Snapshots are plain dicts with at least:
    symbol, interval, price_position, rsi, rsi_divergence,
    prev_phase_start_price, prev_phase_end_price, candle_time

Trigger (4H, direction from the previous completed phase):
  - SHORT (prev DOWN): position >= 0.5 fibo and RSI(4H) >= 65
  - LONG  (prev UP):   position <= 0.5 fibo and RSI(4H) <= 35
  - Extension (position > 1.0): fibo condition replaced by bands
    [1.50, 1.618] / [2.50, 2.618]

Confluences (+1 each): the 4H fibo band, plus 1H/1D RSI >= 70 / <= 30 and
1H/1D fibo position >= 0.5. Signal fires when triggered and score >= 1.
"""

from __future__ import annotations

import hashlib

from .indicators import FIBO_MID, build_fibo_ratios, fibo_band

EXTENSION_BANDS = ((1.50, 1.618), (2.50, 2.618))
CONFLUENCE_TIMEFRAMES = ("1h", "1d")


def make_signal_id(symbol: str, timeframe: str, candle_time: int, direction: str) -> str:
    """Deterministic id: sha256(symbol|timeframe|candle_time|direction)[:12]."""
    raw = f"{symbol}|{timeframe}|{candle_time}|{direction}"
    return hashlib.sha256(raw.encode()).hexdigest()[:12]


def evaluate_strategy(snapshots: dict[str, dict], settings) -> dict:
    """Evaluate the strategy for one asset's snapshots (keyed by interval)."""
    tf = settings.confluence_timeframe
    snap4h = snapshots.get(tf)
    symbol = snap4h["symbol"] if snap4h else _first_symbol(snapshots)

    pos4h = snap4h.get("price_position") if snap4h else None
    rsi4h = snap4h.get("rsi") if snap4h else None
    direction = _direction(snap4h) if snap4h else None
    extension = pos4h is not None and pos4h > 1.0
    candle_time = snap4h.get("candle_time") if snap4h else None

    base = {
        "symbol": symbol,
        "direction": direction,
        "triggered": False,
        "score": 0,
        "confluences": [],
        "fibo_4h": None,
        "rsi_4h": rsi4h,
        "extension": extension,
        "candle_time": candle_time,
        "id": None,
    }

    if (
        snap4h is None
        or direction is None
        or not _trigger(direction, pos4h, rsi4h, extension, settings)
    ):
        base["fibo_4h"] = fibo_band(pos4h, fibo_ratios(settings)) if pos4h is not None else None
        return base

    ratios = fibo_ratios(settings)
    confluences = _collect_confluences(snapshots, settings, ratios)
    score = len(confluences)
    sig_id = None
    if score >= 1 and direction and candle_time is not None:
        sig_id = make_signal_id(symbol, tf, candle_time, direction)

    return {
        "symbol": symbol,
        "direction": direction,
        "triggered": score >= 1,
        "score": score,
        "confluences": confluences,
        "fibo_4h": fibo_band(pos4h, ratios) if pos4h is not None else None,
        "rsi_4h": rsi4h,
        "extension": extension,
        "candle_time": candle_time,
        "id": sig_id,
    }


def _direction(snap4h: dict) -> str | None:
    start = snap4h.get("prev_phase_start_price")
    end = snap4h.get("prev_phase_end_price")
    if start is None or end is None:
        return None
    if end < start:
        return "SHORT"
    if end > start:
        return "LONG"
    return None


def _trigger(direction, pos4h, rsi4h, extension, settings) -> bool:
    if pos4h is None or rsi4h is None:
        return False
    if extension:
        if not any(lo <= pos4h <= hi for lo, hi in EXTENSION_BANDS):
            return False
    else:
        if direction == "SHORT" and pos4h < FIBO_MID:
            return False
        if direction == "LONG" and pos4h > FIBO_MID:
            return False
    if direction == "SHORT":
        return rsi4h >= settings.trigger_rsi_short
    return rsi4h <= settings.trigger_rsi_long


def _collect_confluences(snapshots, settings, ratios) -> list[str]:
    out = []
    # The trigger timeframe's fibo band is also counted as a confluence.
    trigger_tf = settings.confluence_timeframe
    trigger_snap = snapshots.get(trigger_tf)
    if trigger_snap and trigger_snap.get("price_position") is not None:
        out.append(f"{trigger_tf} fibo {fibo_band(trigger_snap['price_position'], ratios)}")
    for tf in CONFLUENCE_TIMEFRAMES:
        snap = snapshots.get(tf)
        if not snap:
            continue
        r = snap.get("rsi")
        if r is not None:
            if r >= settings.rsi_overbought:
                out.append(f"{tf} RSI {r:.1f} (OB)")
            elif r <= settings.rsi_oversold:
                out.append(f"{tf} RSI {r:.1f} (OS)")
        pos = snap.get("price_position")
        if pos is not None and pos >= FIBO_MID:
            out.append(f"{tf} fibo {fibo_band(pos, ratios)}")
    return out


def fibo_ratios(settings) -> list[float]:
    return build_fibo_ratios(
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


def format_analysis(
    snapshots: dict[str, dict],
    signal: dict,
    settings,
    ratios: list[float] | None = None,
    price_precision: int = 2,
) -> str:
    """Dev-only per-asset analysis line: price, fibo band + RSI per timeframe, verdict."""
    if ratios is None:
        ratios = fibo_ratios(settings)
    first = next(iter(snapshots.values()), None)
    price = first.get("current_price") if first else None
    price_txt = f"{price:.{price_precision}f}" if price is not None else "?"
    parts = []
    for tf, snap in snapshots.items():
        pos = snap.get("price_position")
        band = fibo_band(pos, ratios) if pos is not None else "?"
        r = snap.get("rsi")
        rsi_txt = f"{r:.1f}" if r is not None else "?"
        extra = ""
        if tf == settings.confluence_timeframe:
            extra = f" prev={_direction(snap) or '?'}"
        parts.append(f"{tf}{extra} fibo {band} rsi {rsi_txt}")
    if signal["triggered"]:
        verdict = f"SIGNAL {signal['direction']} score={signal['score']}"
    else:
        verdict = "no signal"
    return f"{signal['symbol']} @ {price_txt}: " + " | ".join(parts) + f" -> {verdict}"


def _first_symbol(snapshots: dict[str, dict]) -> str:
    return next(iter(snapshots.values()))["symbol"] if snapshots else "?"
