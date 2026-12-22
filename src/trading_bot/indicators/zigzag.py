"""ZigZag pivot detection, ported from the Pine Script at references/zigzag-pinescript.pine.

Pine logic (per bar, period = `prd`)::

    ph = ta.highestbars(high, prd) == 0 ? high : na
    pl = ta.lowestbars(low, prd) == 0 ? low : na
    dir := not na(ph) and na(pl) ? 1 : not na(pl) and na(ph) ? -1 : dir

A bar is a high pivot candidate when its `high` is the max of the trailing
`period` window; a low pivot when its `low` is the min. On a direction flip a
new pivot is added; while the same direction persists the pivot is extended to
the new extreme. Pure Python (no pandas) so it runs in the Workers runtime.
"""

from __future__ import annotations


def zigzag_pivots(
    high: list[float], low: list[float], period: int, max_pivots: int = 5
) -> list[dict]:
    """Detect ZigZag pivots. Returns a list (most recent first) of dicts:
    {"bar_index", "price", "direction"} where direction is +1 (HIGH) / -1 (LOW).
    """
    if period < 2:
        raise ValueError("period must be >= 2")
    if len(high) != len(low):
        raise ValueError("high and low must have the same length")

    n = len(high)
    roll_high = _rolling(high, period, max)
    roll_low = _rolling(low, period, min)
    is_ph = [high[i] == roll_high[i] for i in range(n)]
    is_pl = [low[i] == roll_low[i] for i in range(n)]

    pivots: list[dict] = []
    direction = 0
    for i in range(n):
        ph = is_ph[i]
        pl = is_pl[i]
        if ph and not pl:
            new_dir = 1
        elif pl and not ph:
            new_dir = -1
        else:
            new_dir = direction

        dir_changed = new_dir != direction
        if ph or pl:
            value = high[i] if new_dir == 1 else low[i]
            pivot = {"bar_index": i, "price": value, "direction": new_dir}
            if dir_changed or not pivots:
                pivots.insert(0, pivot)
                if len(pivots) > max_pivots:
                    pivots.pop()
            else:
                cur = pivots[0]
                if (new_dir == 1 and value > cur["price"]) or (
                    new_dir == -1 and value < cur["price"]
                ):
                    pivots[0] = pivot
        direction = new_dir

    return pivots


def _rolling(values: list[float], period: int, op) -> list[float]:
    n = len(values)
    out: list[float] = [0.0] * n
    for i in range(n):
        lo = max(0, i - period + 1)
        out[i] = op(values[lo : i + 1])
    return out
