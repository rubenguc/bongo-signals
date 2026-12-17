"""Human-readable logging and reporting for ZigZag phases and Fibonacci levels."""

from __future__ import annotations

import logging

from .config import Settings
from .engine import AnalysisResult

logger = logging.getLogger("trading_bot.report")


def log_analysis(result: AnalysisResult) -> None:
    """Log the analysis header and every ZigZag phase."""
    rng = f"{_ts(result.first_time)} -> {_ts(result.last_time)}"
    logger.info(
        "%s %s | period=%d | bars=%d | range=%s",
        result.symbol,
        result.interval,
        result.period,
        result.bars,
        rng,
    )
    for idx, phase in enumerate(result.phases[-3:], start=1):
        direction = "UP" if phase.direction == 1 else "DOWN"
        state = "forming" if phase.forming else "confirmed"
        logger.info(
            "[phase #%d] %s %s %s -> %s",
            idx,
            direction,
            state,
            _price(phase.start.price),
            _price(phase.end.price),
        )
    if not result.phases:
        logger.info("[phase] none detected (need >= 2 pivots)")


def log_fibo(result: AnalysisResult, settings: Settings) -> None:
    """Log the Fibonacci levels computed from the previous completed phase."""
    if not result.levels:
        logger.info("[fibo] not enough pivots to compute levels (need >= 3)")
        return

    prev = result.phases[-2] if len(result.phases) >= 2 else None
    if prev is not None:
        direction = "UP" if prev.direction == 1 else "DOWN"
        logger.info(
            "[fibo] previous phase: %s  %s -> %s  (bar %d -> bar %d)",
            direction,
            _price(prev.start.price),
            _price(prev.end.price),
            prev.start.bar_index,
            prev.end.bar_index,
        )

    precision = settings.price_precision
    for level in result.levels:
        # Pine label: str.tostring(ratio, '#.###') + "(" + round_to_mintick(level) + ")"
        label = f"{level.ratio:.3f}({level.price:.{precision}f})"
        logger.info("[fibo]   %s", label)


def _price(value: float) -> str:
    return f"{value:.2f}"


def _ts(value) -> str:
    if value is None:
        return "?"
    try:
        return value.strftime("%Y-%m-%d %H:%M")
    except AttributeError:
        return str(value)
