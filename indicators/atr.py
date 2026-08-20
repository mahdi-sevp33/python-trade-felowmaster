"""
Average True Range (ATR) indicator.

ATR measures volatility: how much price typically moves per candle,
accounting for gaps between candles (not just high-low range). Used
later in Phase 4 for stop-loss / take-profit distance sizing.
"""

from typing import Optional

import pandas as pd

from config import settings
from data.models import OHLCVSeries


def calculate_true_range(df: pd.DataFrame) -> pd.Series:
    """
    True Range = the largest of:
      - current high - current low
      - abs(current high - previous close)
      - abs(current low - previous close)
    The last two account for gaps between candles.
    """
    prev_close = df["close"].shift(1)
    tr1 = df["high"] - df["low"]
    tr2 = (df["high"] - prev_close).abs()
    tr3 = (df["low"] - prev_close).abs()
    return pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)


def calculate_atr(df: pd.DataFrame, period: Optional[int] = None) -> pd.Series:
    """
    ATR = Wilder's smoothed moving average of True Range.
    Approximated here with an EWM using alpha = 1/period, which is the
    standard way to reproduce Wilder's smoothing with pandas.
    """
    period = period or settings.ATR_PERIOD
    tr = calculate_true_range(df)
    return tr.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()


def add_atr(df: pd.DataFrame, period: Optional[int] = None) -> pd.DataFrame:
    """Return a copy of df with an 'atr_<period>' column added."""
    period = period or settings.ATR_PERIOD
    df = df.copy()
    df[f"atr_{period}"] = calculate_atr(df, period)
    return df


def add_atr_to_series(series: OHLCVSeries, period: Optional[int] = None) -> pd.DataFrame:
    """Convenience wrapper: takes an OHLCVSeries directly instead of a DataFrame."""
    df = series.to_dataframe()
    return add_atr(df, period)
