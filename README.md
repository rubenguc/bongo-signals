# bongo-signals

A **Cloudflare Python Worker** signal bot built around a **ZigZag + Fibonacci +
RSI** strategy. It tracks crypto perpetuals (BTC, ETH, DOGE), equity index perps
(QQQ = Nasdaq 100, SPY = S&P 500) and commodities (XAUT = gold, XAG = silver,
CL = crude oil) across **1h / 4h / 1d** in **D1** (SQLite), evaluates a 4H
trigger plus 1H/1D confluence scoring on a Cron Trigger every 40 minutes, and
pushes new signals to Telegram.

Single pure-Python core (`src/bongo_signals/`) used by the Worker — no pandas,
numpy, or duplicate implementations.

## Layout

```
.
├── wrangler.toml            # Cloudflare Worker config: D1 binding + cron */40
├── worker.py                # Worker entrypoint: scheduled tick + fetch health
├── migrations/0001_init.sql # D1 schema (assets, analysis_snapshots, signals)
├── src/bongo_signals/         # the single core (pure Python)
│   ├── config.py            # Settings + ASSETS (tracked assets live here)
│   ├── indicators/          # zigzag.py, fibo.py, rsi.py (+ divergence)
│   ├── compute.py           # per-timeframe snapshot builder
│   ├── strategy.py          # 4H trigger + 1H/1D confluence scoring
│   ├── market.py            # futures OHLCV via Workers fetch (Bitget + fallbacks)
│   ├── storage.py           # D1 (SQLite) persistence, latest-only
│   └── telegram.py          # Telegram alerts via Workers fetch
├── tests/                   # pytest for the core
├── references/zigzag-pinescript.pine  # original Pine Script
└── pyproject.toml           # uv project (workers-py SDK) + pytest/ruff
```

## Prerequisites

- Node + [pnpm](https://pnpm.io) (wrangler)
- [uv](https://docs.astral.sh/uv/) (workers-py / pywrangler)

## Local setup

```bash
pnpm install                    # installs wrangler
uv sync                         # installs workers-py + dev tools
uv run pywrangler sync          # vendors packages into python_modules/
```

### Run locally

```bash
uv run pywrangler dev --test-scheduled
```

Then, in another terminal:

```bash
# health check
curl http://127.0.0.1:8787/

# trigger one scheduled tick (cron simulation)
curl "http://127.0.0.1:8787/cdn-cgi/local/scheduled?cron=*/40+*+*+*+*"

# dev-only: send a Telegram test message (404 on non-local hostnames)
curl http://127.0.0.1:8787/dev/telegram-test
```

The tick fetches USDT-margined futures klines for every asset × timeframe
(Bitget primary; Bybit/OKX/Binance fallbacks), computes
ZigZag / Fibonacci / RSI and the snapshot, stores the latest snapshot in local
D1, evaluates the strategy, dedupes signals per 4H candle, and (if secrets are
set) sends new signals to Telegram.

With `DEV_LOGS=1` in `.dev.vars` (dev only — don't set it in production), each
tick also prints a per-asset analysis line showing where every asset sits in
the fibo ladder:

```
BTCUSDT @ 47545.00: 1h fibo [1,1.25] rsi 63.3 | 4h prev=SHORT fibo [0.5,0.618] rsi 60.7 | 1d fibo [3,3.25] rsi 42.4 -> no signal
QQQUSDT @ 671.53: 1h fibo [1.25,1.5] rsi 48.2 | 4h prev=LONG fibo [0,0.382] rsi 49.0 | 1d fibo [0.382,0.5] rsi 55.3 -> no signal
```

Local D1 lives in wrangler's miniflare state:

```bash
# inspect the local database
pnpm exec wrangler d1 execute bongo-signals-db --local --json \
  --command "SELECT symbol, interval, round(price_position,3) pos, round(rsi,1) rsi FROM analysis_snapshots"

# or directly
sqlite3 .wrangler/state/v3/d1/miniflare-D1DatabaseObject/*.sqlite \
  "SELECT symbol, interval, price_position, rsi FROM analysis_snapshots"
```

Delete `.wrangler/state/` to reset local state.

### Tests and lint

```bash
uv run pytest
uv run ruff check .
uv run ruff format .
```

## Strategy

- **Trigger (4H)** — direction from the previous completed phase:
  - `SHORT` (previous phase DOWN): position ≥ 0.5 fibo **and** RSI(4H) ≥ 65
  - `LONG` (previous phase UP): position ≤ 0.5 fibo **and** RSI(4H) ≤ 35
  - **Extension**: when the 4H position passes 100% (> 1.0), the fibo condition
    is replaced by the bands `[1.50, 1.618]` and `[2.50, 2.618]` (RSI still
    applies)
- **Confluences (+1 each)** — the 4H trigger fibo band, plus on **1H** and **1D**:
  - RSI ≥ 70 or ≤ 30
  - price position past 0.5 fibo (reported as a range band like `[1.25,1.5]`)

A signal fires when the trigger holds **and** at least one confluence is
present. Each signal is deduplicated per 4H candle via a deterministic id
(`sha256(symbol|timeframe|candle_time|direction)[:12]`), stored in the `signals`
table, so it isn't re-sent on every tick.

## Configure assets and thresholds

Edit [`src/bongo_signals/config.py`](src/bongo_signals/config.py):

- `ASSETS` — the tracked symbols (symbol, name, kind, source, timeframes,
  price_precision). All current assets use USDT-margined perpetual futures.
- `Settings` — ZigZag period (25), RSI length / levels, 4H trigger thresholds,
  confluence timeframe, fibo extension toggles.

## Telegram (signals only)

Only new signals are sent; the Worker only sends when both secrets are set.

- Local: copy `.dev.vars.example` → `.dev.vars` and fill in
  `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` (a channel `@username` works too).
- Deploy: `pnpm exec wrangler secret put TELEGRAM_BOT_TOKEN` and
  `pnpm exec wrangler secret put TELEGRAM_CHAT_ID`.

Message format (no internal id):

```
🚨 BTCUSDT SHORT
Score: 4
Confluences:
  - 4h fibo [0.618,0.786]
  - 1h RSI 73.5 (OB)
  - 1h fibo [1.25,1.5]
  - 1d fibo [3,3.25]
```

## Deploy

```bash
pnpm exec wrangler login

# create the D1 database and put its id in wrangler.toml (database_id)
pnpm exec wrangler d1 create bongo-signals-db

# optional Telegram secrets
pnpm exec wrangler secret put TELEGRAM_BOT_TOKEN
pnpm exec wrangler secret put TELEGRAM_CHAT_ID

pnpm exec wrangler d1 migrations apply bongo-signals-db
uv run pywrangler deploy
```

The Cron Trigger (`*/40 * * * *`) is declared in `wrangler.toml`; the Worker
also creates its tables on the first tick if they don't exist.

Workers Builds (dashboard → Settings → Build):

- Build command: `uv run pywrangler sync` (Workers Builds already runs `uv sync`).
- Deploy command: `uv run pywrangler deploy`.
- Do not add a `.python-version` file: the build image already has Python 3.14,
  and overriding it triggers a ~3 minute Python install on every build.
- `workers-py` stays in the `dev` dependency group so it (and its CLI deps) is
  not vendored into the Worker bundle.

## Notes

- The ZigZag/Fibonacci math is ported from
  [`references/zigzag-pinescript.pine`](references/zigzag-pinescript.pine);
  RSI is Wilder's SMA-seeded RMA (matching TradingView's `ta.rma`), with regular
  bull/bear divergence.
- Only the current setup is stored: one snapshot per asset × timeframe (no
  history) plus deduped signals.
