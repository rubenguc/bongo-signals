# Confluence Signal — Part 1 (4h Fibo Zone)

Objective: first piece of the strategy — the main confluence. A `check` command simulates one 30m tick: refresh data, get the live price, and evaluate whether each asset's price sits inside the 4h Fibonacci retracement zone [0.618, 0.786].

Branch: feat/zigzag-fibo-engine
Delivery: work-unit commits (committed only after user tests).
Test runner: pytest (`uv run pytest`)

## Specs

S1 — "The main confluence must be if the price is between >= 0.618 fibo and <= 0.768 fibo in 4h." Evaluate, per asset, whether the current price lies within the 4h Fibonacci zone [0.618, 0.786]. (Note: the user wrote 0.768; the actual fibo retracement level in the Pine port is 0.786, so 0.786 is used and the bound is configurable.)

S2 — "I need a way to simulate the 30m checks ... and command to run it simulating the 30m check." A `trading-bot check` command that refreshes data (collect), fetches the live price, and reports the 4h confluence verdict per asset, plus a summary count.

S3 — "Only prepare the strat for that." The strategy module implements only this single confluence rule; no direction/gradient decision, no RSI, no other timeframes yet. It reports position, zone bounds, and previous-phase direction as context.

Assumptions: the confluence timeframe is `4h` (configurable via `CONFLUENCE_TIMEFRAME`); the zone bounds are configurable (`CONFLUENCE_LOWER`/`CONFLUENCE_UPPER`, defaults 0.618/0.786); "current price" is the Binance ticker price (live), so the position moves between 4h candles.

## Tasks

T1 — Strategy module: `evaluate_confluence` (4h zone check) + tests — S1 — inline
T2 — Binance `fetch_ticker_price` (live price) — S2 — inline
T3 — `collector.collect_asset` refactor + `check` command wiring — S2, S3 — inline
T4 — config/env/README updates + feature doc — S1-S3 — inline

## Log

L1 — [user request] "perfect, now I need way to simulate the 30m checks, let's build the first part of the strategy. The main confluence must be if the price is between >= 0.618 fibo and <= 0.768 fibo in 4h. Only prepare the strat for that and commad to run it simulating the 30m check."

L2 — 2026-12-17 — correction noted: fibo retracement levels are 0.618 and 0.786 (not 0.768); upper bound defaults to 0.786 and is configurable via CONFLUENCE_UPPER.
