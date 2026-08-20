"""
Stop loss reference selection, stop loss calculation, and risk/reward
filtering (Section 13-14).
"""

from typing import Optional

from data.models import PricePoint, PricePointManager
from strategy import config


def select_stop_loss_reference(
    direction: str,
    entry_price: float,
    point_manager: PricePointManager,
) -> Optional[PricePoint]:
    """
    Select the reference support (BUY) or resistance (SELL) point used
    to calculate the stop loss. Unlike targets, 15M points ARE allowed
    here (Section 13 explicitly permits 15M points for stop loss).

    Assumption: picks the NEAREST point on the protective side of entry
    (closest support below entry for BUY, closest resistance above
    entry for SELL) -- mirroring how a trader places a stop just beyond
    the closest structural level, not the strongest/highest-timeframe one.
    """
    if direction == "BUY":
        candidates = [p for p in point_manager.all() if p.price < entry_price]
        if not candidates:
            return None
        return max(candidates, key=lambda p: p.price)  # nearest below entry

    if direction == "SELL":
        candidates = [p for p in point_manager.all() if p.price > entry_price]
        if not candidates:
            return None
        return min(candidates, key=lambda p: p.price)  # nearest above entry

    raise ValueError(f"Unknown direction: {direction}")


def calculate_stop_loss(direction: str, reference_price: float, percent: float = None) -> float:
    """
    BUY:  SL = support * (1 - STOP_LOSS_PERCENT)
    SELL: SL = resistance * (1 + STOP_LOSS_PERCENT)
    """
    percent = percent if percent is not None else config.STOP_LOSS_PERCENT

    if direction == "BUY":
        return reference_price * (1 - percent)
    if direction == "SELL":
        return reference_price * (1 + percent)
    raise ValueError(f"Unknown direction: {direction}")


def calculate_risk_reward(direction: str, entry: float, stop_loss: float, take_profit: float) -> float:
    """
    BUY:  risk = entry - SL,   reward = TP - entry
    SELL: risk = SL - entry,   reward = entry - TP
    """
    if direction == "BUY":
        risk = entry - stop_loss
        reward = take_profit - entry
    elif direction == "SELL":
        risk = stop_loss - entry
        reward = entry - take_profit
    else:
        raise ValueError(f"Unknown direction: {direction}")

    if risk <= 0:
        raise ValueError(
            f"Invalid risk <= 0 for {direction}: entry={entry}, stop_loss={stop_loss}"
        )

    return reward / risk


def passes_min_rr(rr: float, min_rr: float = None) -> bool:
    min_rr = min_rr if min_rr is not None else config.MIN_RR
    return rr >= min_rr
