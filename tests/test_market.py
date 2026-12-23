"""Tests for market data providers and fallback logic (no network)."""

import asyncio

import pytest

from bongo_signals import market
from bongo_signals.market import _okx_inst_id, _parse_rows, fetch_klines_with


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status = status
        self.text = str(payload) if status != 200 else ""

    async def json(self):
        return self._payload

    async def text(self):
        return self.text


@pytest.fixture(autouse=True)
def _reset_order():
    saved = list(market._provider_order)
    saved_down = dict(market._down_until)
    market._provider_order[:] = list(market.PROVIDERS)
    market._down_until.clear()
    yield
    market._provider_order[:] = saved
    market._down_until.clear()
    market._down_until.update(saved_down)


def _row(ts, close):
    return [str(ts), "1", "2", "0.5", str(close), "10"]


def test_parse_rows_sorts_and_dedupes():
    rows = [_row(2000, 2), _row(1000, 1), _row(2000, 3), _row(3000, 4)]
    bars = _parse_rows(rows)
    assert [b["open_time"] for b in bars] == [1000, 2000, 3000]
    assert bars[1]["close"] == 3.0
    assert bars[0]["high"] == 2.0
    assert bars[0]["low"] == 0.5
    assert bars[0]["volume"] == 10.0


def test_okx_inst_id_mapping():
    assert _okx_inst_id("BTCUSDT") == "BTC-USDT-SWAP"
    assert _okx_inst_id("XAUTUSDT") == "XAUT-USDT"


def test_fallback_skips_failed_provider():
    calls = []

    async def fake_fetch(url):
        calls.append(url)
        if "bybit" in url:
            return FakeResponse("blocked", status=403)
        if "okx" in url:
            return FakeResponse(
                {
                    "code": "0",
                    "data": [
                        [str(2000), "1", "2", "0.5", "2", "10"],
                        [str(1000), "1", "2", "0.5", "1", "10"],
                    ],
                }
            )
        raise AssertionError(f"unexpected url {url}")

    bars = asyncio.run(fetch_klines_with(fake_fetch, "BTCUSDT", "1h", 2))
    assert [b["open_time"] for b in bars] == [1000, 2000]
    assert sum("bybit" in u for u in calls) == 1
    assert sum("okx" in u for u in calls) == 1
    assert market._provider_order[0] == "okx"

    # Next call goes straight to the promoted provider.
    calls.clear()
    asyncio.run(fetch_klines_with(fake_fetch, "BTCUSDT", "1h", 2))
    assert [u for u in calls if "bybit" in u] == []
    assert len(calls) == 1 and "okx" in calls[0]


def test_bitget_daily_second_page_merge():
    market._provider_order[:] = ["bitget"]
    urls = []

    async def fake_fetch(url):
        urls.append(url)
        if "history-candles" in url:
            return FakeResponse({"code": "00000", "data": [_row(1000, 1), _row(2000, 2)]})
        return FakeResponse({"code": "00000", "data": [_row(2000, 2), _row(3000, 3)]})

    bars = asyncio.run(fetch_klines_with(fake_fetch, "BTCUSDT", "1d", 3))
    assert len(urls) == 2
    assert "endTime=2000" in urls[1]
    assert [b["open_time"] for b in bars] == [1000, 2000, 3000]


def test_all_providers_fail_raises():
    async def fake_fetch(url):
        return FakeResponse("down", status=503)

    with pytest.raises(RuntimeError, match="all market data providers failed"):
        asyncio.run(fetch_klines_with(fake_fetch, "BTCUSDT", "1h", 2))


def test_failed_providers_are_cooled_down():
    calls = []

    async def fake_fetch(url):
        calls.append(url)
        return FakeResponse("blocked", status=403)

    with pytest.raises(RuntimeError):
        asyncio.run(fetch_klines_with(fake_fetch, "BTCUSDT", "1h", 2))
    assert len(calls) == len(market.PROVIDERS)

    calls.clear()
    with pytest.raises(RuntimeError):
        asyncio.run(fetch_klines_with(fake_fetch, "BTCUSDT", "4h", 2))
    assert calls == []
