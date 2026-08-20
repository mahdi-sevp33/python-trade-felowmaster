"""
Volume-based indicators.

Tracks whether current volume is unusually high relative to its recent
average — used later as a confirmation factor in Phase 3 (e.g. only
trust a breakout if it comes with a volume spike).
"""

from typing import Optional

import pandas as pd

from data.models import OHLCVSeries

DEFAULT_VOLUME_MA_PERIOD = 20
DEFAULT_SPIKE_MULTIPLIER = 2.0


def calculate_volume_ma(df: pd.DataFrame, period: int = DEFAULT_VOLUME_MA_PERIOD) -> pd.Series:
    """Rolling average volume over the given period."""
    return df["volume"].rolling(window=period, min_periods=period).mean()


def detect_volume_spike(
    df: pd.DataFrame,
    period: int = DEFAULT_VOLUME_MA_PERIOD,
    multiplier: float = DEFAULT_SPIKE_MULTIPLIER,
) -> pd.Series:
    """True where current volume exceeds `multiplier`x its rolling average."""
    vol_ma = calculate_volume_ma(df, period)
    return df["volume"] > (vol_ma * multiplier)


def add_volume_indicators(
    df: pd.DataFrame,
    period: int = DEFAULT_VOLUME_MA_PERIOD,
    multiplier: float = DEFAULT_SPIKE_MULTIPLIER,
) -> pd.DataFrame:
    """Return a copy of df with volume MA and spike-detection columns added."""
    df = df.copy()
    df[f"volume_ma_{period}"] = calculate_volume_ma(df, period)
    df["volume_spike"] = detect_volume_spike(df, period, multiplier)
    return df


def add_volume_indicators_to_series(
    series: OHLCVSeries,
    period: int = DEFAULT_VOLUME_MA_PERIOD,
    multiplier: float = DEFAULT_SPIKE_MULTIPLIER,
) -> pd.DataFrame:
    """Convenience wrapper: takes an OHLCVSeries directly instead of a DataFrame."""
    df = series.to_dataframe()
    return add_volume_indicators(df, period, multiplier)
