"""Cloudflare Python Worker entrypoint — scheduled strategy tick."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from workers import Response, WorkerEntrypoint

from src.bongo_signals.binance import fetch_klines
from src.bongo_signals.compute import compute_snapshot
from src.bongo_signals.config import ASSETS, Settings
from src.bongo_signals.storage import D1Store
from src.bongo_signals.strategy import evaluate_strategy, fibo_ratios, format_analysis
from src.bongo_signals.telegram import format_signal, send_telegram

_DEV_HOSTS = ("localhost", "127.0.0.1", "::1")


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        url = request.url
        if urlparse(url).path == "/dev/telegram-test":
            return await self._dev_telegram_test(url)
        return Response("bongo-signals worker ok\n")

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
