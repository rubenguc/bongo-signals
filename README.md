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

Assets are declared in [`config/assets.yaml`](config/assets.yaml) (BTC + ETH
seeded). Each asset lists its `source`, `kind`, and `timeframes`. To fetch,
analyze, and persist everything into SQLite:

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

The confluence signal (fibo + zigzag across timeframes) is the next feature.

## Confluence check (simulated 30m tick)

The first strategy rule: the **main confluence** is the price sitting inside
the **4h Fibonacci retracement zone** `[0.618, 0.786]` (configurable via
`CONFLUENCE_LOWER` / `CONFLUENCE_UPPER`).

```bash
uv run trading-bot check
```

This simulates one 30m tick — it refreshes every asset × timeframe, fetches the
live price, and evaluates the 4h confluence:

```
collected BTCUSDT 1h: 500 bars, phase=UP   pos=0.367
...
BTCUSDT 4h: pos=0.614 prev=DOWN zone=[0.618-0.786] -> not in zone
BTCUSDT RSI 1h=58.2 4h=62.1 1d=71.4(OB) | div=none
ETHUSDT 4h: pos=0.720 prev=DOWN zone=[0.618-0.786] -> IN ZONE
ETHUSDT RSI 1h=45.3 4h=48.9 1d=54.2 | div=bear
confluence: 1/2 assets in 4h zone
```

RSI is Wilder's (length 14, configurable via `RSI_LENGTH`), computed per
timeframe, with overbought/oversold flags (`>= RSI_OVERBOUGHT` = `(OB)`,
`<= RSI_OVERSOLD` = `(OS)`) and regular bull/bear **divergence** (`div=`).

Options: `--asset BTCUSDT` to limit symbols, `--lower`/`--upper` to override the
zone, `--db`/`--config` to point elsewhere. Direction, other timeframes, and RSI
come in later steps.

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
