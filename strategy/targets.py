"""
Take-profit target selection (Section 12).

15M points are excluded from Take Profit selection by hard rule -- they
can only be used for entry/breakout or stop loss. Only 1H, 4H, and 1D
points are eligible, and the NEAREST valid one in the trade's direction
is selected.
"""

from typing import Optional

from data.models import PricePoint, PricePointManager
from strategy import config


def select_take_profit(
    direction: str,
    entry_price: float,
    point_manager: PricePointManager,
) -> Optional[PricePoint]:
    """
    direction: "BUY" or "SELL"
    BUY:  target must be > entry_price.
    SELL: target must be < entry_price.

    Returns the nearest valid point, or None if no valid target exists
    (this becomes a NO_SIGNAL condition upstream, Section 17).
    """
    eligible = [p for p in point_manager.all() if p.timeframe in config.TP_ELIGIBLE_TIMEFRAMES]

    if direction == "BUY":
        candidates = [p for p in eligible if p.price > entry_price]
        if not candidates:
            return None
        return min(candidates, key=lambda p: p.price)  # nearest above entry

    if direction == "SELL":
        candidates = [p for p in eligible if p.price < entry_price]
        if not candidates:
            return None
        return max(candidates, key=lambda p: p.price)  # nearest below entry

    raise ValueError(f"Unknown direction: {direction}")
