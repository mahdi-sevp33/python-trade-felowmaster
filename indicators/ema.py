"""
Exponential Moving Average (EMA) indicator.

EMA weights recent candles more heavily than older ones, so it reacts
faster to price changes than a simple moving average. Used later in
Phase 3 for entry/confirmation logic (e.g. price crossing EMA, or
fast EMA crossing slow EMA).
"""

from typing import List, Optional

import pandas as pd

from config import settings
from data.models import OHLCVSeries


def calculate_ema(df: pd.DataFrame, period: int, column: str = "close") -> pd.Series:
    """Calculate a single EMA series for the given period."""
    if len(df) == 0:
        return pd.Series(dtype=float)
    return df[column].ewm(span=period, adjust=False).mean()


def add_emas(
    df: pd.DataFrame,
    periods: Optional[List[int]] = None,
    column: str = "close",
) -> pd.DataFrame:
    """
    Return a copy of df with one new column per EMA period, e.g.
    'ema_9', 'ema_21', 'ema_50' for the default config.settings.EMA_PERIODS.
    """
    periods = periods or settings.EMA_PERIODS
    df = df.copy()
    for period in periods:
        df[f"ema_{period}"] = calculate_ema(df, period, column)
    return df


def add_emas_to_series(
    series: OHLCVSeries,
    periods: Optional[List[int]] = None,
) -> pd.DataFrame:
    """Convenience wrapper: takes an OHLCVSeries directly instead of a DataFrame."""
    df = series.to_dataframe()
    return add_emas(df, periods)
