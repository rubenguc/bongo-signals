"""Market data clients."""

from __future__ import annotations

from .binance import BinanceClient, BinanceError, BinanceFuturesClient

__all__ = ["BinanceClient", "BinanceError", "BinanceFuturesClient", "get_client"]


def get_client(source: str, settings):
    """Return a market-data client for the given source id.

    Implemented: `binance` (spot) and `binance_futures` (USDⓈ-M, includes
    equity perps such as QQQUSDT/SPYUSDT). Each asset declares its `source`
    in the config.
    """
    if source == "binance":
        return BinanceClient(base_url=settings.binance_base_url)
    if source == "binance_futures":
        return BinanceFuturesClient(base_url=settings.binance_futures_base_url)
    raise ValueError(f"unsupported data source: {source!r} (implemented: binance, binance_futures)")
