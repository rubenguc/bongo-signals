# ZigZag + Fibonacci Analysis Engine (BTC)

Objective: Python (uv-managed) foundation for a BTC trading bot. This feature delivers the first step — Binance BTC price fetching, ZigZag pivot detection, and Fibonacci level calculation ported from the provided Pine Script, with logs so results can be validated 1:1 against TradingView.

Branch: feat/zigzag-fibo-engine
Delivery: work-unit commits on the feature branch; push/PR/merge are user decisions.
Test runner: pytest (`uv run pytest`)

## Specs

S1 — "create a trading bot ... It must be a python project, so use uv to manage the packages." A uv-managed src-layout package `trading_bot` (pyproject.toml, lockfile, installable `trading-bot` CLI).

S2 — "The first step is to have a base for fetching the price of BTC from binance." Fetch BTCUSDT klines from the Binance public REST endpoint into a pandas DataFrame (timestamp + OHLCV), configurable symbol/interval/limit.

S3 — "Calculate the zigzag and fibo levels based on the pinescript @zigzag-pinescript. Adapt the code to python." Port the ZigZag pivot algorithm (rolling window period, direction flip, pivot extension) and Fibonacci retracement/extension levels (0.0, 0.382, 0.5, 0.618, 0.786, then 1.0..3.x extensions with .25/.5/.618 sub-steps), faithful to the Pine logic.

S4 — "logs for zigzag phases and fibo levels." Structured logs: each ZigZag phase (direction, start/end bar + time + price), the current forming phase, and Fibonacci levels formatted like the Pine labels (`ratio(level)`).

S5 — "give something I can test with my trading view." Load OHLC from CSV (TradingView export or our own) and export pivots/fibo levels (CSV/JSON) so results can be cross-checked against TradingView with the same period.

Assumptions (marked as such, not requirements): interval default `1h`; ZigZag period default `25`; BTCUSDT spot; level-label price precision 2 decimals.

## Tasks

T1 — Project scaffold (pyproject.toml, src layout, config, logging setup) — S1 — inline
T2 — Binance klines client + tests — S2 — inline
T3 — ZigZag pivot engine + tests — S3 — inline
T4 — Fibonacci levels + tests — S3 — inline
T5 — Analysis engine + phase/fibo logging + CLI + CSV/JSON IO + tests — S4, S5 — inline
T6 — README + TradingView validation guide + .env.example — S4, S5 — inline

## Log

L1 — [user request verbatim] "I want to create a trading bot based on a strategy of zigzags, fibo and rsi. It must be a python project, so use uv to manage the packages. The idea is to a have a first MVP to send signal to telegram them to pass my bitunix credentials to make auto trades. Prepare de project a structure it with that on mind. The first step is to have a base for fetching the price of BTC from binance. Calculate the zigzag and fibo levels based on the pinescript @zigzag-pinescript. Adapt the code to python, give something I can test with my trading view and logs for zigzag phases and fibo levels." (+ attached `zigzag-pinescript`, preserved at references/zigzag-pinescript.pine)

L2 — 2026-12-17 — user correction: "use the interval of 1h" → default interval changed from 15m to `1h` (S2, config default, .env.example).

L3 — 2026-12-17 — scope note: this feature covers only ZigZag + Fibonacci. RSI, Telegram signals, and Bitunix auto-trading are future features (structure reserved: indicators/rsi.py, notifiers/, signals/).
