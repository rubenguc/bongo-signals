"""Telegram notifier — reserved for the signal-MVP step (future feature).

Will send ZigZag/Fibonacci signal messages to a Telegram chat. Requires a bot
token and chat id, supplied via `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`.
"""

from __future__ import annotations


class TelegramNotifier:
    """Placeholder — not yet implemented."""

    def __init__(self, token: str, chat_id: str) -> None:
        raise NotImplementedError("Telegram notifier is planned for the signal-MVP step.")
