"""Cloudflare Python Worker entrypoint — scheduled strategy tick."""

from __future__ import annotations

from workers import Response, WorkerEntrypoint

from src.trading_bot.binance import fetch_klines
from src.trading_bot.compute import compute_snapshot
from src.trading_bot.config import ASSETS, Settings
from src.trading_bot.storage import D1Store
from src.trading_bot.strategy import evaluate_strategy
from src.trading_bot.telegram import format_signal, send_telegram


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        return Response("trading-bot worker ok\n")

    async def scheduled(self, controller, env, ctx):
        settings = Settings()
        # `self.env` is the wrapped binding env (the positional `env` arg can be None locally).
        store = D1Store(self.env.DB)
        await store.init_schema()
        await store.upsert_assets(ASSETS)

        token = getattr(self.env, "TELEGRAM_BOT_TOKEN", "") or ""
        chat = getattr(self.env, "TELEGRAM_CHAT_ID", "") or ""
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
            if signal["triggered"] and signal["id"]:
                if await store.record_signal(signal["id"], signal, settings.confluence_timeframe):
                    new_signals += 1
                    print(
                        f"SIGNAL {signal['symbol']} {signal['direction']} score={signal['score']}"
                    )
                    if token and chat:
                        await send_telegram(token, chat, format_signal(signal))

        print(f"tick done: new_signals={new_signals}")
