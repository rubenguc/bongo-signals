"""Tests for the Telegram notifier."""

import httpx
import pytest

from trading_bot.notifiers.telegram import TelegramError, TelegramNotifier, format_signal


class _FakeResp:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
        self.text = ""

    def json(self):
        return self._payload


class _FakeClient:
    def __init__(self, timeout=0.0):
        self.timeout = timeout
        self.sent = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def post(self, url, json):
        self.sent.append((url, json))
        return _FakeResp(200, {"ok": True})


def test_enabled_flag():
    assert TelegramNotifier("", "").enabled is False
    assert TelegramNotifier("tok", "").enabled is False
    assert TelegramNotifier("", "123").enabled is False
    assert TelegramNotifier("tok", "123").enabled is True


def test_format_signal():
    class S:
        symbol = "SPYUSDT"
        direction = "SHORT"
        score = 3
        fibo_4h = "[0.786,1]"
        id = "abc123"
        confluences = ["4h fibo [0.786,1]", "1h fibo [1,1.25]", "1d fibo [1.5,1.618]"]

    msg = format_signal(S())
    assert "🚨 SPYUSDT SHORT" in msg
    assert "SIGNAL" not in msg  # the word "SIGNAL" is not part of the message
    assert "Score: 3" in msg
    assert "4h fibo [0.786,1]" in msg  # 4h fibo listed as a confluence
    assert "1h fibo [1,1.25]" in msg
    assert "1d fibo [1.5,1.618]" in msg
    # the internal dedupe id is not exposed to Telegram
    assert "abc123" not in msg
    assert "id:" not in msg


def test_send_ok(monkeypatch):
    monkeypatch.setattr(httpx, "Client", _FakeClient)
    n = TelegramNotifier("tok", "123")
    assert n.send("hello") is True


def test_send_error_raises(monkeypatch):
    class _BadClient(_FakeClient):
        def post(self, url, json):
            return _FakeResp(400, {"ok": False, "description": "bad"})

    monkeypatch.setattr(httpx, "Client", _BadClient)
    n = TelegramNotifier("tok", "123")
    with pytest.raises(TelegramError):
        n.send("hello")


def test_send_when_disabled_is_noop():
    n = TelegramNotifier("", "")
    assert n.send("hello") is False
