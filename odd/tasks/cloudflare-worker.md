# Cloudflare Python Worker + minimal DB

Objective: keep only the current setup in the DB (no kline/snapshot history), tune `watch` to ~40 min, and port the strategy to a Cloudflare Python Worker (D1 + Cron Trigger) with local wrangler testing.

Branch: feat/zigzag-fibo-engine
Delivery: work-unit commits (committed only after user tests).
Test runner: pytest (`uv run pytest`)

## Specs

S1 — "I don't need to save and historical of the signals, klines. I only want to maintain the actual setup." DB keeps only: assets, latest snapshot per asset × timeframe, and prunable signals. No klines table.

S2 — "Try to clean the database or maybe a function to clean the database every day or every x hours" → `trading-bot cleanup` prunes history + old signals (`RETENTION_HOURS`, default 24) and VACUUMs.

S3 — "execute a watch every 40m aprox." → `POLL_INTERVAL_MINUTES` default 40.

S4 — "setup all the necessary to setup wrangler and cloudflare to test it locally before deploy" → `cloudflare/` Python Worker: wrangler.toml (D1 binding + cron `*/40 * * * *`), uv + workers-py + pnpm wrangler, migrations, pure-Python indicator port, local dev verified.

## Tasks

T1 — DB minimal schema + `cleanup` + watch 40m + tests — S1-S3 — inline
T2 — Pure-Python indicators/strategy port cross-checked against pandas — S4 — inline
T3 — Worker entrypoint + D1 + cron + local wrangler dev verified — S4 — inline

## Log

L1 — [user request] "ignore the bitunix integration for the moment. Before continuing I want to have a better saveing data for the data base. I want to deploy this in a free tier on cloudfare so I don't need to save and historical of the signals, klines. I only want to maintain the actual setup. And then execute a watch every 40m aprox. - Try to clean the database or maybe a function to clean the database every day or every x hours only to maintain the relevant data for the actual signals - And setup all the necessary to setup wrangler and cloudfare to test it locally before deploy"

L2 — 2026-12-21 — user chose "Port to Python Worker now"; pnpm requested for wrangler install.

L3 — 2026-12-22 — local run verified: scheduled tick fetched Binance, stored 15 snapshots (5 assets × 3 TF) in local D1. Fixes: `python_workers` compat flag, `self.env` in scheduled, `fetch` method needed on the entrypoint, test route is `/cdn-cgi/local/scheduled`.

L4 — 2026-12-22 — user: "I only want a single-core layout, the one to work with cloudflare" → consolidated: repo root is the Worker project (`wrangler.toml`, `worker.py`, `migrations/`, `package.json`, pnpm files) and `src/trading_bot/` is the single pure-Python core (config/assets, indicators, compute, strategy, binance via fetch, D1 storage, telegram via fetch). Deleted `cloudflare/`, the pandas/httpx/sqlite local stack and its tests; rewrote tests against the pure core (37 passing). Telegram send fixed to use `body`+`Content-Type: application/json` (Workers fetch has no `json=` kwarg) — verified locally (fake chat id -> "chat not found").

L5 — 2026-12-23 — added XAUTUSDT/XAGUSDT/CLUSDT assets (commodities); dev-only `/dev/telegram-test` route and `DEV_LOGS=1` per-asset analysis logs (with price); renamed project `trading-bot` → `bongo-signals` (package `src/bongo_signals`, worker name `bongo-signals`, D1 `bongo-signals-db`, health text). Cron stays `*/40 * * * *`.
