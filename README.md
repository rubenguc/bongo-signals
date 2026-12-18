# trading-bot

A BTC trading bot built around a **ZigZag + Fibonacci + RSI** strategy.

This is the **first step**: a Python (uv-managed) foundation that fetches BTC
prices from Binance and computes **ZigZag** pivots and **Fibonacci** levels,
ported 1:1 from the Pine Script at
[`references/zigzag-pinescript.pine`](references/zigzag-pinescript.pine), with
logs you can validate against TradingView.

> Roadmap (future features): RSI confluence → Telegram signals → Bitunix
> auto-trading. The package structure already reserves space for them
> (`indicators/rsi.py`, `notifiers/`, `signals/`).

## Requirements

- [uv](https://docs.astral.sh/uv/) (installed)
- Python 3.11+ (uv will fetch 3.12 for you)

## Install

```bash
uv sync
```

This creates the virtualenv, installs dependencies, and installs the
`trading-bot` CLI.

## Usage

### Fetch BTC klines from Binance

```bash
uv run trading-bot fetch --symbol BTCUSDT --interval 1h --limit 500
```

Saves to `data/btcusdt_1h.csv`. No API key is needed (public market data).

### Run ZigZag + Fibonacci analysis (live)

```bash
uv run trading-bot analyze --interval 1h --period 25
```

This fetches live klines, then logs the last 3 **ZigZag phases** and the
**Fibonacci levels**, formatted like the Pine labels (`0.382(64123.45)`).

### Analyze an existing CSV (e.g. a TradingView export)

```bash
uv run trading-bot analyze --csv data/btcusdt_1h.csv --period 25
```

### Machine-readable output

```bash
uv run trading-bot analyze --interval 1h --json
```

### Configuration

All settings come from environment variables or a `.env` file (see
[`.env.example`](.env.example)). Key options:

| Variable            | Default     | Pine input                  |
| ------------------- | ----------- | --------------------------- |
| `SYMBOL`            | `BTCUSDT`   | —                           |
| `INTERVAL`          | `1h`        | —                           |
| `LIMIT`             | `500`       | —                           |
| `ZIGZAG_PERIOD`     | `25`        | `ZigZag Period` (`prd`)     |
| `ENABLE_382/500/618/786` | `true` | Retracement level toggles |
| `ENABLE_EXT`        | `true`      | `Show Extensions`           |
| `MAX_EXTENSION`     | `3.0`       | `Max Extension Level`       |
| `ENABLE_EXT_25/50/618` | `true`   | `.25/.50/.618` sub-extensions |
| `PRICE_PRECISION`   | `2`         | `round_to_mintick` decimals |

## Multi-asset collection (SQLite)

Assets are declared in [`config/assets.yaml`](config/assets.yaml) (BTC, ETH,
DOGE + QQQUSDT/SPYUSDT equity perps seeded). Each asset lists its `source`
(`binance` spot or `binance_futures` USDⓈ-M), `kind`, and `timeframes`. To
fetch, analyze, and persist everything into SQLite:

```bash
uv run trading-bot collect
```

This fetches every asset × timeframe (1h, 4h, 1d by default), computes ZigZag +
Fibonacci, and stores:

- `klines` — the OHLCV bars (keyed by symbol + interval + open time)
- `analysis_snapshots` — per-timeframe state: current phase direction,
  previous-phase start/end, fibo levels, current price, and `price_position`
  (where price sits within the previous phase, as a ratio comparable to the
  fibo levels)

The database is `data/trading.db` (SQLite, D1-portable). Limit to one symbol
with `--asset BTCUSDT`, or point at a different config/db with `--config` /
`--db`. The poll interval (`POLL_INTERVAL_MINUTES`, default 30) drives the
upcoming `watch` scheduler.

## Strategy check (simulated 30m tick)

`uv run trading-bot check` refreshes every asset × timeframe and evaluates the
strategy:

- **Trigger (4H)** — direction from the previous completed phase:
  - SHORT (previous phase DOWN): price past the 0.5 fibo and RSI(4H) ≥ 65.
  - LONG (previous phase UP): price no further than 0.5 fibo and RSI(4H) ≤ 35.
  - Extension: if the 4H position passes the 100% level, only the bands
    [1.50–1.618] and [2.50–2.618] count.
- **Confluences (+1 each)** — 1H/1D RSI ≥ 70 or ≤ 30, and 1H/1D price past 0.5.

A signal fires when the trigger holds with at least one confluence:

```
[SIGNAL] BTCUSDT SHORT | score=2
    - 1h RSI 72.3 (OB)
    - 1d fibo 0.62 (past 0.5)
ETHUSDT: no signal (4h prev=LONG pos=0.42 rsi=48.0)
signals: 1/2 assets
```

Thresholds are configurable via env: `TRIGGER_RSI_SHORT` (65),
`TRIGGER_RSI_LONG` (35), `RSI_OVERBOUGHT` (70), `RSI_OVERSOLD` (30), `RSI_LENGTH`.
Limit symbols with `--asset`, or point elsewhere with `--db`/`--config`.

### Run the check on a schedule (watch)

```bash
uv run trading-bot watch
```

Runs `check` every **10 minutes** by default (`POLL_INTERVAL_MINUTES`), printing a
tick header before each run. Override the interval for a run:

```bash
uv run trading-bot watch --interval-minutes 5
```

Stop with `Ctrl-C`. `watch` accepts the same `--asset`, `--db`, and `--config`
options as `check`.

## Validating against TradingView

1. Open TradingView, load **BTCUSDT** on the **1h** chart (or the same
   interval you used).
2. Add the Pine Script from `references/zigzag-pinescript.pine`, keeping
   `ZigZag Period = 25` (or your `--period`).
3. In this repo, run:
   ```bash
   uv run trading-bot analyze --interval 1h --period 25
   ```
4. Compare:
   - The **last few pivots** in the `[phase ...]` logs against the ZigZag
     lines on the chart (price + bar timestamp).
   - The **Fibonacci levels** in the `[fibo ...]` logs against the level
     labels the indicator draws (same `ratio(level)` format).

To compare on identical data, export the chart from TradingView
(`Export chart data...` → CSV) and run
`uv run trading-bot analyze --csv /path/to/export.csv --period 25`.

> Note: pivots are detected with **no confirmation lag** (the Pine script uses
> `ta.highestbars(...) == 0`), so the pivot sits on the bar that forms the
> extreme. The first `period - 1` bars are warmup.

## Development

```bash
uv run pytest          # run tests
uv run ruff check .    # lint
uv run ruff format .   # format
```

## Project layout

```
src/trading_bot/
├── config.py          # settings (env / .env), mirrors Pine inputs
├── assets.py          # asset config model + YAML loader
├── storage.py         # SQLite persistence (assets/klines/snapshots)
├── exchange/          # market-data clients (binance; factory for more)
├── indicators/
│   ├── zigzag.py      # ZigZag pivot detection (Pine port)
│   ├── fibo.py        # Fibonacci ratios + levels
│   └── rsi.py         # (future) RSI
├── engine.py          # analysis pipeline + snapshot builder
├── report.py          # phase + fibo logging
├── io.py              # CSV load/save (ours + TradingView)
├── cli.py             # `trading-bot fetch|analyze|collect`
├── notifiers/         # (future) Telegram
└── signals/           # (future) strategy

config/assets.yaml     # tracked assets (BTC, ETH)
```
