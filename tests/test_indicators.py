"""
Tests for Phase 2 indicators: EMA, ATR, volume, candlestick patterns.

Run with:
    pytest tests/test_indicators.py -v
"""

import os
import sys

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from indicators.ema import calculate_ema, add_emas
from indicators.atr import calculate_true_range, calculate_atr, add_atr
from indicators.volume import calculate_volume_ma, detect_volume_spike, add_volume_indicators
from indicators.candle import (
    detect_doji,
    detect_bullish_engulfing,
    detect_bearish_engulfing,
    detect_hammer,
    detect_shooting_star,
    add_candle_patterns,
)


def make_df(rows):
    """Helper: build a minimal OHLCV DataFrame from a list of dicts."""
    return pd.DataFrame(rows)


# ---------- EMA ----------

def test_ema_constant_price_equals_price():
    # If price never changes, EMA should equal that constant price.
    df = make_df([{"close": 100.0} for _ in range(10)])
    ema = calculate_ema(df, period=5)
    assert all(abs(v - 100.0) < 1e-9 for v in ema)


def test_ema_reacts_faster_with_shorter_period():
    # A short-period EMA should move closer to a sudden price jump
    # than a long-period EMA, within the same number of candles.
    closes = [100.0] * 20 + [200.0] * 5
    df = make_df([{"close": c} for c in closes])
    df = add_emas(df, periods=[3, 30])
    last = df.iloc[-1]
    assert last["ema_3"] > last["ema_30"]


def test_add_emas_creates_expected_columns():
    df = make_df([{"close": c} for c in range(1, 11)])
    df = add_emas(df, periods=[9, 21])
    assert "ema_9" in df.columns
    assert "ema_21" in df.columns


# ---------- ATR ----------

def test_true_range_basic():
    df = make_df([
        {"high": 110, "low": 100, "close": 105},
        {"high": 115, "low": 108, "close": 112},
    ])
    tr = calculate_true_range(df)
    # First row: no previous close, TR = high - low = 10
    assert abs(tr.iloc[0] - 10) < 1e-9
    # Second row: max(115-108=7, |115-105|=10, |108-105|=3) = 10
    assert abs(tr.iloc[1] - 10) < 1e-9


def test_atr_constant_range_converges_to_that_range():
    # Every candle has the same high-low range and no gaps -> ATR should
    # converge to that constant range after the warm-up period.
    rows = [{"high": 110, "low": 100, "close": 105} for _ in range(30)]
    df = make_df(rows)
    atr = calculate_atr(df, period=14)
    assert abs(atr.iloc[-1] - 10) < 1e-6


def test_add_atr_creates_column():
    rows = [{"high": 110, "low": 100, "close": 105} for _ in range(20)]
    df = make_df(rows)
    df = add_atr(df, period=14)
    assert "atr_14" in df.columns


# ---------- Volume ----------

def test_volume_ma_basic():
    df = make_df([{"volume": v} for v in [10, 20, 30, 40, 50]])
    ma = calculate_volume_ma(df, period=5)
    assert abs(ma.iloc[-1] - 30) < 1e-9


def test_detect_volume_spike():
    # 20 candles of steady volume=10, then one spike to 100.
    rows = [{"volume": 10} for _ in range(20)] + [{"volume": 100}]
    df = make_df(rows)
    spikes = detect_volume_spike(df, period=20, multiplier=2.0)
    assert spikes.iloc[-1] == True
    assert spikes.iloc[10] == False


def test_add_volume_indicators_creates_columns():
    df = make_df([{"volume": v} for v in range(1, 25)])
    df = add_volume_indicators(df, period=20)
    assert "volume_ma_20" in df.columns
    assert "volume_spike" in df.columns


# ---------- Candlestick patterns ----------

def test_detect_doji():
    df = make_df([
        {"open": 100.0, "high": 105.0, "low": 95.0, "close": 100.2},  # tiny body -> doji
        {"open": 100.0, "high": 110.0, "low": 90.0, "close": 108.0},  # large body -> not doji
    ])
    doji = detect_doji(df, threshold=0.1)
    assert doji.iloc[0] == True
    assert doji.iloc[1] == False


def test_detect_bullish_engulfing():
    df = make_df([
        {"open": 105.0, "high": 106.0, "low": 99.0, "close": 100.0},   # bearish candle
        {"open": 99.5, "high": 107.0, "low": 99.0, "close": 106.0},    # bullish, engulfs prev body
    ])
    result = detect_bullish_engulfing(df)
    assert result.iloc[0] == False  # no previous candle to compare
    assert result.iloc[1] == True


def test_detect_bearish_engulfing():
    df = make_df([
        {"open": 100.0, "high": 106.0, "low": 99.0, "close": 105.0},   # bullish candle
        {"open": 105.5, "high": 106.0, "low": 98.0, "close": 99.0},    # bearish, engulfs prev body
    ])
    result = detect_bearish_engulfing(df)
    assert result.iloc[0] == False
    assert result.iloc[1] == True


def test_detect_hammer():
    # Small body near the top, long lower wick, tiny upper wick.
    df = make_df([
        {"open": 100.0, "high": 100.3, "low": 90.0, "close": 100.2},
    ])
    result = detect_hammer(df, wick_ratio=2.0)
    assert result.iloc[0] == True


def test_detect_shooting_star():
    # Small body near the bottom, long upper wick, tiny lower wick.
    df = make_df([
        {"open": 100.0, "high": 110.0, "low": 99.9, "close": 100.2},
    ])
    result = detect_shooting_star(df, wick_ratio=2.0)
    assert result.iloc[0] == True


def test_add_candle_patterns_creates_expected_columns():
    df = make_df([
        {"open": 100.0, "high": 105.0, "low": 95.0, "close": 102.0},
        {"open": 102.0, "high": 108.0, "low": 101.0, "close": 106.0},
    ])
    df = add_candle_patterns(df)
    expected_cols = {
        "is_bullish", "is_bearish", "is_doji",
        "is_bullish_engulfing", "is_bearish_engulfing",
        "is_hammer", "is_shooting_star",
    }
    assert expected_cols.issubset(set(df.columns))


if __name__ == "__main__":
    test_ema_constant_price_equals_price()
    test_ema_reacts_faster_with_shorter_period()
    test_add_emas_creates_expected_columns()
    test_true_range_basic()
    test_atr_constant_range_converges_to_that_range()
    test_add_atr_creates_column()
    test_volume_ma_basic()
    test_detect_volume_spike()
    test_add_volume_indicators_creates_columns()
    test_detect_doji()
    test_detect_bullish_engulfing()
    test_detect_bearish_engulfing()
    test_detect_hammer()
    test_detect_shooting_star()
    test_add_candle_patterns_creates_expected_columns()
    print("All Phase 2 tests passed.")
