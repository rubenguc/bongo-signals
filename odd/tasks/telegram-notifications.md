# Telegram Signal Notifications

Objective: push signal alerts to Telegram (signals only), while the local logs keep printing signals and "no signal" lines.

Branch: feat/zigzag-fibo-engine
Delivery: work-unit commits (committed only after user tests).
Test runner: pytest (`uv run pytest`)

## Specs

S1 — "To telegram only sent the signal" — Telegram receives a message only when a new signal fires; "no signal" and "already sent" lines stay local.

S2 — "but for login show the signal and no signals" — the local logs keep the full per-asset output (signals and no-signal lines) unchanged.

S3 — Credentials via `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`; disabled when unset.

## Tasks

T1 — TelegramNotifier (httpx sendMessage) + format_signal + tests — S1, S3 — inline
T2 — wire into `check` (send on new signal) + config/env — S1, S2 — inline
T3 — README + doc — S1-S3 — inline

## Log

L1 — [user request] "let's do the telegram integration. what do I need? To telegram only sent the singal, but for login show the signal and no signals"
