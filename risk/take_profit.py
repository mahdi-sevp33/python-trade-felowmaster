"""
Take-profit / target selection and entry-price construction for Phase 4.
"""

from typing import List, Optional

from data.models import PricePoint, PricePointManager
from risk.stop_loss import stop_loss_distance
from strategy import config
from strategy.signals import TradeSignal


def take_profit_distance(signal: TradeSignal) -> float:
    if signal.entry_price is None or signal.take_profit is None:
        raise ValueError("Signal missing entry_price or take_profit")
    return abs(signal.take_profit - signal.entry_price)


def partial_take_profit_levels(signal: TradeSignal, rr_multiples: List[float] = None) -> List[float]:
    """R-multiple based partial exit levels (e.g. 1R, 2R, 3R)."""
    rr_multiples = rr_multiples or [1.0, 2.0, 3.0]
    risk = stop_loss_distance(signal)
    levels = []
    for r in rr_multiples:
        if signal.signal == "BUY":
            levels.append(signal.entry_price + (risk * r))
        elif signal.signal == "SELL":
            levels.append(signal.entry_price - (risk * r))
        else:
            raise ValueError(f"Unknown direction: {signal.signal}")
    return levels


def entry_price_from_trigger_candle(
    direction: str,
    trigger_close: float,
    buffer_pct: float = None,
) -> float:
    """
    BUY:  entry = trigger candle close * (1 + buffer_pct)   [0.13% above close]
    SELL: entry = trigger candle close * (1 - buffer_pct)   [0.13% below close]
    """
    buffer_pct = buffer_pct if buffer_pct is not None else config.ENTRY_BUFFER_PCT
    if direction == "BUY":
        return trigger_close * (1 + buffer_pct)
    if direction == "SELL":
        return trigger_close * (1 - buffer_pct)
    raise ValueError(f"Unknown direction: {direction}")


def select_next_point(
    direction: str,
    reference_price: float,
    point_manager: PricePointManager,
    eligible_timeframes: List[str] = None,
) -> Optional[PricePoint]:
    """
    Nearest point beyond reference_price, restricted to 1H/4H/1D
    (15M points are never used as targets). Used for both target_1
    (relative to entry) and target_2 (relative to target_1's price).
    """
    eligible_timeframes = eligible_timeframes or config.TP_ELIGIBLE_TIMEFRAMES
    eligible = [p for p in point_manager.all() if p.timeframe in eligible_timeframes]

    if direction == "BUY":
        candidates = [p for p in eligible if p.price > reference_price]
        if not candidates:
            return None
        return min(candidates, key=lambda p: p.price)

    if direction == "SELL":
        candidates = [p for p in eligible if p.price < reference_price]
        if not candidates:
            return None
        return max(candidates, key=lambda p: p.price)

    raise ValueError(f"Unknown direction: {direction}")


# Backwards-compatible alias used by strategy/strategy.py (Phase 3).
select_take_profit = select_next_point


def calculate_entry_price(direction: str, trigger_close: float, offset_pct: float = None) -> float:
    """
    Entry price (Phase 4 order rule #1):
    BUY:  0.13% above the trigger candle's close
    SELL: 0.13% below the trigger candle's close
    """
    from strategy import config
    offset_pct = offset_pct if offset_pct is not None else config.ENTRY_OFFSET_PCT
    if direction == "BUY":
        return trigger_close * (1 + offset_pct)
    if direction == "SELL":
        return trigger_close * (1 - offset_pct)
    raise ValueError(f"Unknown direction: {direction}")


def select_next_target(direction: str, reference_price: float, point_manager):
    """
    Next target beyond `reference_price` from 1H/4H/1D points only
    (Phase 4 order rule #3). Reused for both target_1 (reference=entry)
    and target_2 (reference=target_1's price).
    """
    from strategy.targets import select_take_profit
    return select_take_profit(direction, reference_price, point_manager)
