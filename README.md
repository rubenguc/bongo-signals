# trading-bot

A multi-asset trading bot built around a **ZigZag + Fibonacci + RSI** strategy.
It tracks crypto (BTC, ETH, DOGE) and equity index perps (QQQ = Nasdaq 100,
SPY = S&P 500) across **1h / 4h / 1d**, stores everything in SQLite, and emits
signals from a 4H trigger plus 1H/1D confluence scoring.

The ZigZag and Fibonacci math is ported 1:1 from the Pine Script at
[`references/zigzag-pinescript.pine`](references/zigzag-pinescript.pine), and
the RSI + divergence logic follows TradingView's built-in RSI indicator, so
results can be validated against TradingView.

> Roadmap: Bitunix auto-trading (future). Telegram signal delivery is
> implemented — see [Telegram notifications](#telegram-notifications).

## Requirements

- [uv](https://docs.astral.sh/uv/)
- Python 3.11+ (uv will fetch 3.12 for you)

## Install

```bash
uv sync
```

This creates the virtualenv, installs dependencies, and installs the
`trading-bot` CLI.

## Commands at a glance

| Command | What it does |
| ------- | ------------ |
| `trading-bot fetch` | Fetch klines from Binance and save to CSV |
| `trading-bot analyze` | Run ZigZag + Fibonacci on live data or a CSV |
| `trading-bot collect` | Fetch + analyze + store every asset × timeframe in SQLite |
| `trading-bot check` | One strategy tick: refresh data, evaluate signals |
| `trading-bot watch` | Run `check` every N minutes (default 10) |

## Fetch and analyze (single symbol)

```bash
# Fetch klines to data/btcusdt_1h.csv (no API key needed — public market data)
uv run trading-bot fetch --symbol BTCUSDT --interval 1h --limit 500

# Live ZigZag + Fibonacci analysis: last 3 phases + fibo levels
uv run trading-bot analyze --interval 1h --period 25

# Analyze an existing CSV (ours or a TradingView export)
uv run trading-bot analyze --csv data/btcusdt_1h.csv --period 25

# Machine-readable JSON
uv run trading-bot analyze --interval 1h --json
```

The fibo labels use the Pine format: `0.382(64123.45)`.

## Assets config

Tracked assets live in [`config/assets.yaml`](config/assets.yaml):

| Symbol | Name | Kind | Source |
| ------ | ---- | ---- | ------ |
| `BTCUSDT` | Bitcoin | crypto | `binance_futures` (USDⓈ-M) |
| `ETHUSDT` | Ethereum | crypto | `binance_futures` (USDⓈ-M) |
| `DOGEUSDT` | Dogecoin | crypto | `binance_futures` (USDⓈ-M) |
| `QQQUSDT` | Nasdaq 100 (QQQ) | etf | `binance_futures` (USDⓈ-M) |
| `SPYUSDT` | S&P 500 (SPY) | etf | `binance_futures` (USDⓈ-M) |

Each asset declares `symbol`, `name`, `kind`, `source`, `timeframes`
(`[1h, 4h, 1d]`), and optional `price_precision`. ZigZag period is global
(`ZIGZAG_PERIOD`, default **25**). To add a coin, append an entry and re-run
`collect` / `check`.

> All tracked assets use Binance **USDⓈ-M futures** (`fapi.binance.com`):
> crypto perpetuals (BTC/ETH/DOGE) and equity perpetuals (`QQQUSDT` /
> `SPYUSDT`). The spot `binance` source still exists for any spot symbol you
> want to add. `QQQUSDT` / `SPYUSDT` daily history is short (listed ~April 2026).

## Multi-asset collection (SQLite)

```bash
uv run trading-bot collect
```

Fetches every asset × timeframe, computes ZigZag + Fibonacci + RSI, and stores
in `data/trading.db` (stdlib SQLite, D1-portable schema):

- `assets` — synced copy of the config
- `klines` — OHLCV bars (symbol + interval + open time)
- `analysis_snapshots` — per-timeframe state: current phase direction,
  previous-phase start/end, fibo levels, current price, `price_position`
  (ratio of where price sits within the previous phase, comparable to the fibo
  ratios), `rsi`, `rsi_divergence`, pivots
- `signals` — emitted signals, deduped by a per-candle id

Options: `--asset BTCUSDT` (repeatable), `--config`, `--db`.

## Strategy check

```bash
uv run trading-bot check
```

Refreshes every asset × timeframe, then evaluates the strategy per asset:

- **Trigger (4H)** — direction comes from the previous completed phase:
  - `SHORT` (previous phase DOWN): position ≥ 0.5 fibo **and** RSI(4H) ≥ 65
  - `LONG` (previous phase UP): position ≤ 0.5 fibo **and** RSI(4H) ≤ 35
  - **Extension**: when the 4H position passes 100% (> 1.0), the fibo condition
    is replaced by the bands `[1.50, 1.618]` and `[2.50, 2.618]` (RSI still
    applies)
- **Confluences (+1 each)** — the 4H trigger fibo band, plus on **1H** and **1D**:
  - RSI ≥ 70 or ≤ 30
  - price position past 0.5 fibo
  - (the 4H fibo band itself counts as a confluence)

A signal is emitted only when the trigger holds **and** at least one confluence
is present, listing each confluence and the score. Each signal is **deduplicated
per 4H candle** via a deterministic id (hash of symbol + timeframe + candle open
time + direction), so the same setup isn't re-sent on every check:

```
[SIGNAL] BTCUSDT SHORT | score=4 | 4h fibo [0.618,0.786] | id=9d56704d66ca
    - 4h fibo [0.618,0.786]
    - 1h RSI 73.5 (OB)
    - 1h fibo [1.25,1.5]
    - 1d fibo [3,3.25]
BTCUSDT: no signal (4h prev=SHORT fibo [0,0.382] rsi=39.4)
BTCUSDT: signal already sent for this 4h candle (id=9d56704d66ca)
new signals: 1/5 assets
```

Options: `--asset` (repeatable), `--db`, `--config`.

### Run the check on a schedule

```bash
uv run trading-bot watch
```

Runs `check` every **10 minutes** by default (`POLL_INTERVAL_MINUTES`), with a
tick header before each run. Override for one run:

```bash
uv run trading-bot watch --interval-minutes 5
```

Stop with `Ctrl-C`. `watch` accepts the same `--asset`, `--db`, `--config`
options as `check`.

## Telegram notifications

Signals can be pushed to Telegram. Only **signals** are sent — the local logs
keep printing both signals and "no signal" lines, but Telegram only receives a
message when a new signal fires.

1. Create a bot with [@BotFather](https://t.me/botfather) (`/newbot`) and copy
   the token.
2. Get the target chat id — message [@userinfobot](https://t.me/userinfobot)
   for your own id, or use a group/channel id (negative for groups/channels).
3. Add both to `.env`:

   ```bash
   TELEGRAM_BOT_TOKEN=123456:ABC...
   TELEGRAM_CHAT_ID=123456789
   ```

Then run `check` / `watch` as usual. The message looks like:

```
🚨 BTCUSDT SHORT
Score: 4
Confluences:
  - 4h fibo [0.618,0.786]
  - 1h RSI 73.5 (OB)
  - 1h fibo [1.25,1.5]
  - 1d fibo [3,3.25]
```

If `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` are unset, Telegram is disabled and
the bot just logs locally.

## Indicators

- **ZigZag** — rolling-period pivot detection ported from the Pine script
  (no confirmation lag: the pivot sits on the bar that forms the extreme; the
  first `period - 1` bars are warmup).
- **Fibonacci** — retracement levels (0.382, 0.5, 0.618, 0.786) plus extensions
  up to 3.0 with .25/.50/.618 sub-steps, computed from the previous completed
  phase.
- **RSI** — Wilder's RSI (length 14, SMA-seeded to match TradingView `ta.rma`),
  critical levels ≥ 70 (overbought) / ≤ 30 (oversold).
- **Divergence** — regular bullish/bearish divergence (RSI pivots with
  lookback 5/5, gap 5–60 bars), stored per timeframe.

## Configuration

All settings come from environment variables or a `.env` file (see
[`.env.example`](.env.example)). Key options:

| Variable | Default | Notes |
| -------- | ------- | ----- |
| `SYMBOL` | `BTCUSDT` | single-symbol commands |
| `INTERVAL` | `1h` | single-symbol commands |
| `LIMIT` | `500` | klines per fetch |
| `ZIGZAG_PERIOD` | `25` | Pine `prd` |
| `ENABLE_382/500/618/786` | `true` | retracement toggles |
| `ENABLE_EXT` | `true` | extensions |
| `MAX_EXTENSION` | `3.0` | max extension level |
| `ENABLE_EXT_25/50/618` | `true` | sub-extensions |
| `PRICE_PRECISION` | `2` | fibo label decimals |
| `BINANCE_BASE_URL` | `https://api.binance.com` | spot |
| `BINANCE_FUTURES_BASE_URL` | `https://fapi.binance.com` | USDⓈ-M futures |
| `ASSETS_PATH` | `config/assets.yaml` | tracked assets |
| `DB_PATH` | `data/trading.db` | SQLite path |
| `POLL_INTERVAL_MINUTES` | `10` | `watch` interval |
| `RSI_LENGTH` | `14` | RSI period |
| `RSI_OVERBOUGHT` / `RSI_OVERSOLD` | `70` / `30` | confluence RSI levels |
| `TRIGGER_RSI_SHORT` / `TRIGGER_RSI_LONG` | `65` / `35` | 4H trigger RSI |
| `DIVERGENCE_ENABLED` | `true` | compute divergence |
| `TELEGRAM_BOT_TOKEN` | *(unset)* | Telegram bot token |
| `TELEGRAM_CHAT_ID` | *(unset)* | Telegram target chat id |

## Validating against TradingView

1. Open TradingView, load the symbol on the same timeframe (e.g. **BTCUSDT**,
   **1h**).
2. Add the Pine Script from `references/zigzag-pinescript.pine`, keeping
   `ZigZag Period = 25` (or your `--period`), and the built-in RSI indicator
   for RSI/divergence checks.
3. In this repo, run:
   ```bash
   uv run trading-bot analyze --interval 1h --period 25
   ```
4. Compare the `[phase ...]` pivots and `[fibo ...]` prices against the chart.
   For identical data, export the chart CSV (`Export chart data...`) and run
   `uv run trading-bot analyze --csv /path/to/export.csv --period 25`.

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
├── exchange/
│   ├── binance.py     # BinanceClient (spot) + BinanceFuturesClient (fapi)
│   └── __init__.py    # get_client(source) factory
├── indicators/
│   ├── zigzag.py      # ZigZag pivot detection (Pine port)
│   ├── fibo.py        # Fibonacci ratios + levels
│   └── rsi.py         # Wilder RSI + regular divergence
├── collector.py       # per-asset fetch + analyze + persist
├── engine.py          # analysis pipeline + snapshot builder
├── report.py          # phase + fibo logging
├── io.py              # CSV load/save (ours + TradingView)
├── signals/strategy.py  # 4H trigger + 1H/1D confluence scoring
├── notifiers/telegram.py  # Telegram signal alerts
└── cli.py             # `trading-bot fetch|analyze|collect|check|watch`

config/assets.yaml     # tracked assets (BTC, ETH, DOGE, QQQ, SPY)
references/zigzag-pinescript.pine  # original Pine source
```
