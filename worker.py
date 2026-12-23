"""Cloudflare Python Worker entrypoint — scheduled strategy tick."""

from __future__ import annotations

import hmac
import json
from urllib.parse import parse_qs, urlparse

from workers import Response, WorkerEntrypoint

from src.bongo_signals.compute import compute_snapshot
from src.bongo_signals.config import ASSETS, Settings
from src.bongo_signals.market import fetch_klines
from src.bongo_signals.storage import D1Store
from src.bongo_signals.strategy import evaluate_strategy, fibo_ratios, format_analysis
from src.bongo_signals.telegram import format_signal, send_telegram

_DEV_HOSTS = ("localhost", "127.0.0.1", "::1")

_PROBE_TARGETS = {
    "bybit": "https://api.bybit.com/v5/market/time",
    "bitget": "https://api.bitget.com/api/v2/public/time",
    "okx": "https://www.okx.com/api/v5/public/time",
    "binance_fapi": "https://fapi.binance.com/fapi/v1/ping",
    "coinbase": "https://api.coinbase.com/v2/time",
    "kraken": "https://api.kraken.com/0/public/Time",
    "yahoo": "https://query1.finance.yahoo.com/v8/finance/chart/QQQ?interval=1d&range=5d",
}


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        path = urlparse(request.url).path
        if path == "/internal/tick":
            return await self._internal_tick(request)
        if path == "/dev/telegram-test":
            return await self._dev_telegram_test(request.url)
        if path == "/dev/market-probe":
            return await self._market_probe()
        return Response("bongo-signals worker ok\n")

    async def _internal_tick(self, request):
        """Tick endpoint invoked through the SELF service binding (placed region)."""
        expected = getattr(self.env, "TELEGRAM_BOT_TOKEN", "") or ""
        got = request.headers.get("x-tick-auth") or ""
        if request.headers.get("x-internal-tick") != "1":
            return Response("not found\n", status=404)
        if expected:
            if not got or not hmac.compare_digest(got, expected):
                return Response("not found\n", status=404)
        elif request.headers.get("cf-connecting-ip"):
            return Response("not found\n", status=404)
        await self._run_tick()
        return Response("tick ok\n")

    async def _market_probe(self):
        """Temporary diagnostic: provider reachability from the placed data center."""
        from workers import fetch

        results = {}
        for name, target in _PROBE_TARGETS.items():
            try:
                resp = await fetch(target)
                body = (await resp.text())[:120].replace("\n", " ")
                results[name] = f"{resp.status} {body}"
            except Exception as exc:  # noqa: BLE001
                results[name] = f"ERR {exc}"
        return Response(json.dumps(results) + "\n")

    async def _dev_telegram_test(self, url: str):
        """Dev-only Telegram test (local `wrangler dev` hostnames only)."""
        parsed = urlparse(url)
        if parsed.hostname not in _DEV_HOSTS:
            return Response("not found\n", status=404)

        token = getattr(self.env, "TELEGRAM_BOT_TOKEN", "") or ""
        chat = getattr(self.env, "TELEGRAM_CHAT_ID", "") or ""
        if not token or not chat:
            return Response(
                "telegram not configured (set TELEGRAM_BOT_TOKEN / "
                "TELEGRAM_CHAT_ID in .dev.vars)\n",
                status=400,
            )

        text = (parse_qs(parsed.query).get("text") or [None])[0] or format_signal(
            {
                "symbol": "DEV-TEST",
                "direction": "LONG",
                "score": 1,
                "confluences": ["dev connectivity test"],
            }
        )
        result = await send_telegram(token, chat, text)
        ok = result == "sent"
        return Response(f"{result}\n", status=200 if ok else 502)

    async def scheduled(self, controller, env, ctx):
        # Scheduled handlers run on arbitrary machines regardless of placement; route the
        # work through the SELF binding so the fetch handler runs in the placed region.
        token = getattr(self.env, "TELEGRAM_BOT_TOKEN", "") or ""
        headers = {"x-internal-tick": "1"}
        if token:
            headers["x-tick-auth"] = token
        response = await self.env.SELF.fetch(
            "https://bongo-signals.internal/internal/tick",
            method="POST",
            headers=headers,
        )
        if response.status != 200:
            print(f"tick dispatch failed: HTTP {response.status}: {await response.text()}")

    async def _run_tick(self):
        settings = Settings()
        # `self.env` is the wrapped binding env (the positional `env` arg can be None locally).
        store = D1Store(self.env.DB)
        await store.init_schema()
        await store.upsert_assets(ASSETS)

        token = getattr(self.env, "TELEGRAM_BOT_TOKEN", "") or ""
        chat = getattr(self.env, "TELEGRAM_CHAT_ID", "") or ""
        dev_logs = str(getattr(self.env, "DEV_LOGS", "") or "").lower() in ("1", "true", "yes")
        ratios = fibo_ratios(settings)
        new_signals = 0

        for asset in ASSETS:
            snapshots = {}
            for tf in asset["timeframes"]:
                try:
                    bars = await fetch_klines(asset["symbol"], tf, settings.limit)
                except Exception as exc:  # noqa: BLE001
                    print(f"fetch failed {asset['symbol']} {tf}: {exc}")
                    continue
                snap = compute_snapshot(asset, tf, bars, settings)
                await store.save_snapshot(snap)
                snapshots[tf] = snap

            signal = evaluate_strategy(snapshots, settings)
            if dev_logs:
                print(
                    format_analysis(
                        snapshots,
                        signal,
                        settings,
                        ratios,
                        price_precision=asset.get("price_precision", 2),
                    )
                )
            if signal["triggered"] and signal["id"]:
                if await store.record_signal(signal["id"], signal, settings.confluence_timeframe):
                    new_signals += 1
                    print(
                        f"SIGNAL {signal['symbol']} {signal['direction']} score={signal['score']}"
                    )
                    if token and chat:
                        await send_telegram(token, chat, format_signal(signal))

        print(f"tick done: new_signals={new_signals}")
