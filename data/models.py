"""
Core data models shared across the bot.

Keeping these as plain dataclasses (rather than passing raw lists/dicts
around) gives every later phase — indicators, strategy, risk, execution —
a single, typed, well-understood shape of what a "candle" is.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

import pandas as pd


@dataclass
class Candle:
    """A single OHLCV candle."""
    timestamp: int       # raw exchange timestamp, milliseconds since epoch
    datetime: datetime   # human-readable UTC datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class OHLCVSeries:
    """A sequence of candles for one symbol + timeframe."""
    symbol: str
    timeframe: str
    candles: List[Candle]

    def __len__(self) -> int:
        return len(self.candles)

    def to_dataframe(self) -> pd.DataFrame:
        """Convert to a pandas DataFrame for analysis/CSV export."""
        return pd.DataFrame(
            [
                {
                    "datetime": c.datetime,
                    "open": c.open,
                    "high": c.high,
                    "low": c.low,
                    "close": c.close,
                    "volume": c.volume,
                }
                for c in self.candles
            ]
        )

    def latest(self) -> Candle:
        """Return the most recent candle."""
        if not self.candles:
            raise ValueError("OHLCVSeries has no candles")
        return self.candles[-1]


# ---------------------------------------------------------------------
# Price points — manually-specified, EXACT price levels (not zones) that
# the user considers important support/resistance. Loaded from a JSON
# file (price_points.json, next to main.py) rather than a database or
# a dedicated module, since the user maintains these by hand.
# ---------------------------------------------------------------------

# Priority ranking used when multiple points are broken simultaneously
# and when picking Take-Profit targets. Higher = more important.
TIMEFRAME_IMPORTANCE_RANK = {
    "1D": 4,
    "4H": 3,
    "1H": 2,
    "15M": 1,
}


@dataclass
class PricePoint:
    price: float
    timeframe: str                 # "1D", "4H", "1H", or "15M"
    importance: str = "normal"     # free-form label, e.g. "very_high"
    label: Optional[str] = None    # optional description, e.g. "major_resistance"

    def __post_init__(self):
        if self.timeframe not in TIMEFRAME_IMPORTANCE_RANK:
            raise ValueError(
                f"Unknown timeframe '{self.timeframe}'. "
                f"Expected one of {list(TIMEFRAME_IMPORTANCE_RANK)}"
            )

    @property
    def timeframe_rank(self) -> int:
        """Higher = more important timeframe (1D=4 ... 15M=1)."""
        return TIMEFRAME_IMPORTANCE_RANK[self.timeframe]


class PricePointManager:
    """In-memory store of PricePoints, with query helpers for the strategy."""

    def __init__(self, points: Optional[List[PricePoint]] = None):
        self.points: List[PricePoint] = list(points) if points else []

    def add(self, point: PricePoint) -> None:
        self.points.append(point)

    def all(self) -> List[PricePoint]:
        return list(self.points)

    def by_timeframe(self, timeframe: str) -> List[PricePoint]:
        return [p for p in self.points if p.timeframe == timeframe]

    @staticmethod
    def highest_timeframe(points: List[PricePoint]) -> Optional[PricePoint]:
        """
        Resolve multiple simultaneously-broken points by picking the one
        from the highest-priority timeframe (1D > 4H > 1H > 15M).

        Assumption (user-confirmed): highest timeframe wins when several
        points are broken by the same candle close.
        """
        if not points:
            return None
        return max(points, key=lambda p: p.timeframe_rank)

    @classmethod
    def load_from_json(cls, path: str) -> "PricePointManager":
        """
        Load price points from a JSON file, e.g. price_points.json sitting
        next to main.py:

            {
              "points": [
                {"price": 105000, "timeframe": "1D", "importance": "very_high", "label": "major_resistance"},
                {"price": 101500, "timeframe": "4H"},
                {"price": 100200, "timeframe": "1H"},
                {"price": 99900,  "timeframe": "15M"}
              ]
            }

        Only "price" and "timeframe" are required per entry; "importance"
        and "label" are optional.
        """
        with open(path, "r") as f:
            data = json.load(f)

        points = [PricePoint(**entry) for entry in data.get("points", [])]
        return cls(points)
