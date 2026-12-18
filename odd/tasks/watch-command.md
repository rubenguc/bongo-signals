# Watch Command (Scheduled Check)

Objective: run the strategy check every N minutes (default 10, configurable) via a `watch` command.

Branch: feat/zigzag-fibo-engine
Delivery: work-unit commits (committed only after user tests).
Test runner: pytest (`uv run pytest`)

## Specs

S1 — "prepare a command to keep run it a check every 10m (configurable)." A `trading-bot watch` command that runs the check loop every `POLL_INTERVAL_MINUTES` (default 10), overridable with `--interval-minutes N`, stopping on Ctrl-C.

## Tasks

T1 — Extract `_run_check`, add `cmd_watch` + parser, default interval 10, README — S1 — inline

## Log

L1 — [user request] "prepare a command to keep run it a check every 10m (configurable)"
