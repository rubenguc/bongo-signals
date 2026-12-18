# RSI + Divergence (per timeframe)

Objective: add RSI (Wilder) for 1h/4h/1d with overbought/oversold critical levels (>= 70 / <= 30), plus regular bull/bear divergence, stored per timeframe and reported by the `check` command.

Branch: feat/zigzag-fibo-engine
Delivery: work-unit commits (committed only after user tests).
Test runner: pytest (`uv run pytest`)

## Specs

S1 — "let's do the rsi, same idea, rsi for 1h, 4h, 1d." Wilder RSI (length 14 default), ported from the Pine `ta.rma` formula, computed per timeframe and stored in the analysis snapshot.

S2 — "Critical levels for this >= 70 and <= 30." Overbought (>= 70) and oversold (<= 30) thresholds, configurable (`RSI_OVERBOUGHT`/`RSI_OVERSOLD`), reported by the `check` command as `(OB)`/`(OS)`.

S3 — "And its possible to calculate and divergency?" Yes. Regular bullish/bearish divergence is ported (pivot highs/lows in RSI with lookback 5/5, gap 5-60 bars, matching the provided Pine code). Stored per timeframe (`bull`/`bear`/none) and reported by `check`.

Assumptions: RSI source is `close`; divergence is an event at the latest bar (no look-ahead persistence); the first `rsi_length` bars are warmup.

## Tasks

T1 — RSI indicator (Wilder) + tests — S1 — inline
T2 — Divergence detection + tests — S3 — inline
T3 — Snapshot + schema migration (rsi, rsi_divergence) — S1, S3 — inline
T4 — collect computes RSI/divergence; check reports RSI + flags + divergence — S1-S3 — inline
T5 — config/env/README + feature doc — S1-S3 — inline

## Log

L1 — [user request] "perfect, now let's do the rsi, same idea, rsi for 1h, 4h, 1d. Critical levels for this >= 70 and <= 30. And its possible to calculate and divergency?" (+ TradingView RSI source with divergence block)
