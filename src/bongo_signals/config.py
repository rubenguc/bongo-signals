"""Configuration: settings + tracked assets (single source of truth).

Kept as plain Python so it bundles into the Cloudflare Worker (no YAML/pydantic).
Each asset: symbol, name, kind, source, timeframes, price_precision.
ZigZag period is global (`Settings.zigzag_period`, default 25).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Settings:
    confluence_timeframe: str = "4h"
    zigzag_period: int = 25
    max_pivots: int = 5
    limit: int = 500
    rsi_length: int = 14
    rsi_overbought: float = 70.0
    rsi_oversold: float = 30.0
    trigger_rsi_short: float = 65.0
    trigger_rsi_long: float = 35.0
    divergence_enabled: bool = True
    # Fibonacci toggles (Pine inputs)
    enable_382: bool = True
    enable_500: bool = True
    enable_618: bool = True
    enable_786: bool = True
    enable_ext: bool = True
    max_extension: float = 3.0
    enable_ext_25: bool = True
    enable_ext_50: bool = True
    enable_ext_618: bool = True


# Add coins here. All tracked assets are USDT-margined perpetual futures; market.py
# fetches them from Bitget (primary, Cloudflare-hosted) with Bybit/OKX/Binance fallbacks.
ASSETS = [
    {
        "symbol": "BTCUSDT",
        "name": "Bitcoin",
        "kind": "crypto",
        "source": "bitget_futures",
        "timeframes": ["1h", "4h", "1d"],
        "price_precision": 2,
    },
    {
        "symbol": "ETHUSDT",
        "name": "Ethereum",
        "kind": "crypto",
        "source": "bitget_futures",
        "timeframes": ["1h", "4h", "1d"],
        "price_precision": 2,
    },
    {
        "symbol": "DOGEUSDT",
        "name": "Dogecoin",
        "kind": "crypto",
        "source": "bitget_futures",
        "timeframes": ["1h", "4h", "1d"],
        "price_precision": 5,
    },
    {
        "symbol": "QQQUSDT",
        "name": "Nasdaq 100 (QQQ)",
        "kind": "etf",
        "source": "bitget_futures",
        "timeframes": ["1h", "4h", "1d"],
        "price_precision": 2,
    },
    {
        "symbol": "SPYUSDT",
        "name": "S&P 500 (SPY)",
        "kind": "etf",
        "source": "bitget_futures",
        "timeframes": ["1h", "4h", "1d"],
        "price_precision": 2,
    },
    {
        "symbol": "XAUTUSDT",
        "name": "Gold (XAUT)",
        "kind": "commodity",
        "source": "bitget_futures",
        "timeframes": ["1h", "4h", "1d"],
        "price_precision": 2,
    },
    {
        "symbol": "XAGUSDT",
        "name": "Silver (XAG)",
        "kind": "commodity",
        "source": "bitget_futures",
        "timeframes": ["1h", "4h", "1d"],
        "price_precision": 4,
    },
    {
        "symbol": "CLUSDT",
        "name": "Crude Oil (CL)",
        "kind": "commodity",
        "source": "bitget_futures",
        "timeframes": ["1h", "4h", "1d"],
        "price_precision": 5,
    },
]
