"""ZigZag pivot detection, ported from the Pine Script `zigzag-pinescript`.

Pine logic (per bar, period = `prd`)::

    ph = ta.highestbars(high, prd) == 0 ? high : na
    pl = ta.lowestbars(low, prd) == 0 ? low : na
    dir := not na(ph) and na(pl) ? 1 : not na(pl) and na(ph) ? -1 : dir

A bar is a high pivot candidate when its `high` is the maximum of the trailing
`period` window; a low pivot candidate when its `low` is the minimum. When the
direction flips a new pivot is added; while the same direction persists the
pivot is *extended* to the new extreme (higher high / lower low). The first
`period - 1` bars are warmup (the window is built from available bars, matching
Pine's `ta.highestbars` / `ta.lowestbars` behavior).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import pandas as pd

_HIGH = 1
_LOW = -1


@dataclass
class Pivot:
    """A swing point: either a peak (direction +1) or a trough (direction -1)."""

    bar_index: int
    price: float
    direction: int  # +1 = high pivot (peak), -1 = low pivot (trough)
    timestamp: datetime | None = None

    @property
    def kind(self) -> str:
        return "HIGH" if self.direction == _HIGH else "LOW"


@dataclass
class Phase:
    """A directional leg between two consecutive pivots."""

    direction: int  # +1 = UP, -1 = DOWN
    start: Pivot
    end: Pivot
    forming: bool = False

    @property
    def pct_change(self) -> float:
        if self.start.price == 0:
            return 0.0
        return (self.end.price - self.start.price) / self.start.price * 100.0


def zigzag_pivots(
    high: pd.Series,
    low: pd.Series,
    period: int,
    timestamps: pd.Series | None = None,
    max_pivots: int = 5,
) -> list[Pivot]:
    """Detect ZigZag pivots. Returns a list of pivots, most recent first.

    Mirrors the Pine `zigzag` array: index 0 is the newest pivot, index 1 the
    previous, etc. At most `max_pivots` pivots are retained (Pine's
    `max_array_size = 10` holds 5 pivots).
    """
    if period < 2:
        raise ValueError("period must be >= 2")
    if len(high) != len(low):
        raise ValueError("high and low must have the same length")

    high = pd.Series(high).reset_index(drop=True).astype(float)
    low = pd.Series(low).reset_index(drop=True).astype(float)
    if timestamps is not None:
        timestamps = pd.Series(timestamps).reset_index(drop=True)

    roll_high = high.rolling(period, min_periods=1).max()
    roll_low = low.rolling(period, min_periods=1).min()
    is_ph = high == roll_high  # current bar is the window high
    is_pl = low == roll_low  # current bar is the window low

    pivots: list[Pivot] = []  # most recent first
    direction = 0

    for i in range(len(high)):
        ph = bool(is_ph.iloc[i])
        pl = bool(is_pl.iloc[i])

        if ph and not pl:
            new_dir = _HIGH
        elif pl and not ph:
            new_dir = _LOW
        else:
            new_dir = direction

        dir_changed = new_dir != direction

        if ph or pl:
            value = float(high.iloc[i]) if new_dir == _HIGH else float(low.iloc[i])
            ts = timestamps.iloc[i] if timestamps is not None else None
            pivot = Pivot(bar_index=i, price=value, direction=new_dir, timestamp=ts)

            if dir_changed or not pivots:
                pivots.insert(0, pivot)
                if len(pivots) > max_pivots:
                    pivots.pop()
            else:
                # Extend the current pivot only when the extreme improves.
                current = pivots[0]
                if (new_dir == _HIGH and value > current.price) or (
                    new_dir == _LOW and value < current.price
                ):
                    pivots[0] = pivot

        direction = new_dir

    return pivots


def build_phases(pivots: list[Pivot]) -> list[Phase]:
    """Reconstruct chronological phases (oldest first) from a pivot list."""
    chronological = list(reversed(pivots))
    phases: list[Phase] = []
    for i in range(len(chronological) - 1):
        start = chronological[i]
        end = chronological[i + 1]
        phases.append(
            Phase(
                direction=end.direction,  # a HIGH pivot ends an UP leg
                start=start,
                end=end,
                forming=(i == len(chronological) - 2),
            )
        )
    return phases
