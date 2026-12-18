"""Asset configuration model and YAML loader.

Assets are declared in `config/assets.yaml` (see that file for field docs).
The YAML file is the source of truth for *which* assets are tracked.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator

AssetKind = Literal["crypto", "stock", "commodity", "forex", "index", "etf"]

DEFAULT_TIMEFRAMES = ["1h", "4h", "1d"]


class AssetConfig(BaseModel):
    symbol: str
    name: str | None = None
    kind: AssetKind = "crypto"
    source: str = "binance"
    timeframes: list[str] = Field(default_factory=lambda: list(DEFAULT_TIMEFRAMES))
    zigzag_period: int | None = None
    price_precision: int | None = None
    enabled: bool = True

    @field_validator("timeframes")
    @classmethod
    def _normalize_timeframes(cls, value: list[str]) -> list[str]:
        return [tf.strip().lower() for tf in value]

    @field_validator("symbol")
    @classmethod
    def _strip_symbol(cls, value: str) -> str:
        return value.strip()


def load_assets(path: str | Path) -> list[AssetConfig]:
    """Load and validate the assets config file (enabled entries only)."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"assets config not found: {path}")

    data = yaml.safe_load(path.read_text())
    if not isinstance(data, dict) or "assets" not in data:
        raise ValueError(f"assets config must contain an 'assets' list: {path}")

    assets = [AssetConfig.model_validate(entry) for entry in data["assets"]]
    enabled = [a for a in assets if a.enabled]

    keys = [(a.symbol, a.source) for a in enabled]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate (symbol, source) entries in assets config")

    return enabled
