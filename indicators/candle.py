"""
Candlestick pattern recognition.

Detects common single/two-candle patterns (doji, engulfing, hammer,
shooting star) used later in Phase 3 as entry/confirmation signals.
"""

import pandas as pd

from data.models import OHLCVSeries


def is_bullish(df: pd.DataFrame) -> pd.Series:
    """Close finished above open."""
    return df["close"] > df["open"]


def is_bearish(df: pd.DataFrame) -> pd.Series:
    """Close finished below open."""
    return df["close"] < df["open"]


def body_size(df: pd.DataFrame) -> pd.Series:
    """Absolute size of the candle body (open-close distance)."""
    return (df["close"] - df["open"]).abs()


def candle_range(df: pd.DataFrame) -> pd.Series:
    """Full high-low range of the candle."""
    return df["high"] - df["low"]


def upper_wick(df: pd.DataFrame) -> pd.Series:
    """Length of the upper wick (above the body)."""
    return df["high"] - df[["open", "close"]].max(axis=1)


def lower_wick(df: pd.DataFrame) -> pd.Series:
    """Length of the lower wick (below the body)."""
    return df[["open", "close"]].min(axis=1) - df["low"]


def detect_doji(df: pd.DataFrame, threshold: float = 0.1) -> pd.Series:
    """
    Doji: body is a very small fraction of the candle's full range,
    signaling indecision. threshold=0.1 means body <= 10% of range.
    """
    rng = candle_range(df).replace(0, pd.NA)
    ratio = body_size(df) / rng
    return (ratio <= threshold).fillna(False)


def detect_bullish_engulfing(df: pd.DataFrame) -> pd.Series:
    """
    Bullish engulfing: previous candle bearish, current candle bullish,
    and the current body fully engulfs the previous candle's body.
    """
    prev_open = df["open"].shift(1)
    prev_close = df["close"].shift(1)
    prev_bearish = prev_close < prev_open
    curr_bullish = is_bullish(df)
    engulfs = (df["open"] <= prev_close) & (df["close"] >= prev_open)
    return (prev_bearish & curr_bullish & engulfs).fillna(False)


def detect_bearish_engulfing(df: pd.DataFrame) -> pd.Series:
    """
    Bearish engulfing: previous candle bullish, current candle bearish,
    and the current body fully engulfs the previous candle's body.
    """
    prev_open = df["open"].shift(1)
    prev_close = df["close"].shift(1)
    prev_bullish = prev_close > prev_open
    curr_bearish = is_bearish(df)
    engulfs = (df["open"] >= prev_close) & (df["close"] <= prev_open)
    return (prev_bullish & curr_bearish & engulfs).fillna(False)


def detect_hammer(df: pd.DataFrame, wick_ratio: float = 2.0) -> pd.Series:
    """
    Hammer: small body near the top of the range, long lower wick,
    little/no upper wick — potential bullish reversal signal.
    """
    body = body_size(df)
    lower = lower_wick(df)
    upper = upper_wick(df)
    return (lower >= body * wick_ratio) & (upper <= body)


def detect_shooting_star(df: pd.DataFrame, wick_ratio: float = 2.0) -> pd.Series:
    """
    Shooting star: small body near the bottom of the range, long upper
    wick, little/no lower wick — potential bearish reversal signal.
    """
    body = body_size(df)
    lower = lower_wick(df)
    upper = upper_wick(df)
    return (upper >= body * wick_ratio) & (lower <= body)


def add_candle_patterns(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with boolean pattern columns added."""
    df = df.copy()
    df["is_bullish"] = is_bullish(df)
    df["is_bearish"] = is_bearish(df)
    df["is_doji"] = detect_doji(df)
    df["is_bullish_engulfing"] = detect_bullish_engulfing(df)
    df["is_bearish_engulfing"] = detect_bearish_engulfing(df)
    df["is_hammer"] = detect_hammer(df)
    df["is_shooting_star"] = detect_shooting_star(df)
    return df


def add_candle_patterns_to_series(series: OHLCVSeries) -> pd.DataFrame:
    """Convenience wrapper: takes an OHLCVSeries directly instead of a DataFrame."""
    df = series.to_dataframe()
    return add_candle_patterns(df)
