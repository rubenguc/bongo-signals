"""Runtime configuration for the trading bot.

Mirrors the Pine Script inputs 1:1 so results can be compared with TradingView.
All values can be overridden with environment variables (or a `.env` file).
"""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings backed by environment variables / `.env`."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Market data source
    symbol: str = "BTCUSDT"
    interval: str = "1h"
    limit: int = Field(default=500, ge=1)

    # Binance client
    binance_base_url: str = "https://api.binance.com"
    request_timeout: float = 30.0

    # ZigZag (Pine: prd)
    zigzag_period: int = Field(default=25, ge=2, le=50)
    max_pivots: int = Field(default=5, ge=3)

    # Fibonacci levels (Pine inputs)
    enable_382: bool = True
    enable_500: bool = True
    enable_618: bool = True
    enable_786: bool = True
    enable_ext: bool = True
    max_extension: float = Field(default=3.0, ge=1.0)
    enable_ext_25: bool = True
    enable_ext_50: bool = True
    enable_ext_618: bool = True

    # Level label formatting (Pine: math.round_to_mintick)
    price_precision: int = Field(default=2, ge=0, le=8)


def get_settings() -> Settings:
    """Return a fresh Settings instance (reads env / .env)."""
    return Settings()
