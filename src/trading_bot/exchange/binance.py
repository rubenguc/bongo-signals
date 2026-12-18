"""Binance public market-data client (spot klines).

Uses the public REST endpoint directly via `httpx` — no API key is required for
market data. Swap the base URL (e.g. the `data-api.binance.vision` mirror) via
`BINANCE_BASE_URL` if `api.binance.com` is unreachable from your region.
"""

from __future__ import annotations

import httpx
import pandas as pd

KLINE_COLUMNS = [
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_volume",
    "trades",
    "taker_base_volume",
    "taker_quote_volume",
    "ignore",
]


class BinanceError(RuntimeError):
    """Raised when Binance returns an error or an unexpected payload."""


class BinanceClient:
    def __init__(
        self,
        base_url: str = "https://api.binance.com",
        klines_path: str = "/api/v3/klines",
        ticker_path: str = "/api/v3/ticker/price",
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._klines_path = klines_path
        self._ticker_path = ticker_path

    def fetch_klines(
        self, symbol: str = "BTCUSDT", interval: str = "1h", limit: int = 500
    ) -> pd.DataFrame:
        """Fetch the latest `limit` klines and return a normalized DataFrame."""
        url = f"{self._base_url}{self._klines_path}"
        params = {"symbol": symbol, "interval": interval, "limit": limit}
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(url, params=params)
        if resp.status_code != 200:
            raise BinanceError(f"Binance returned {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        if not isinstance(data, list) or not data:
            raise BinanceError(f"Unexpected response shape: {data!r}")
        return self._to_frame(data)

    def fetch_ticker_price(self, symbol: str = "BTCUSDT") -> float:
        """Fetch the latest trade price for a symbol (the live 'current price')."""
        url = f"{self._base_url}{self._ticker_path}"
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(url, params={"symbol": symbol})
        if resp.status_code != 200:
            raise BinanceError(f"Binance returned {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        price = data.get("price") if isinstance(data, dict) else None
        if price is None:
            raise BinanceError(f"No price in ticker response: {data!r}")
        return float(price)

    @staticmethod
    def _to_frame(rows: list) -> pd.DataFrame:
        """Convert raw Binance kline rows into a typed DataFrame."""
        df = pd.DataFrame(rows, columns=KLINE_COLUMNS)
        for col in ("open", "high", "low", "close", "volume", "quote_volume"):
            df[col] = df[col].astype(float)
        df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
        df["close_time"] = pd.to_datetime(df["close_time"], unit="ms", utc=True)
        df["timestamp"] = df["open_time"]
        return df


class BinanceFuturesClient(BinanceClient):
    """Binance USDⓈ-M futures public market data (includes equity perps like QQQUSDT)."""

    def __init__(self, base_url: str = "https://fapi.binance.com") -> None:
        super().__init__(
            base_url=base_url,
            klines_path="/fapi/v1/klines",
            ticker_path="/fapi/v1/ticker/price",
        )
