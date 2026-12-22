"""Binance USD-M futures market data via the Workers `fetch` API."""

from __future__ import annotations

BASE_URL = "https://fapi.binance.com"


async def fetch_klines(symbol: str, interval: str, limit: int = 500) -> list[dict]:
    from workers import fetch  # available only in the Workers runtime

    url = f"{BASE_URL}/fapi/v1/klines?symbol={symbol}&interval={interval}&limit={limit}"
    resp = await fetch(url)
    if resp.status != 200:
        raise RuntimeError(f"Binance {resp.status}: {await resp.text()}")
    data = await resp.json()
    return [
        {
            "open_time": int(row[0]),
            "open": float(row[1]),
            "high": float(row[2]),
            "low": float(row[3]),
            "close": float(row[4]),
            "volume": float(row[5]),
        }
        for row in data
    ]


async def fetch_ticker_price(symbol: str) -> float:
    from workers import fetch  # available only in the Workers runtime

    url = f"{BASE_URL}/fapi/v1/ticker/price?symbol={symbol}"
    resp = await fetch(url)
    if resp.status != 200:
        raise RuntimeError(f"Binance {resp.status}: {await resp.text()}")
    data = await resp.json()
    return float(data["price"])
