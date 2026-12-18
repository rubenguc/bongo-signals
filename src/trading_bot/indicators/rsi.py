"""Relative Strength Index (Wilder) + regular divergence, ported from TradingView.

Core Pine RSI:
    change = ta.change(source)          # source - source[1]
    up     = ta.rma(max(change, 0), length)
    down   = ta.rma(-min(change, 0), length)
    rsi    = down == 0 ? 100 : up == 0 ? 0 : 100 - (100 / (1 + up / down))

`ta.rma` is Wilder's smoothing: the first value is the simple mean of the first
`length` values, then `rma[i] = rma[i-1] + (x[i] - rma[i-1]) / length`.

Divergence (regular bull/bear) matches the Pine logic: pivot highs/lows in RSI
with a lookback window, compared against price pivots. A pivot must be
`range_lower`..`range_upper` bars from the previous one. The signal fires at the
confirmation bar (`lookback_right` bars after the pivot).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def rsi(close, length: int = 14) -> pd.Series:
    """Wilder RSI (SMA-seeded, matching TradingView).

    Returns a Series aligned to `close`; the first `length` bars are NaN.
    """
    if length < 1:
        raise ValueError("length must be >= 1")
    close = pd.Series(close, dtype=float).reset_index(drop=True)

    delta = close.diff().dropna().reset_index(drop=True)  # close[0] has no change
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)

    avg_gain = _wilder_rma(gain.to_numpy(), length)
    avg_loss = _wilder_rma(loss.to_numpy(), length)

    with np.errstate(divide="ignore", invalid="ignore"):
        rs = avg_gain / avg_loss
        out = 100.0 - 100.0 / (1.0 + rs)

    # Pine edge cases: down == 0 -> 100 ; up == 0 (and down != 0) -> 0
    out = np.where(
        avg_loss == 0.0,
        100.0,
        np.where((avg_loss != 0.0) & (avg_gain == 0.0), 0.0, out),
    )

    # prepend the leading NaN (close[0] has no change)
    values = np.concatenate([[np.nan], out])
    return pd.Series(values, index=close.index, name="rsi")


def _wilder_rma(x: np.ndarray, length: int) -> np.ndarray:
    """Wilder's smoothing (RMA): SMA seed, then `rma[i] = rma[i-1] + (x[i]-rma[i-1])/length`."""
    n = len(x)
    out = np.full(n, np.nan)
    if n < length:
        return out
    out[length - 1] = x[:length].mean()
    for i in range(length, n):
        out[i] = out[i - 1] + (x[i] - out[i - 1]) / length
    return out


def detect_divergence(
    rsi_series,
    high,
    low,
    lookback_left: int = 5,
    lookback_right: int = 5,
    range_lower: int = 5,
    range_upper: int = 60,
) -> pd.DataFrame:
    """Detect regular bullish/bearish divergence.

    Returns a DataFrame with boolean columns `bull` and `bear`, aligned to bars.

    - Regular bullish: price makes a lower low while RSI makes a higher low.
    - Regular bearish: price makes a higher high while RSI makes a lower high.
    """
    rsi_s = pd.Series(rsi_series, dtype=float).reset_index(drop=True)
    high_s = pd.Series(high, dtype=float).reset_index(drop=True)
    low_s = pd.Series(low, dtype=float).reset_index(drop=True)
    n = len(rsi_s)

    bull = np.zeros(n, dtype=bool)
    bear = np.zeros(n, dtype=bool)

    pivot_lows = _pivot_indices(rsi_s, lookback_left, lookback_right, "low")
    pivot_highs = _pivot_indices(rsi_s, lookback_left, lookback_right, "high")

    for k in range(1, len(pivot_lows)):
        prev, cur = pivot_lows[k - 1], pivot_lows[k]
        if range_lower <= (cur - prev) <= range_upper:
            if low_s[cur] < low_s[prev] and rsi_s[cur] > rsi_s[prev]:
                bull[cur + lookback_right] = True

    for k in range(1, len(pivot_highs)):
        prev, cur = pivot_highs[k - 1], pivot_highs[k]
        if range_lower <= (cur - prev) <= range_upper:
            if high_s[cur] > high_s[prev] and rsi_s[cur] < rsi_s[prev]:
                bear[cur + lookback_right] = True

    return pd.DataFrame({"bull": bull, "bear": bear})


def latest_divergence(rsi_series, high, low, **kwargs) -> str | None:
    """Return the divergence state at the latest bar: 'bull', 'bear', or None."""
    div = detect_divergence(rsi_series, high, low, **kwargs)
    if div["bull"].iloc[-1]:
        return "bull"
    if div["bear"].iloc[-1]:
        return "bear"
    return None


def _pivot_indices(series: pd.Series, left: int, right: int, kind: str) -> list[int]:
    """Return bar indices of pivot lows/highs (confirmed with `right` bars lag)."""
    window = left + right + 1
    if kind == "low":
        roll = series.rolling(window, center=True, min_periods=window).min()
    else:
        roll = series.rolling(window, center=True, min_periods=window).max()
    is_pivot = (series == roll).fillna(False)
    return list(np.flatnonzero(is_pivot.to_numpy()))
