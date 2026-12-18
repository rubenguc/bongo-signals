"""Tests for the 4h Fibonacci confluence strategy rule."""

from trading_bot.engine import Snapshot
from trading_bot.signals.strategy import evaluate_confluence


def _snapshot(start: float, end: float, symbol: str = "BTCUSDT", interval: str = "4h"):
    return Snapshot(
        symbol=symbol,
        interval=interval,
        captured_at=1,
        phase_direction=None,
        prev_phase_start_price=start,
        prev_phase_start_time=None,
        prev_phase_end_price=end,
        prev_phase_end_time=None,
        current_price=None,
        price_position=None,
        fibo_levels=[],
        pivots=[],
    )


def test_down_phase_upper_bound_inclusive():
    # previous DOWN phase: start=100 (high), end=80 (low), diff=20
    c = evaluate_confluence(_snapshot(100.0, 80.0), current_price=95.72)
    assert c.in_zone is True
    assert round(c.position, 3) == 0.786
    assert c.prev_phase_direction == -1


def test_down_phase_lower_bound_inclusive():
    c = evaluate_confluence(_snapshot(100.0, 80.0), current_price=92.36)
    assert c.in_zone is True
    assert round(c.position, 3) == 0.618


def test_down_phase_below_zone():
    c = evaluate_confluence(_snapshot(100.0, 80.0), current_price=90.0)  # pos 0.5
    assert c.in_zone is False


def test_down_phase_above_zone():
    c = evaluate_confluence(_snapshot(100.0, 80.0), current_price=100.0)  # pos 1.0
    assert c.in_zone is False


def test_up_phase_position_and_direction():
    # previous UP phase: start=80 (low), end=100 (high), diff=-20
    c = evaluate_confluence(_snapshot(80.0, 100.0), current_price=87.64)
    assert round(c.position, 3) == 0.618
    assert c.prev_phase_direction == 1
    assert c.in_zone is True


def test_missing_prev_phase():
    snap = Snapshot(
        symbol="BTCUSDT",
        interval="4h",
        captured_at=1,
        phase_direction=None,
        prev_phase_start_price=None,
        prev_phase_start_time=None,
        prev_phase_end_price=None,
        prev_phase_end_time=None,
        current_price=None,
        price_position=None,
        fibo_levels=[],
        pivots=[],
    )
    c = evaluate_confluence(snap, current_price=100.0)
    assert c.in_zone is False
    assert c.position is None
    assert c.prev_phase_direction is None
