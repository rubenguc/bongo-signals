"""Fibonacci retracement & extension levels, ported from references/zigzag-pinescript.pine.

Ratios: 0.0, retracements (0.382, 0.5, 0.618, 0.786), then extensions up to
`max_extension` with optional .25/.50/.618 sub-steps.

Levels are computed over the *previous completed phase* and projected from the
pivot where the current phase begins::

    price0 = pivots[1]["price"]   # end of previous phase (= start of current)
    price1 = pivots[2]["price"]   # start of previous phase
    diff   = price1 - price0
    level  = price0 + diff * ratio
"""

from __future__ import annotations

FIBO_MID = 0.5


def build_fibo_ratios(
    enable_382: bool = True,
    enable_500: bool = True,
    enable_618: bool = True,
    enable_786: bool = True,
    enable_ext: bool = True,
    max_extension: float = 3.0,
    enable_ext_25: bool = True,
    enable_ext_50: bool = True,
    enable_ext_618: bool = True,
) -> list[float]:
    """Build the ordered Fibonacci ratio list."""
    ratios: list[float] = [0.0]
    if enable_382:
        ratios.append(0.382)
    if enable_500:
        ratios.append(0.500)
    if enable_618:
        ratios.append(0.618)
    if enable_786:
        ratios.append(0.786)
    if enable_ext:
        for x in range(1, int(max_extension) + 1):
            ratios.append(float(x))
            if enable_ext_25:
                ratios.append(x + 0.25)
            if enable_ext_50:
                ratios.append(x + 0.50)
            if enable_ext_618:
                ratios.append(x + 0.618)
    return ratios


def fibo_levels(pivots: list[dict], ratios: list[float]) -> list[dict]:
    """Compute Fibonacci levels from the previous completed phase (needs >= 3 pivots)."""
    if len(pivots) < 3:
        return []
    price0 = pivots[1]["price"]
    price1 = pivots[2]["price"]
    diff = price1 - price0
    return [{"ratio": r, "price": price0 + diff * r} for r in ratios]


def fibo_band(position: float, ratios: list[float]) -> str:
    """Return the fibo range bracketing `position`, e.g. `[1,1.25]`."""
    for lo, hi in zip(ratios, ratios[1:], strict=False):
        if lo <= position < hi:
            return f"[{_fmt(lo)},{_fmt(hi)}]"
    if ratios and position >= ratios[-1]:
        return f"[{_fmt(ratios[-1])},+inf)"
    if ratios:
        return f"(-inf,{_fmt(ratios[0])}]"
    return f"[{position:.2f}]"


def _fmt(value: float) -> str:
    return f"{value:g}"
