"""Fibonacci retracement & extension levels, ported from `zigzag-pinescript`.

Pine builds `fibo_ratios` once::

    0.0
    (0.382, 0.500, 0.618, 0.786)   # each optional
    for x in 1..int(maxExtension):
        x, and optionally x+0.25, x+0.50, x+0.618

Levels are computed over the *previous completed phase* and projected from the
pivot where the current phase begins::

    price0 = pivots[1].price   # end of previous phase (= start of current)
    price1 = pivots[2].price   # start of previous phase
    diff   = price1 - price0
    level  = price0 + diff * ratio
"""

from __future__ import annotations

from dataclasses import dataclass

from .zigzag import Pivot


@dataclass
class FiboLevel:
    ratio: float
    price: float


def build_fibo_ratios(
    *,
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
    """Build the ordered Fibonacci ratio list, mirroring the Pine inputs."""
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


def fibo_levels(pivots: list[Pivot], ratios: list[float]) -> list[FiboLevel]:
    """Compute Fibonacci levels from the previous completed phase.

    Requires at least three pivots (Pine: `array.size(zigzag) >= 6`).
    """
    if len(pivots) < 3:
        return []

    price0 = pivots[1].price  # end of previous phase
    price1 = pivots[2].price  # start of previous phase
    diff = price1 - price0

    return [FiboLevel(ratio=ratio, price=price0 + diff * ratio) for ratio in ratios]
