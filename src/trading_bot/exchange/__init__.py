"""Market data clients."""

from __future__ import annotations

from .binance import BinanceClient, BinanceError

__all__ = ["BinanceClient", "BinanceError", "get_client"]


def get_client(source: str, settings):
    """Return a market-data client for the given source id.

    Currently only `binance` is implemented; stocks/commodities/forex sources
    are added here later (each asset declares its `source` in the config).
    """
    if source == "binance":
        return BinanceClient(base_url=settings.binance_base_url)
    raise ValueError(f"unsupported data source: {source!r} (implemented: binance)")
