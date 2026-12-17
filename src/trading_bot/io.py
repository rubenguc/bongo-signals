"""CSV helpers for kline data (our own exports and TradingView chart exports)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

_TIME_COLUMNS = ("timestamp", "time", "open_time", "date", "datetime")
_OHLC_COLUMNS = ("open", "high", "low", "close")


def save_klines_csv(df: pd.DataFrame, path: Path) -> Path:
    """Write OHLCV data to CSV with an ISO-8601 UTC timestamp column."""
    out = df[["timestamp", "open", "high", "low", "close", "volume"]].copy()
    if pd.api.types.is_datetime64_any_dtype(out["timestamp"]):
        out["timestamp"] = out["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%S%z")
    out.to_csv(path, index=False)
    return path


def load_klines_csv(path: Path) -> pd.DataFrame:
    """Load a kline CSV (ours or TradingView's) into a normalized DataFrame.

    Recognizes time columns `timestamp`/`time`/`open_time`/`date`/`datetime`
    (unix seconds, unix ms, or ISO strings) and requires `open`/`high`/`low`/`close`.
    """
    df = pd.read_csv(path)
    df.columns = [str(c).strip().lower() for c in df.columns]

    time_col = next((c for c in _TIME_COLUMNS if c in df.columns), None)
    if time_col is None:
        raise ValueError(f"CSV has no recognized time column. Columns: {list(df.columns)}")

    missing = set(_OHLC_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"CSV missing OHLC columns: {sorted(missing)}")

    df = df.rename(columns={time_col: "timestamp"})
    df["timestamp"] = _parse_time(df["timestamp"])
    for col in _OHLC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if "volume" in df.columns:
        df["volume"] = pd.to_numeric(df["volume"], errors="coerce")
    else:
        df["volume"] = 0.0

    df = df.dropna(subset=list(_OHLC_COLUMNS)).reset_index(drop=True)
    return df


def _parse_time(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        # Heuristic: values above 1e12 are milliseconds, otherwise seconds.
        unit = "ms" if float(series.max()) > 1e12 else "s"
        return pd.to_datetime(series, unit=unit, utc=True)
    return pd.to_datetime(series, utc=True)
