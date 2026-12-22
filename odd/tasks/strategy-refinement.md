# Strategy Refinement — 4H Trigger + Confluence Scoring

Objective: replace the single 4H zone rule with a refined strategy: a 4H trigger (direction from the previous phase + fibo + RSI), 1H/1D confluence scoring (+1 each), and a signal message when the trigger holds with at least one confluence.

Branch: feat/zigzag-fibo-engine
Delivery: work-unit commits (committed only after user tests).
Test runner: pytest (`uv run pytest`)

## Specs

S1 — "The 'trigger' must be 4H, Fibo level in >= .5 (for shorts) or <= .5 for longs, depends of the previous phase and rsi <= 35 (for longs) and >= 65 for shorts." 4H trigger: SHORT (prev phase DOWN) = position >= 0.5 AND RSI(4H) >= 65; LONG (prev phase UP) = position <= 0.5 AND RSI(4H) <= 35.

S2 — "Let's find confluences in 1H: rsi equal or surpassing limit levels (70 or 30), surpassing a .5 fibo level." 1H confluences: RSI >= 70 or <= 30, and position past 0.5.

S3 — "If the actual phase in 4H surpass the 100 fibo, then check only in between [150, 161.80], [2.5, 261.8] with the same confluences in 1H." When 4H position > 1.0, the fibo condition is replaced by the extension bands [1.50, 1.618] and [2.50, 2.618].

S4 — "Find the same confluences in 1D." Same two confluences (RSI limit + past 0.5) on 1D.

S5 — "Try to give a +1 for every confluence." Each confluence adds +1 to the score.

S6 — "The check must be a 'signal' message for every coin if there at least the trigger with 1 confluence. and list the confluences with the number." Emit a signal message (direction + score + confluence list) when the trigger holds AND score >= 1.

Assumptions (flagged): the direction is SHORT when the previous phase is DOWN and LONG when UP; ">= .5 shorts / <= .5 longs" is read as the price crossing the 0.5 fibo level in the retracement direction (position relative to the previous phase); the RSI trigger condition still applies in the extension case.

## Tasks

T1 — Rewrite strategy module (Signal + evaluate_strategy + trigger/confluence rules) + tests — S1-S5 — inline
T2 — check command signal rendering — S6 — inline
T3 — config/env/README/feature doc — S1-S6 — inline

## Log

L1 — [user request] "let's refine - The 'trigger' must be 4H, Fibo level in >= .5 (for shorts) or <= .5 for longs, depends of the previous phase and rsi <= 35 (for longs) and >= 65 for shorts - Let's find confluences in 1H: rsi equal or suparsing limit levels (70 or 30), surparsing a .5 fibo level - If the actual phase in 4H surpass the 100 fibo, then check only in between [150, 161.80], [2.5, 261.8] with the same confluences in 1H - Find the same confluences in 1D - Try to give a +1 for every confluence - The check must be a 'signal' message for every coin if there at least the trigger with 1 confluence. and list the confluences with the number."

L2 — 2026-12-21 — user: "I want them to be unique. I mean not to repeat every check if it's the same, think of a way to generate a unique hash or id based of the current 4h candle." → signals are deduped per 4H candle via a deterministic id (sha256 of symbol|timeframe|candle_time|direction, 12 hex chars), persisted in a new `signals` table; `check` only emits a `[SIGNAL]` once per candle and otherwise logs "already sent".

L3 — 2026-12-22 — user: "show the 4h fibo as another confluence" → the 4H trigger fibo band is now listed first in the confluences (and counts +1); mirrored in the Cloudflare worker port and cross-checked by test_worker_port.test_strategy_confluences_match.
