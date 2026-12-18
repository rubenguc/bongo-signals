"""Signal strategy — part 1: the 4h Fibonacci confluence.

The main confluence is: the current price lies within the 4h Fibonacci
retracement zone ``[lower, upper]`` (default 0.618..0.786) of the previous
completed phase.

Direction and other timeframes are intentionally NOT part of this first rule.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..engine import Snapshot

DEFAULT_LOWER = 0.618
DEFAULT_UPPER = 0.786


@dataclass
class Confluence:
    symbol: str
    in_zone: bool
    position: float | None  # ratio of current price within the previous phase
    lower_ratio: float
    upper_ratio: float
    lower_price: float | None  # price of the lower bound
    upper_price: float | None  # price of the upper bound
    current_price: float | None
    prev_phase_direction: int | None  # +1 UP / -1 DOWN (context only)


def evaluate_confluence(
    snapshot: Snapshot,
    current_price: float,
    lower: float = DEFAULT_LOWER,
    upper: float = DEFAULT_UPPER,
) -> Confluence:
    """Evaluate the main confluence for a single timeframe snapshot.

    ``position`` is ``(current_price - prev_phase_end) / (prev_phase_start -
    prev_phase_end)``: 0 = at the pivot where the current phase began, 1 = full
    extension back to the opposite pivot. ``in_zone`` is true when the position
    is within ``[lower, upper]`` (inclusive).
    """
    prev_start = snapshot.prev_phase_start_price
    prev_end = snapshot.prev_phase_end_price

    position: float | None = None
    lower_price: float | None = None
    upper_price: float | None = None
    prev_direction: int | None = None

    if prev_start is not None and prev_end is not None:
        diff = prev_start - prev_end
        if diff != 0:
            position = (current_price - prev_end) / diff
            lower_price = prev_end + diff * lower
            upper_price = prev_end + diff * upper
        if prev_end > prev_start:
            prev_direction = 1  # previous phase was UP
        elif prev_end < prev_start:
            prev_direction = -1  # previous phase was DOWN

    in_zone = position is not None and lower <= position <= upper

    return Confluence(
        symbol=snapshot.symbol,
        in_zone=in_zone,
        position=position,
        lower_ratio=lower,
        upper_ratio=upper,
        lower_price=lower_price,
        upper_price=upper_price,
        current_price=current_price,
        prev_phase_direction=prev_direction,
    )
