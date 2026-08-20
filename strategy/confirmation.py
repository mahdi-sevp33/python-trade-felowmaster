"""
Confirmation logic (Section 6-9) -- once entry.py detects a breakout,
this module checks whether the surrounding market conditions confirm
it: 1H trend, 1H EMA20/EMA50 state, and 15M breakout volume.

Three independent confirmation checks live here, each returning
structured, multi-valued information rather than a single boolean --
the strategy layer decides how to weigh them, this module just measures
them (Section 10: "must NOT blindly require every condition to have the
same weight").
"""

from dataclasses import dataclass

import pandas as pd

from strategy import config


# ============================================================
# 1H trend filter (Section 8)
# ============================================================

def determine_trend(df_1h: pd.DataFrame, lookback: int = None) -> str:
    """
    df_1h must contain only CLOSED 1h candles, oldest first, with the
    most recent CLOSED candle as the last row (this is the "previous
    closed 1H candle" referenced in the spec, since the forming candle
    is never included in a closed-candles-only series).

    Returns "BULLISH" if that candle's close is above the close from
    `lookback` candles earlier, otherwise "BEARISH". This is a separate
    signal from the EMA20/EMA50 state below -- both are preserved
    independently, never collapsed into one flag.
    """
    lookback = lookback or config.TREND_LOOKBACK

    if len(df_1h) < lookback + 1:
        raise ValueError(
            f"Need at least {lookback + 1} closed 1H candles to determine "
            f"trend, got {len(df_1h)}"
        )

    previous_close = df_1h["close"].iloc[-1]
    close_n_ago = df_1h["close"].iloc[-1 - lookback]

    return "BULLISH" if previous_close > close_n_ago else "BEARISH"


# ============================================================
# EMA20/EMA50 condition on 1H (Section 6-7)
# ============================================================

@dataclass
class EMAState:
    ema20: float
    ema50: float
    direction: str              # "BULLISH", "BEARISH", or "FLAT"
    gap: float                   # ema20 - ema50 (signed)
    gap_widening: bool            # is |gap| bigger than the previous candle's |gap|
    fresh_bullish_crossover: bool
    fresh_bearish_crossover: bool


def classify_ema_state(
    curr_fast: float,
    curr_slow: float,
    prev_fast: float,
    prev_slow: float,
) -> EMAState:
    """
    Pure classification: given this candle's and the previous candle's
    fast/slow EMA values, determine direction, gap-widening, and
    crossover. Kept separate from analyze_ema() (which computes these
    numbers from real candle data) so this logic can be unit tested
    with exact, deterministic inputs.

    Distinguishes three separate pieces of information (Section 6-7):
        - basic direction        (EMA20 vs EMA50 right now)
        - strengthening/widening   (gap bigger than last candle's gap)
        - fresh crossover          (direction just flipped this candle)
    """
    curr_gap = curr_fast - curr_slow
    prev_gap = prev_fast - prev_slow

    if curr_fast > curr_slow:
        direction = "BULLISH"
    elif curr_fast < curr_slow:
        direction = "BEARISH"
    else:
        direction = "FLAT"

    # Assumption (user-confirmed): ANY increase in gap magnitude counts
    # as widening/strengthening -- no minimum % threshold required.
    gap_widening = abs(curr_gap) > abs(prev_gap)

    fresh_bullish = prev_fast <= prev_slow and curr_fast > curr_slow
    fresh_bearish = prev_fast >= prev_slow and curr_fast < curr_slow

    return EMAState(
        ema20=curr_fast,
        ema50=curr_slow,
        direction=direction,
        gap=curr_gap,
        gap_widening=gap_widening,
        fresh_bullish_crossover=fresh_bullish,
        fresh_bearish_crossover=fresh_bearish,
    )


def analyze_ema(df_1h: pd.DataFrame) -> EMAState:
    """
    df_1h must contain only CLOSED 1h candles, oldest first, with at
    least 2 rows so a previous-candle comparison is possible.
    """
    from indicators.ema import add_emas  # local import keeps this module import-order agnostic

    if len(df_1h) < 2:
        raise ValueError("Need at least 2 closed 1H candles for EMA analysis")

    df = add_emas(df_1h, periods=[config.EMA_FAST_PERIOD, config.EMA_SLOW_PERIOD])
    fast_col = f"ema_{config.EMA_FAST_PERIOD}"
    slow_col = f"ema_{config.EMA_SLOW_PERIOD}"

    return classify_ema_state(
        curr_fast=df[fast_col].iloc[-1],
        curr_slow=df[slow_col].iloc[-1],
        prev_fast=df[fast_col].iloc[-2],
        prev_slow=df[slow_col].iloc[-2],
    )


# ============================================================
# 15M breakout volume classification (Section 9)
# ============================================================

@dataclass
class VolumeState:
    breakout_volume: float
    average_volume: float
    strength: str  # "STRONG", "GOOD", or "WEAK"


def classify_volume_strength(volume: float, average: float, threshold: float) -> str:
    """
    STRONG: volume is more than `threshold` above the average.
    GOOD:   volume is within +/-`threshold` of the average ("close to average").
    WEAK:   volume is more than `threshold` below the average.
    """
    if volume > average * (1 + threshold):
        return "STRONG"
    if volume >= average * (1 - threshold):
        return "GOOD"
    return "WEAK"


def analyze_breakout_volume(
    df_15m: pd.DataFrame,
    lookback: int = None,
    close_threshold: float = None,
) -> VolumeState:
    """
    df_15m must contain only CLOSED 15m candles, oldest first, with the
    breakout candle as the LAST row. The average is computed from the
    `lookback` candles immediately before it -- the breakout candle
    itself is excluded (Section 9), otherwise a huge breakout volume
    would inflate its own baseline and could never register as STRONG.
    """
    lookback = lookback or config.VOLUME_LOOKBACK
    close_threshold = (
        close_threshold if close_threshold is not None else config.VOLUME_CLOSE_THRESHOLD
    )

    if len(df_15m) < lookback + 1:
        raise ValueError(
            f"Need at least {lookback + 1} closed 15M candles for volume "
            f"analysis, got {len(df_15m)}"
        )

    breakout_volume = df_15m["volume"].iloc[-1]
    average_volume = df_15m["volume"].iloc[-1 - lookback : -1].mean()

    strength = classify_volume_strength(breakout_volume, average_volume, close_threshold)

    return VolumeState(
        breakout_volume=breakout_volume,
        average_volume=average_volume,
        strength=strength,
    )
