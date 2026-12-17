"""Tests for Fibonacci ratio construction and level calculation."""

from trading_bot.indicators.fibo import build_fibo_ratios, fibo_levels
from trading_bot.indicators.zigzag import Pivot


def test_default_ratio_list_matches_pine():
    ratios = build_fibo_ratios()
    expected = [
        0.0,
        0.382,
        0.5,
        0.618,
        0.786,
        1.0,
        1.25,
        1.5,
        1.618,
        2.0,
        2.25,
        2.5,
        2.618,
        3.0,
        3.25,
        3.5,
        3.618,
    ]
    assert [round(r, 3) for r in ratios] == expected


def test_extensions_disabled():
    ratios = build_fibo_ratios(enable_ext=False)
    assert [round(r, 3) for r in ratios] == [0.0, 0.382, 0.5, 0.618, 0.786]


def test_retracement_toggles():
    ratios = build_fibo_ratios(
        enable_382=False, enable_500=False, enable_618=False, enable_786=False, enable_ext=False
    )
    assert ratios == [0.0]


def test_max_extension_controls_integer_part():
    ratios = build_fibo_ratios(
        enable_382=False,
        enable_500=False,
        enable_618=False,
        enable_786=False,
        max_extension=2.0,
    )
    # int(2.0) = 2 -> x in {1, 2}, plus .25/.5/.618 sub-extensions
    assert [round(r, 3) for r in ratios] == [
        0.0,
        1.0,
        1.25,
        1.5,
        1.618,
        2.0,
        2.25,
        2.5,
        2.618,
    ]


def _pivots():
    # newest first: HIGH@5=2, LOW@4=0, HIGH@2=5, LOW@0=1
    return [
        Pivot(bar_index=5, price=2.0, direction=1),
        Pivot(bar_index=4, price=0.0, direction=-1),
        Pivot(bar_index=2, price=5.0, direction=1),
        Pivot(bar_index=0, price=1.0, direction=0),
    ]


def test_fibo_levels_math():
    levels = fibo_levels(_pivots(), [0.0, 0.5, 1.0, 1.618])
    # price0 = pivots[1].price = 0.0 ; price1 = pivots[2].price = 5.0 ; diff = 5.0
    prices = [round(lv.price, 4) for lv in levels]
    assert prices == [0.0, 2.5, 5.0, 8.09]


def test_fibo_levels_need_at_least_three_pivots():
    two = [Pivot(bar_index=1, price=2.0, direction=1), Pivot(bar_index=0, price=1.0, direction=0)]
    assert fibo_levels(two, [0.5]) == []


def test_fibo_ratio_matches_pine_label_precision():
    # Pine label: str.tostring(ratio, '#.###') -> 3 decimals
    ratios = build_fibo_ratios()
    label = f"{ratios[1]:.3f}"
    assert label == "0.382"
