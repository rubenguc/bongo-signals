"""USDT-margined futures OHLCV via the Workers `fetch` API, with provider fallback.

Binance and Bitget block Cloudflare Workers egress (HTTP 403), so Bybit is the
primary source (reachable from the placed fetch region, covers all tracked
symbols). OKX, Bitget and Binance remain as fallbacks; the first working provider
is promoted and failing providers are cooled down to avoid wasting subrequests.
"""

from __future__ import annotations

import time

BITGET_URL = "https://api.bitget.com/api/v2/mix/market/candles"
BITGET_HISTORY_URL = "https://api.bitget.com/api/v2/mix/market/history-candles"
BYBIT_URL = "https://api.bybit.com/v5/market/kline"
OKX_URL = "https://www.okx.com/api/v5/market/candles"
BINANCE_URL = "https://fapi.binance.com/fapi/v1/klines"

BITGET_INTERVALS = {"1h": "1H", "4h": "4H", "1d": "1D"}
BYBIT_INTERVALS = {"1h": "60", "4h": "240", "1d": "D"}
OKX_INTERVALS = {"1h": "1H", "4h": "4H", "1d": "1D"}

# Bitget returns at most 90 daily candles per request; one extra page keeps the
# daily history usable for the ZigZag period without blowing the subrequest cap.
BITGET_DAILY_PAGE = 90
OKX_MAX_LIMIT = 300

PROVIDERS = ("bybit", "okx", "bitget", "binance")
_provider_order = list(PROVIDERS)
# After a failure, skip a provider for a while so one bad tick cannot burn the
# 50-subrequest free-tier limit retrying a blocked exchange for every timeframe.
PROVIDER_COOLDOWN_S = 300
_down_until: dict[str, float] = {}


def _okx_inst_id(symbol: str) -> str:
    """Map a Binance-style symbol to an OKX instrument id."""
    if symbol == "XAUTUSDT":
        return "XAUT-USDT"  # OKX lists XAUT on spot, not as a swap
    return f"{symbol[:-4]}-USDT-SWAP"


def _parse_rows(rows) -> list[dict]:
    """Convert provider OHLCV rows to ascending bars; tolerate any input order."""
    bars: dict[int, dict] = {}
    for row in rows or []:
        ts = int(row[0])
        bars[ts] = {
            "open_time": ts,
            "open": float(row[1]),
            "high": float(row[2]),
            "low": float(row[3]),
            "close": float(row[4]),
            "volume": float(row[5]),
        }
    return [bars[ts] for ts in sorted(bars)]


async def _get_json(fetch, url: str):
    resp = await fetch(url)
    if resp.status != 200:
        raise RuntimeError(f"HTTP {resp.status}: {await resp.text()}")
    return await resp.json()


async def _fetch_bitget(fetch, symbol: str, interval: str, limit: int) -> list[dict]:
    params = (
        f"?symbol={symbol}&productType=usdt-futures"
        f"&granularity={BITGET_INTERVALS[interval]}&limit={limit}"
    )
    data = await _get_json(fetch, BITGET_URL + params)
    if data.get("code") != "00000":
        raise RuntimeError(f"bitget {data.get('code')}: {data.get('msg')}")
    bars = _parse_rows(data.get("data"))
    if interval == "1d" and len(bars) < limit and bars:
        history_url = (
            f"{BITGET_HISTORY_URL}?symbol={symbol}&productType=usdt-futures"
            f"&granularity={BITGET_INTERVALS[interval]}"
            f"&limit={BITGET_DAILY_PAGE}&endTime={bars[0]['open_time']}"
        )
        older = await _get_json(fetch, history_url)
        if older.get("code") == "00000":
            older_bars = _parse_rows(older.get("data"))
            merged = {b["open_time"]: b for b in older_bars + bars}
            bars = [merged[ts] for ts in sorted(merged)]
    return bars


async def _fetch_bybit(fetch, symbol: str, interval: str, limit: int) -> list[dict]:
    url = (
        f"{BYBIT_URL}?category=linear&symbol={symbol}"
        f"&interval={BYBIT_INTERVALS[interval]}&limit={limit}"
    )
    data = await _get_json(fetch, url)
    if data.get("retCode") != 0:
        raise RuntimeError(f"bybit {data.get('retCode')}: {data.get('retMsg')}")
    return _parse_rows((data.get("result") or {}).get("list"))


async def _fetch_okx(fetch, symbol: str, interval: str, limit: int) -> list[dict]:
    url = (
        f"{OKX_URL}?instId={_okx_inst_id(symbol)}"
        f"&bar={OKX_INTERVALS[interval]}&limit={min(limit, OKX_MAX_LIMIT)}"
    )
    data = await _get_json(fetch, url)
    if data.get("code") != "0":
        raise RuntimeError(f"okx {data.get('code')}: {data.get('msg')}")
    return _parse_rows(data.get("data"))


async def _fetch_binance(fetch, symbol: str, interval: str, limit: int) -> list[dict]:
    url = f"{BINANCE_URL}?symbol={symbol}&interval={interval}&limit={limit}"
    data = await _get_json(fetch, url)
    return _parse_rows(data)


_FETCHERS = {
    "bitget": _fetch_bitget,
    "bybit": _fetch_bybit,
    "okx": _fetch_okx,
    "binance": _fetch_binance,
}


async def fetch_klines_with(fetch, symbol: str, interval: str, limit: int = 500) -> list[dict]:
    """Fetch OHLCV bars trying providers in the current preferred order."""
    errors = []
    now = time.time()
    for name in list(_provider_order):
        if _down_until.get(name, 0) > now:
            errors.append(f"{name}: cooling down")
            continue
        try:
            bars = await _FETCHERS[name](fetch, symbol, interval, limit)
        except Exception as exc:  # noqa: BLE001
            _down_until[name] = now + PROVIDER_COOLDOWN_S
            errors.append(f"{name}: {exc}")
            continue
        if not bars:
            _down_until[name] = now + PROVIDER_COOLDOWN_S
            errors.append(f"{name}: empty response")
            continue
        _down_until.pop(name, None)
        if name != _provider_order[0]:
            print(f"market data fallback: {_provider_order[0]} failed, using {name}")
            _provider_order.remove(name)
            _provider_order.insert(0, name)
        return bars[-limit:]
    raise RuntimeError("all market data providers failed: " + "; ".join(errors))


async def fetch_klines(symbol: str, interval: str, limit: int = 500) -> list[dict]:
    from workers import fetch  # available only in the Workers runtime

    return await fetch_klines_with(fetch, symbol, interval, limit)
