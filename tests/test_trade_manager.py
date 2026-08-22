"""
Tests for Phase 4 order rules: entry/SL offsets, staged targets, and
the RR gate, implemented across risk/stop_loss.py, risk/take_profit.py,
and risk/trade_manager.py.

Run with:
    pytest tests/test_trade_manager.py -v
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from data.models import PricePoint, PricePointManager
from risk.stop_loss import calculate_initial_stop_loss, calculate_trailing_stop_loss
from risk.take_profit import calculate_entry_price, select_next_target
from risk.trade_manager import build_trade_plan


# ---- entry / stop loss offsets ----

def test_entry_price_buy_offset_up():
    entry = calculate_entry_price("BUY", trigger_close=100)
    assert abs(entry - 100.13) < 1e-9


def test_entry_price_sell_offset_down():
    entry = calculate_entry_price("SELL", trigger_close=100)
    assert abs(entry - 99.87) < 1e-9


def test_initial_stop_loss_buy_below_low():
    sl = calculate_initial_stop_loss("BUY", trigger_low=95, trigger_high=101)
    assert abs(sl - 94.905) < 1e-9  # 95 * (1 - 0.001)


def test_initial_stop_loss_sell_above_high():
    sl = calculate_initial_stop_loss("SELL", trigger_low=95, trigger_high=101)
    assert abs(sl - 101.101) < 1e-9  # 101 * (1 + 0.001)


def test_trailing_stop_loss_buy_below_target():
    sl = calculate_trailing_stop_loss("BUY", touched_target_price=110)
    assert abs(sl - 108.9) < 1e-9  # 110 * (1 - 0.01)


def test_trailing_stop_loss_sell_above_target():
    sl = calculate_trailing_stop_loss("SELL", touched_target_price=90)
    assert abs(sl - 90.9) < 1e-9  # 90 * (1 + 0.01)


# ---- target selection ----

def test_select_next_target_excludes_15m():
    pm = PricePointManager([PricePoint(price=110, timeframe="15M")])
    target = select_next_target("BUY", reference_price=100, point_manager=pm)
    assert target is None


def test_select_next_target_allows_1h_4h_1d():
    pm = PricePointManager([
        PricePoint(price=110, timeframe="1H"),
        PricePoint(price=120, timeframe="4H"),
        PricePoint(price=130, timeframe="1D"),
    ])
    target = select_next_target("BUY", reference_price=100, point_manager=pm)
    assert target.price == 110  # nearest


# ---- full trade plan ----

def _trigger_candle(close=100, low=98, high=101, timeframe="1H"):
    return {"open": 99, "high": high, "low": low, "close": close, "timeframe": timeframe}


def test_trade_plan_valid_buy_with_two_stages():
    pm = PricePointManager([
        PricePoint(price=110, timeframe="1H"),   # target_1
        PricePoint(price=130, timeframe="4H"),   # target_2
    ])
    plan = build_trade_plan("SOL/USDT", "BUY", _trigger_candle(close=100, low=98), pm)

    assert plan.valid is True
    assert abs(plan.entry_price - 100.13) < 1e-9
    assert abs(plan.initial_stop_loss - 97.902) < 1e-6  # 98 * 0.999
    assert plan.target_1 == 110
    assert plan.risk_reward_initial >= 2.0

    assert len(plan.stages) == 2
    stage_1, stage_2 = plan.stages
    assert stage_1.close_pct == 0.70
    assert stage_1.target_price == 110
    assert abs(stage_2.stop_loss - 108.9) < 1e-9  # 110 * 0.99
    assert stage_2.target_price == 130
    assert abs(stage_2.close_pct - 0.30) < 1e-9


def test_trade_plan_valid_sell_with_two_stages():
    pm = PricePointManager([
        PricePoint(price=90, timeframe="1H"),
        PricePoint(price=70, timeframe="4H"),
    ])
    plan = build_trade_plan("SOL/USDT", "SELL", _trigger_candle(close=100, low=98, high=101), pm)

    assert plan.valid is True
    assert abs(plan.entry_price - 99.87) < 1e-9
    assert abs(plan.initial_stop_loss - 101.101) < 1e-6
    assert plan.target_1 == 90
    assert plan.risk_reward_initial >= 2.0

    stage_1, stage_2 = plan.stages
    assert stage_1.close_pct == 0.70
    assert abs(stage_2.stop_loss - 90.9) < 1e-9  # 90 * 1.01
    assert stage_2.target_price == 70


def test_trade_plan_no_target_1_available():
    pm = PricePointManager([PricePoint(price=110, timeframe="15M")])  # excluded from targets
    plan = build_trade_plan("SOL/USDT", "BUY", _trigger_candle(), pm)
    assert plan.valid is False
    assert any("target" in r.lower() for r in plan.reasons)


def test_trade_plan_rejected_on_low_rr():
    # target_1 far too close to entry relative to stop distance -> RR < 2.
    pm = PricePointManager([PricePoint(price=101, timeframe="1H")])
    plan = build_trade_plan("SOL/USDT", "BUY", _trigger_candle(close=100, low=98), pm)
    assert plan.valid is False
    assert any("RR" in r for r in plan.reasons)


def test_trade_plan_stage_2_none_when_no_further_target():
    pm = PricePointManager([PricePoint(price=110, timeframe="1H")])  # only target_1, no target_2
    plan = build_trade_plan("SOL/USDT", "BUY", _trigger_candle(close=100, low=98), pm)
    assert plan.valid is True
    stage_2 = plan.stages[1]
    assert stage_2.target_price is None
    assert stage_2.stop_loss is not None  # trailing stop still set


if __name__ == "__main__":
    test_functions = [obj for name, obj in list(globals().items()) if name.startswith("test_")]
    for fn in test_functions:
        fn()
    print(f"All {len(test_functions)} Phase 4 trade-manager tests passed.")
