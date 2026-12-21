"""Telegram notifier via the Bot API (httpx).

Sends only signal alerts. Requires a bot token and a target chat id, supplied
via `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`.
"""

from __future__ import annotations

import httpx


class TelegramError(RuntimeError):
    """Raised when the Telegram API returns an error."""


class TelegramNotifier:
    def __init__(self, token: str, chat_id: str, timeout: float = 15.0) -> None:
        self._token = (token or "").strip()
        self._chat_id = (chat_id or "").strip()
        self._timeout = timeout
        self._url = f"https://api.telegram.org/bot{self._token}/sendMessage"

    @property
    def enabled(self) -> bool:
        return bool(self._token and self._chat_id)

    def send(self, text: str) -> bool:
        """Send a message. Returns True on success; raises TelegramError on failure."""
        if not self.enabled:
            return False
        payload = {"chat_id": self._chat_id, "text": text}
        with httpx.Client(timeout=self._timeout) as client:
            resp = client.post(self._url, json=payload)
        if resp.status_code != 200:
            raise TelegramError(f"Telegram returned {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        if not data.get("ok"):
            raise TelegramError(f"Telegram rejected: {data!r}")
        return True


def format_signal(signal) -> str:
    """Format a Signal into a human-readable Telegram message (plain text)."""
    lines = [
        f"\U0001f6a8 SIGNAL {signal.symbol} {signal.direction}",
        f"Score: {signal.score}",
        f"4h fibo: {signal.fibo_4h or '?'}",
        "Confluences:",
    ]
    lines += [f"  - {c}" for c in signal.confluences]
    return "\n".join(lines)
