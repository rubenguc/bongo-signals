# Multi-Asset, Multi-Timeframe Collection (SQLite)

Objective: extend the single-symbol tool into a multi-asset engine. Assets are declared in a config file (BTC + ETH for now), and a `collect` command fetches + analyzes + persists 1h/4h/1d per asset into a D1-portable SQLite database, storing klines and per-timeframe analysis snapshots (phase direction, Fibonacci levels, price position). The 30m scheduler and confluence signal are the next feature.

Branch: feat/zigzag-fibo-engine
Delivery: work-unit commits on the feature branch (committed only after user tests).
Test runner: pytest (`uv run pytest`)

## Specs

S1 — "Before continuing I want a way to manage all those coins and those info for every each. the coin must be in a file to config, for the moment only work with BTC and ETH." A YAML config file declaring assets (symbol, name, kind, source, timeframes, optional per-asset ZigZag/precision overrides) with BTCUSDT and ETHUSDT seeded.

S2 — "Another thing to think is to use db, I planned to have this in cloudfare, so maybe try to use sqlite for the moment." A SQLite database (stdlib sqlite3, D1-portable schema) with `assets`, `klines`, and `analysis_snapshots` tables.

S3 — "My idea is to save for example the info for 1h, 4h, and 1D." For every asset, for each configured timeframe, fetch klines, compute ZigZag + Fibonacci, and persist klines plus a snapshot (current phase direction, previous-phase start/end, fibo levels, current price, price position as a ratio).

S4 — "every 30m (configurable) check where the price is." A `collect` command that runs the fetch/analyze/store loop for all assets; poll interval is configurable (`POLL_INTERVAL_MINUTES`, default 30) and will drive the future `watch` scheduler.

Assumptions: `price_position = (current_price - prev_phase_end_price) / (prev_phase_start_price - prev_phase_end_price)` — the continuous ratio of where price sits within the previous phase (0 = start, 1 = full extension), directly comparable to fibo ratios. The final short/long signal rule is NOT implemented here (next feature).

## Tasks

T1 — Asset config model + YAML loader + tests — S1 — inline
T2 — SQLite Database (assets/klines/snapshots schema + upserts) + tests — S2, S3 — inline
T3 — Snapshot builder (phase/fibo/position) + tests — S3 — inline
T4 — `collect` command wiring (multi-source client factory, per-asset loop) — S3, S4 — inline
T5 — README + .env.example updates — S1-S4 — inline

## Log

L1 — [user request] "I forgot to mention something, BTC was to try. But I planned to have al least 10 coins including crypto, stock, commododities, etc. And for every coin I want to 'save' all the information for 1h, 4h and 1D. That will be de confluences to take action. Before continuing I want a way to manage all that coins and those info for every each. the coin must be in a file to config, for the moment only work with BTC and ETH. Another thing to think is to use db, I planned to have this in cloudfare, so maybe try to use sqlite for the moment. My idea is to save for example the info for 1h, 4h, and 1D. And every 30m (configurable) check where the price is. For example in 1H is in 100% and 4H is in 0.768 the previous phase was short so the 'signal' will be short with those confluences. Only fibo and zigzag for the moment, but later add rsi."

L2 — 2026-12-17 — scope decision (user): build foundation + collection first; pin the confluence signal rule and add the 30m loop in the next step.

L3 — 2026-12-17 — user: "all the zigzag periods will be 25, set that as default, and delete it from config/assets.yaml" → removed per-asset `zigzag_period` from assets.yaml; ZigZag period is global (ZIGZAG_PERIOD, default 25).
