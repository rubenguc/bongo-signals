"""Wilder RSI + regular divergence, ported from TradingView's RSI indicator.

Core Pine RSI:
    change = ta.change(source)
    up     = ta.rma(max(change, 0), length)
    down   = ta.rma(-min(change, 0), length)
    rsi    = down == 0 ? 100 : up == 0 ? 0 : 100 - (100 / (1 + up / down))

`ta.rma` is Wilder's smoothing: the first value is the simple mean of the first
`length` values, then `rma[i] = rma[i-1] + (x[i] - rma[i-1]) / length`
(SMA-seeded to match TradingView exactly).

Regular divergence: RSI pivot highs/lows (lookback 5/5, gap 5-60 bars) compared
against price pivots. Fires at the confirmation bar (`lookback_right` after the
pivot). Pure Python (no pandas/numpy).
"""

from __future__ import annotations


def rsi(close: list[float], length: int = 14) -> list[float]:
    """Wilder RSI. Returns a list aligned to `close`; first `length` values are NaN."""
    if length < 1:
        raise ValueError("length must be >= 1")
    n = len(close)
    deltas = [close[i] - close[i - 1] for i in range(1, n)]
    gains = [max(d, 0.0) for d in deltas]
    losses = [max(-d, 0.0) for d in deltas]

    avg_gain = _wilder_rma(gains, length)
    avg_loss = _wilder_rma(losses, length)

    out: list[float] = []
    for i in range(len(deltas)):
        ag, al = avg_gain[i], avg_loss[i]
        if ag is None or al is None:
            out.append(float("nan"))
        elif al == 0.0:
            out.append(100.0)
        elif ag == 0.0:
            out.append(0.0)
        else:
            out.append(100.0 - 100.0 / (1.0 + ag / al))

    return [float("nan")] + out  # leading NaN (close[0] has no change)


def _wilder_rma(x: list[float], length: int) -> list[float | None]:
    """Wilder smoothing: SMA seed for the first `length`, then RMA recurrence."""
    n = len(x)
    out: list[float | None] = [None] * n
    if n < length:
        return out
    out[length - 1] = sum(x[:length]) / length
    for i in range(length, n):
        out[i] = out[i - 1] + (x[i] - out[i - 1]) / length  # type: ignore[operator]
    return out


def detect_divergence(
    rsi_series: list[float],
    high: list[float],
    low: list[float],
    lookback_left: int = 5,
    lookback_right: int = 5,
    range_lower: int = 5,
    range_upper: int = 60,
) -> str | None:
    """Return the divergence state at the latest bar: 'bull', 'bear', or None."""
    n = len(rsi_series)
    bull = [False] * n
    bear = [False] * n

    pl = _pivot_indices(rsi_series, lookback_left, lookback_right, "low")
    ph = _pivot_indices(rsi_series, lookback_left, lookback_right, "high")

    for k in range(1, len(pl)):
        prev, cur = pl[k - 1], pl[k]
        if range_lower <= cur - prev <= range_upper:
            if low[cur] < low[prev] and rsi_series[cur] > rsi_series[prev]:
                bull[cur + lookback_right] = True

    for k in range(1, len(ph)):
        prev, cur = ph[k - 1], ph[k]
        if range_lower <= cur - prev <= range_upper:
            if high[cur] > high[prev] and rsi_series[cur] < rsi_series[prev]:
                bear[cur + lookback_right] = True

    if bull[-1]:
        return "bull"
    if bear[-1]:
        return "bear"
    return None


def _pivot_indices(values: list[float], left: int, right: int, kind: str) -> list[int]:
    n = len(values)
    idx: list[int] = []
    for i in range(left, n - right):
        window = values[i - left : i + right + 1]
        v = values[i]
        is_pivot = (v == min(window)) if kind == "low" else (v == max(window))
        if is_pivot:
            idx.append(i)
    return idx
