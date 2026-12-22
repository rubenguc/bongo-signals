"""Refined confluence strategy: 4H trigger + 1H/1D confluence scoring.

Rules (thresholds configurable via Settings):

Trigger (4H, direction from the previous completed phase):
  - SHORT (previous phase DOWN): price retraced past the 0.5 fibo
    (position >= 0.5) and RSI(4H) >= trigger_rsi_short (65).
  - LONG (previous phase UP): price retraced no further than 0.5
    (position <= 0.5) and RSI(4H) <= trigger_rsi_long (35).
  - Extension: when the 4H position exceeds the 100% level (> 1.0), the fibo
    condition is replaced by the extension bands [1.50, 1.618] / [2.50, 2.618].

Confluences (+1 each):
  - 1H RSI >= overbought (70) or <= oversold (30).
  - 1H position past the 0.5 fibo.
  - 1D RSI >= overbought (70) or <= oversold (30).
  - 1D position past the 0.5 fibo.

A signal fires when the trigger holds AND at least one confluence is present.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from ..engine import Snapshot
from ..indicators.fibo import build_fibo_ratios

EXTENSION_BANDS: tuple[tuple[float, float], ...] = ((1.50, 1.618), (2.50, 2.618))
FIBO_MID = 0.5
CONFLUENCE_TIMEFRAMES = ("1h", "1d")


@dataclass
class Signal:
    symbol: str
    direction: str | None  # "LONG" | "SHORT" | None
    triggered: bool
    score: int
    confluences: list[str] = field(default_factory=list)
    pos_4h: float | None = None
    rsi_4h: float | None = None
    fibo_4h: str | None = None  # fibo range band of the 4H candle (e.g. "[1,1.25]")
    extension: bool = False
    candle_time: int | None = None  # open time (unix ms) of the trigger candle
    id: str | None = None  # deterministic hash for dedupe


def make_signal_id(symbol: str, timeframe: str, candle_time: int, direction: str) -> str:
    """Deterministic, unique id for a signal: hash of symbol + timeframe + candle + direction."""
    raw = f"{symbol}|{timeframe}|{candle_time}|{direction}"
    return hashlib.sha256(raw.encode()).hexdigest()[:12]


def evaluate_strategy(snapshots: dict[str, Snapshot], settings) -> Signal:
    """Evaluate the refined strategy for one asset's snapshots (keyed by interval)."""
    snap4h = snapshots.get(settings.confluence_timeframe)
    symbol = snap4h.symbol if snap4h is not None else _first_symbol(snapshots)

    pos4h = snap4h.price_position if snap4h is not None else None
    rsi4h = snap4h.rsi if snap4h is not None else None
    direction = _direction(snap4h) if snap4h is not None else None
    extension = pos4h is not None and pos4h > 1.0
    candle_time = snap4h.candle_time if snap4h is not None else None
    ratios = _fibo_ratios(settings)
    fibo_4h = _fibo_band(pos4h, ratios) if pos4h is not None else None

    if (
        snap4h is None
        or direction is None
        or not _trigger(direction, pos4h, rsi4h, extension, settings)
    ):
        return Signal(
            symbol=symbol,
            direction=direction,
            triggered=False,
            score=0,
            pos_4h=pos4h,
            rsi_4h=rsi4h,
            fibo_4h=fibo_4h,
            extension=extension,
            candle_time=candle_time,
        )

    confluences = _collect_confluences(snapshots, settings, ratios)
    score = len(confluences)
    sig_id = None
    if score >= 1 and direction is not None and candle_time is not None:
        sig_id = make_signal_id(symbol, settings.confluence_timeframe, candle_time, direction)

    return Signal(
        symbol=symbol,
        direction=direction,
        triggered=score >= 1,
        score=score,
        confluences=confluences,
        pos_4h=pos4h,
        rsi_4h=rsi4h,
        fibo_4h=fibo_4h,
        extension=extension,
        candle_time=candle_time,
        id=sig_id,
    )


def _direction(snap4h: Snapshot) -> str | None:
    """Direction from the previous completed phase: DOWN -> SHORT, UP -> LONG."""
    start = snap4h.prev_phase_start_price
    end = snap4h.prev_phase_end_price
    if start is None or end is None:
        return None
    if end < start:
        return "SHORT"  # previous phase was DOWN
    if end > start:
        return "LONG"  # previous phase was UP
    return None


def _trigger(
    direction: str, pos4h: float | None, rsi4h: float | None, extension: bool, settings
) -> bool:
    if pos4h is None or rsi4h is None:
        return False

    if extension:
        if not _in_extension_band(pos4h):
            return False
    else:
        if direction == "SHORT" and pos4h < FIBO_MID:
            return False
        if direction == "LONG" and pos4h > FIBO_MID:
            return False

    if direction == "SHORT":
        return rsi4h >= settings.trigger_rsi_short
    return rsi4h <= settings.trigger_rsi_long


def _in_extension_band(pos: float) -> bool:
    return any(lo <= pos <= hi for lo, hi in EXTENSION_BANDS)


def _collect_confluences(
    snapshots: dict[str, Snapshot], settings, ratios: list[float] | None = None
) -> list[str]:
    out: list[str] = []
    if ratios is None:
        ratios = _fibo_ratios(settings)
    # The trigger timeframe's fibo band is also counted as a confluence.
    trigger_tf = settings.confluence_timeframe
    trigger_snap = snapshots.get(trigger_tf)
    if trigger_snap is not None and trigger_snap.price_position is not None:
        out.append(f"{trigger_tf} fibo {_fibo_band(trigger_snap.price_position, ratios)}")
    for tf in CONFLUENCE_TIMEFRAMES:
        snap = snapshots.get(tf)
        if snap is None:
            continue
        if snap.rsi is not None:
            if snap.rsi >= settings.rsi_overbought:
                out.append(f"{tf} RSI {snap.rsi:.1f} (OB)")
            elif snap.rsi <= settings.rsi_oversold:
                out.append(f"{tf} RSI {snap.rsi:.1f} (OS)")
        if snap.price_position is not None and snap.price_position >= FIBO_MID:
            band = _fibo_band(snap.price_position, ratios)
            out.append(f"{tf} fibo {band}")
    return out


def _fibo_ratios(settings) -> list[float]:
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


def _fibo_band(position: float, ratios: list[float]) -> str:
    """Return the fibo range bracketing `position`, e.g. `[1,1.25]`."""
    for lo, hi in zip(ratios, ratios[1:], strict=False):
        if lo <= position < hi:
            return f"[{_fmt_ratio(lo)},{_fmt_ratio(hi)}]"
    if ratios and position >= ratios[-1]:
        return f"[{_fmt_ratio(ratios[-1])},+inf)"
    if ratios:
        return f"(-inf,{_fmt_ratio(ratios[0])}]"
    return f"[{position:.2f}]"


def _fmt_ratio(value: float) -> str:
    return f"{value:g}"


def _first_symbol(snapshots: dict[str, Snapshot]) -> str:
    return next(iter(snapshots.values())).symbol if snapshots else "?"
