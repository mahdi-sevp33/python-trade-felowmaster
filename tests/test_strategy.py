"""
Tests for Phase 3: entry (breakout), confirmation (trend/EMA/volume),
strategy orchestration, price points, and signal storage.

Run with:
    pytest tests/test_strategy.py -v
"""

import os
import sys
import shutil

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from data.models import PricePoint, PricePointManager
from strategy.entry import detect_breakout
from strategy.confirmation import (
    determine_trend,
    classify_ema_state,
    analyze_ema,
    classify_volume_strength,
    analyze_breakout_volume,
)
from strategy.targets import select_take_profit
from strategy.risk_reward import (
    select_stop_loss_reference,
    calculate_stop_loss,
    calculate_risk_reward,
    passes_min_rr,
)
from strategy.strategy import evaluate
from strategy.signals import TradeSignal
from storage.signals import save_signal, save_signals, load_signals, load_actionable_signals


# ============================================================
# PricePoint model (Section 15)
# ============================================================

def test_price_point_creation_all_timeframes():
    p1d = PricePoint(price=105000, timeframe="1D")
    p4h = PricePoint(price=101500, timeframe="4H")
    p1h = PricePoint(price=100200, timeframe="1H")
    p15m = PricePoint(price=99900, timeframe="15M")
    assert p1d.timeframe_rank > p4h.timeframe_rank > p1h.timeframe_rank > p15m.timeframe_rank


def test_price_point_rejects_unknown_timeframe():
    try:
        PricePoint(price=100, timeframe="5M")
        assert False, "Expected ValueError for unknown timeframe"
    except ValueError:
        pass


def test_manager_by_timeframe():
    manager = PricePointManager([
        PricePoint(price=100, timeframe="1H"),
        PricePoint(price=200, timeframe="1H"),
        PricePoint(price=300, timeframe="4H"),
    ])
    assert len(manager.by_timeframe("1H")) == 2
    assert len(manager.by_timeframe("4H")) == 1


def test_highest_timeframe_resolves_correctly():
    points = [
        PricePoint(price=100, timeframe="15M"),
        PricePoint(price=105, timeframe="1H"),
        PricePoint(price=110, timeframe="4H"),
    ]
    winner = PricePointManager.highest_timeframe(points)
    assert winner.timeframe == "4H"


def test_load_from_json(tmp_path_factory=None):
    # Build a temp JSON file and load it back.
    import json
    import tempfile

    data = {
        "points": [
            {"price": 105000, "timeframe": "1D", "importance": "very_high", "label": "top"},
            {"price": 99900, "timeframe": "15M"},
        ]
    }
    fd, path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)
        manager = PricePointManager.load_from_json(path)
        assert len(manager.all()) == 2
        assert manager.all()[0].price == 105000
        assert manager.all()[0].label == "top"
        assert manager.all()[1].timeframe == "15M"
    finally:
        os.remove(path)


# ============================================================
# Entry: breakout detection (Section 3-4)
# ============================================================

def test_breakout_close_above_resistance():
    pm = PricePointManager([PricePoint(price=100, timeframe="1H")])
    event = detect_breakout(current_close=101, previous_close=99, point_manager=pm)
    assert event is not None
    assert event.direction == "BULLISH"
    assert event.point.price == 100


def test_breakout_close_below_support():
    pm = PricePointManager([PricePoint(price=100, timeframe="1H")])
    event = detect_breakout(current_close=99, previous_close=101, point_manager=pm)
    assert event is not None
    assert event.direction == "BEARISH"


def test_breakout_wick_crosses_but_close_returns_below():
    # Only closes are ever passed in -- a wick crossing never reaches this
    # function at all. Simulate "close never actually broke out":
    pm = PricePointManager([PricePoint(price=100, timeframe="1H")])
    event = detect_breakout(current_close=98, previous_close=97, point_manager=pm)
    assert event is None


def test_breakout_wick_crosses_but_close_returns_above():
    pm = PricePointManager([PricePoint(price=100, timeframe="1H")])
    event = detect_breakout(current_close=103, previous_close=104, point_manager=pm)
    assert event is None


def test_breakout_exact_close_equal_to_point_not_broken():
    pm = PricePointManager([PricePoint(price=100, timeframe="1H")])
    event = detect_breakout(current_close=100, previous_close=98, point_manager=pm)
    assert event is None


def test_breakout_already_broken_point_does_not_retrigger():
    pm = PricePointManager([PricePoint(price=100, timeframe="1H")])
    event = detect_breakout(current_close=105, previous_close=102, point_manager=pm)
    assert event is None


def test_breakout_multiple_points_highest_timeframe_wins():
    pm = PricePointManager([
        PricePoint(price=100, timeframe="15M"),
        PricePoint(price=100, timeframe="1H"),
        PricePoint(price=100, timeframe="4H"),
    ])
    event = detect_breakout(current_close=101, previous_close=99, point_manager=pm)
    assert event.point.timeframe == "4H"


# ============================================================
# Confirmation: EMA (Section 6-7)
# ============================================================

def test_ema_basic_bullish():
    state = classify_ema_state(curr_fast=105, curr_slow=100, prev_fast=104, prev_slow=100)
    assert state.direction == "BULLISH"


def test_ema_basic_bearish():
    state = classify_ema_state(curr_fast=95, curr_slow=100, prev_fast=96, prev_slow=100)
    assert state.direction == "BEARISH"


def test_ema_fresh_bullish_crossover():
    state = classify_ema_state(curr_fast=101, curr_slow=100, prev_fast=99, prev_slow=100)
    assert state.fresh_bullish_crossover is True
    assert state.fresh_bearish_crossover is False


def test_ema_fresh_bearish_crossover():
    state = classify_ema_state(curr_fast=99, curr_slow=100, prev_fast=101, prev_slow=100)
    assert state.fresh_bearish_crossover is True
    assert state.fresh_bullish_crossover is False


def test_ema_widening_bullish_gap():
    state = classify_ema_state(curr_fast=105, curr_slow=100, prev_fast=103, prev_slow=100)
    assert state.gap_widening is True


def test_ema_widening_bearish_gap():
    state = classify_ema_state(curr_fast=95, curr_slow=100, prev_fast=97, prev_slow=100)
    assert state.gap_widening is True


def test_ema_narrowing_gap():
    state = classify_ema_state(curr_fast=103, curr_slow=100, prev_fast=105, prev_slow=100)
    assert state.gap_widening is False


def test_analyze_ema_requires_at_least_two_rows():
    df = pd.DataFrame([{"close": 100}])
    try:
        analyze_ema(df)
        assert False, "Expected ValueError"
    except ValueError:
        pass


def test_analyze_ema_uptrend_produces_bullish_direction():
    closes = [90 + i for i in range(60)]
    df = pd.DataFrame([{"close": c} for c in closes])
    state = analyze_ema(df)
    assert state.direction == "BULLISH"


def test_analyze_ema_downtrend_produces_bearish_direction():
    closes = [150 - i for i in range(60)]
    df = pd.DataFrame([{"close": c} for c in closes])
    state = analyze_ema(df)
    assert state.direction == "BEARISH"


# ============================================================
# Confirmation: 1H trend filter (Section 8)
# ============================================================

def test_trend_bullish_when_previous_close_higher():
    closes = [100 + i for i in range(15)]
    df = pd.DataFrame([{"close": c} for c in closes])
    assert determine_trend(df, lookback=10) == "BULLISH"


def test_trend_bearish_when_previous_close_lower():
    closes = [100 - i for i in range(15)]
    df = pd.DataFrame([{"close": c} for c in closes])
    assert determine_trend(df, lookback=10) == "BEARISH"


def test_trend_raises_on_insufficient_history():
    df = pd.DataFrame([{"close": c} for c in range(5)])
    try:
        determine_trend(df, lookback=10)
        assert False, "Expected ValueError"
    except ValueError:
        pass


# ============================================================
# Confirmation: volume classification (Section 9)
# ============================================================

def test_volume_strong():
    assert classify_volume_strength(volume=200, average=100, threshold=0.10) == "STRONG"


def test_volume_good_close_to_average():
    assert classify_volume_strength(volume=105, average=100, threshold=0.10) == "GOOD"


def test_volume_weak():
    assert classify_volume_strength(volume=50, average=100, threshold=0.10) == "WEAK"


def test_volume_excludes_breakout_candle_from_average():
    rows = [{"volume": 10} for _ in range(20)] + [{"volume": 1000}]
    df = pd.DataFrame(rows)
    state = analyze_breakout_volume(df, lookback=20, close_threshold=0.10)
    assert abs(state.average_volume - 10) < 1e-9
    assert state.strength == "STRONG"


def test_analyze_breakout_volume_requires_enough_history():
    df = pd.DataFrame([{"volume": v} for v in range(5)])
    try:
        analyze_breakout_volume(df, lookback=20)
        assert False, "Expected ValueError"
    except ValueError:
        pass


# ============================================================
# Target selection (Section 12)
# ============================================================

def test_target_excludes_15m_points():
    pm = PricePointManager([PricePoint(price=110, timeframe="15M")])
    target = select_take_profit("BUY", entry_price=100, point_manager=pm)
    assert target is None


def test_target_allows_1h_point():
    pm = PricePointManager([PricePoint(price=110, timeframe="1H")])
    target = select_take_profit("BUY", entry_price=100, point_manager=pm)
    assert target is not None and target.price == 110


def test_target_allows_4h_point():
    pm = PricePointManager([PricePoint(price=110, timeframe="4H")])
    target = select_take_profit("BUY", entry_price=100, point_manager=pm)
    assert target is not None and target.price == 110


def test_target_allows_1d_point():
    pm = PricePointManager([PricePoint(price=110, timeframe="1D")])
    target = select_take_profit("BUY", entry_price=100, point_manager=pm)
    assert target is not None and target.price == 110


def test_target_rejects_wrong_direction():
    pm = PricePointManager([PricePoint(price=90, timeframe="1H")])
    target = select_take_profit("BUY", entry_price=100, point_manager=pm)
    assert target is None


def test_target_picks_nearest_for_sell():
    pm = PricePointManager([
        PricePoint(price=80, timeframe="1H"),
        PricePoint(price=90, timeframe="4H"),
    ])
    target = select_take_profit("SELL", entry_price=100, point_manager=pm)
    assert target.price == 90


# ============================================================
# Stop loss (Section 13)
# ============================================================

def test_stop_loss_buy_one_percent_below_support():
    sl = calculate_stop_loss("BUY", reference_price=100, percent=0.01)
    assert abs(sl - 99.0) < 1e-9


def test_stop_loss_sell_one_percent_above_resistance():
    sl = calculate_stop_loss("SELL", reference_price=100, percent=0.01)
    assert abs(sl - 101.0) < 1e-9


def test_stop_loss_reference_selection_buy_nearest_below():
    pm = PricePointManager([
        PricePoint(price=90, timeframe="1H"),
        PricePoint(price=95, timeframe="15M"),
    ])
    ref = select_stop_loss_reference("BUY", entry_price=100, point_manager=pm)
    assert ref.price == 95


# ============================================================
# Risk/Reward (Section 14)
# ============================================================

def test_rr_exactly_two_accepted():
    rr = calculate_risk_reward("BUY", entry=100, stop_loss=95, take_profit=110)
    assert abs(rr - 2.0) < 1e-9
    assert passes_min_rr(rr) is True


def test_rr_greater_than_two_accepted():
    rr = calculate_risk_reward("BUY", entry=100, stop_loss=95, take_profit=130)
    assert rr > 2.0
    assert passes_min_rr(rr) is True


def test_rr_less_than_two_rejected():
    rr = calculate_risk_reward("BUY", entry=100, stop_loss=95, take_profit=105)
    assert rr < 2.0
    assert passes_min_rr(rr) is False


# ============================================================
# Complete strategy pipeline (Section 21)
# ============================================================

def _build_uptrend_1h_df(n=60, start=90):
    closes = [start + i for i in range(n)]
    return pd.DataFrame([
        {"open": c - 0.5, "high": c + 1, "low": c - 1, "close": c, "volume": 1000}
        for c in closes
    ])


def _build_downtrend_1h_df(n=60, start=150):
    closes = [start - i for i in range(n)]
    return pd.DataFrame([
        {"open": c + 0.5, "high": c + 1, "low": c - 1, "close": c, "volume": 1000}
        for c in closes
    ])


def _build_bullish_breakout_15m_df():
    rows = [
        {"open": 99, "high": 99.5, "low": 98.5, "close": 99, "volume": 100}
        for _ in range(24)
    ]
    rows.append({"open": 99, "high": 102.5, "low": 99, "close": 102, "volume": 300})
    return pd.DataFrame(rows)


def _build_bearish_breakout_15m_df():
    rows = [
        {"open": 101, "high": 101.5, "low": 100.5, "close": 101, "volume": 100}
        for _ in range(24)
    ]
    rows.append({"open": 101, "high": 101, "low": 97.5, "close": 98, "volume": 300})
    return pd.DataFrame(rows)


def test_strategy_valid_buy_signal():
    df_1h = _build_uptrend_1h_df()
    df_15m = _build_bullish_breakout_15m_df()
    pm = PricePointManager([
        PricePoint(price=100, timeframe="1H"),
        PricePoint(price=130, timeframe="1H"),
    ])
    result = evaluate("SOL/USDT", df_15m, df_1h, pm)
    assert result.signal == "BUY"
    assert result.entry_price == 102
    assert result.take_profit == 130
    assert result.risk_reward >= 2.0


def test_strategy_valid_sell_signal():
    df_1h = _build_downtrend_1h_df()
    df_15m = _build_bearish_breakout_15m_df()
    pm = PricePointManager([
        PricePoint(price=100, timeframe="1H"),
        PricePoint(price=70, timeframe="1H"),
    ])
    result = evaluate("SOL/USDT", df_15m, df_1h, pm)
    assert result.signal == "SELL"
    assert result.entry_price == 98
    assert result.take_profit == 70
    assert result.risk_reward >= 2.0


def test_strategy_no_signal_when_no_breakout():
    df_1h = _build_uptrend_1h_df()
    df_15m = pd.DataFrame([
        {"open": 99, "high": 99.5, "low": 98.5, "close": 99, "volume": 100}
        for _ in range(25)
    ])
    pm = PricePointManager([PricePoint(price=100, timeframe="1H")])
    result = evaluate("SOL/USDT", df_15m, df_1h, pm)
    assert result.signal == "NO_SIGNAL"


def test_strategy_no_signal_wrong_trend():
    df_1h = _build_downtrend_1h_df()
    df_15m = _build_bullish_breakout_15m_df()
    pm = PricePointManager([
        PricePoint(price=100, timeframe="1H"),
        PricePoint(price=130, timeframe="1H"),
    ])
    result = evaluate("SOL/USDT", df_15m, df_1h, pm)
    assert result.signal == "NO_SIGNAL"
    assert any("trend" in r.lower() for r in result.reasons)


def test_strategy_no_signal_no_valid_target():
    df_1h = _build_uptrend_1h_df()
    df_15m = _build_bullish_breakout_15m_df()
    pm = PricePointManager([PricePoint(price=100, timeframe="1H")])
    result = evaluate("SOL/USDT", df_15m, df_1h, pm)
    assert result.signal == "NO_SIGNAL"
    assert any("target" in r.lower() for r in result.reasons)


def test_strategy_no_signal_rr_too_low():
    df_1h = _build_uptrend_1h_df()
    df_15m = _build_bullish_breakout_15m_df()
    pm = PricePointManager([
        PricePoint(price=100, timeframe="1H"),
        PricePoint(price=103, timeframe="1H"),
    ])
    result = evaluate("SOL/USDT", df_15m, df_1h, pm)
    assert result.signal == "NO_SIGNAL"
    assert any("RR" in r for r in result.reasons)


def test_strategy_no_signal_incomplete_candle_data():
    df_1h = _build_uptrend_1h_df()
    df_15m = pd.DataFrame([{"open": 99, "high": 99.5, "low": 98.5, "close": 99, "volume": 100}])
    pm = PricePointManager([PricePoint(price=100, timeframe="1H")])
    result = evaluate("SOL/USDT", df_15m, df_1h, pm)
    assert result.signal == "NO_SIGNAL"


# ============================================================
# Signal storage (storage/signals.py)
# ============================================================

def _temp_signals_path():
    return os.path.join("test_output_tmp", "signals_test.csv")


def _cleanup_temp_output():
    if os.path.exists("test_output_tmp"):
        shutil.rmtree("test_output_tmp")


def test_save_and_load_signal():
    _cleanup_temp_output()
    try:
        path = _temp_signals_path()
        signal = TradeSignal(
            signal="BUY", symbol="SOL/USDT", timeframe="15m",
            entry_price=100, stop_loss=95, take_profit=110, risk_reward=2.0,
            reasons=["test reason"],
        )
        save_signal(signal, filename=path)
        df = load_signals(filename=path)
        assert len(df) == 1
        assert df.iloc[0]["signal"] == "BUY"
        assert df.iloc[0]["reasons"] == "test reason"
    finally:
        _cleanup_temp_output()


def test_save_signal_appends_not_overwrites():
    _cleanup_temp_output()
    try:
        path = _temp_signals_path()
        s1 = TradeSignal(signal="BUY", symbol="SOL/USDT", timeframe="15m", reasons=["first"])
        s2 = TradeSignal(signal="SELL", symbol="SOL/USDT", timeframe="15m", reasons=["second"])
        save_signal(s1, filename=path)
        save_signal(s2, filename=path)
        df = load_signals(filename=path)
        assert len(df) == 2
    finally:
        _cleanup_temp_output()


def test_load_actionable_signals_excludes_no_signal():
    _cleanup_temp_output()
    try:
        path = _temp_signals_path()
        signals = [
            TradeSignal(signal="BUY", symbol="SOL/USDT", timeframe="15m", reasons=["a"]),
            TradeSignal.no_signal("SOL/USDT", "15m", reasons=["b"]),
            TradeSignal(signal="SELL", symbol="SOL/USDT", timeframe="15m", reasons=["c"]),
        ]
        save_signals(signals, filename=path)
        all_df = load_signals(filename=path)
        actionable_df = load_actionable_signals(filename=path)
        assert len(all_df) == 3
        assert len(actionable_df) == 2
        assert set(actionable_df["signal"]) == {"BUY", "SELL"}
    finally:
        _cleanup_temp_output()


def test_load_signals_missing_file_returns_empty_dataframe():
    df = load_signals(filename="does_not_exist_signals.csv")
    assert df.empty


if __name__ == "__main__":
    test_functions = [obj for name, obj in list(globals().items()) if name.startswith("test_")]
    for fn in test_functions:
        fn()
    print(f"All {len(test_functions)} Phase 3 tests passed.")
