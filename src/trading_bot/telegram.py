"""Telegram signal alerts via the Workers `fetch` API (signals only)."""

from __future__ import annotations

import json


def format_signal(signal: dict) -> str:
    """Format a signal dict for Telegram (no internal id)."""
    lines = [
        f"\U0001f6a8 {signal['symbol']} {signal['direction']}",
        f"Score: {signal['score']}",
        "Confluences:",
    ]
    lines += [f"  - {c}" for c in signal["confluences"]]
    return "\n".join(lines)


async def send_telegram(token: str, chat: str, text: str) -> str:
    """Send a message to Telegram. Returns 'sent' or an error description."""
    from workers import fetch  # available only in the Workers runtime (lazy for local tests)

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    body = json.dumps({"chat_id": chat, "text": text})
    try:
        resp = await fetch(
            url,
            method="POST",
            headers={"Content-Type": "application/json"},
            body=body,
        )
        if resp.status != 200:
            detail = await resp.text()
            print(f"telegram {resp.status}: {detail}")
            return f"telegram {resp.status}: {detail}"
        print("telegram: sent")
        return "sent"
    except Exception as exc:  # noqa: BLE001
        print(f"telegram send failed: {exc}")
        return f"telegram send failed: {exc}"
