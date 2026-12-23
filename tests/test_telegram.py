"""Tests for the Telegram message formatter."""

from bongo_signals.telegram import format_signal


def test_format_signal():
    sig = {
        "symbol": "SPYUSDT",
        "direction": "SHORT",
        "score": 3,
        "fibo_4h": "[0.786,1]",
        "id": "abc123",
        "confluences": ["4h fibo [0.786,1]", "1h fibo [1,1.25]", "1d fibo [1.5,1.618]"],
    }

    msg = format_signal(sig)
    assert "🚨 SPYUSDT SHORT" in msg
    assert "SIGNAL" not in msg  # the word "SIGNAL" is not part of the message
    assert "Score: 3" in msg
    assert "4h fibo [0.786,1]" in msg  # 4h fibo listed as a confluence
    assert "1h fibo [1,1.25]" in msg
    assert "1d fibo [1.5,1.618]" in msg
    # the internal dedupe id is not exposed to Telegram
    assert "abc123" not in msg
    assert "id:" not in msg
