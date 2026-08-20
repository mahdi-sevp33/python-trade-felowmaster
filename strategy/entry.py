"""
Entry condition logic (Section 3-4, 25) -- determines whether a CLOSED
15M candle has just broken an important price point, which is the
trigger for a candidate trade setup.

Only candle closes are ever compared against price points -- never
high/low -- so an intrabar wick crossing a level and closing back on
the same side never triggers a false breakout (Section 4).

A point counts as broken only on the specific TRANSITION candle: the
previous closed candle was on one side of the point, and the current
closed candle closed beyond it. This prevents an already-broken point
from re-triggering a "breakout" on every subsequent candle forever.
This transition rule was not explicitly specified in the original
strategy document -- flagged as an added assumption, necessary for
NO_SIGNAL (Section 17) to ever apply to a previously-broken level.
"""

from dataclasses import dataclass
from typing import Optional

from data.models import PricePoint, PricePointManager


@dataclass
class BreakoutEvent:
    direction: str      # "BULLISH" or "BEARISH"
    point: PricePoint   # the point that was broken
    close: float         # the closing price that confirmed the break


def detect_breakout(
    current_close: float,
    previous_close: float,
    point_manager: PricePointManager,
) -> Optional[BreakoutEvent]:
    """
    Compare the current and previous CLOSED candle closes against every
    known price point. Returns the single resolved BreakoutEvent, or
    None if nothing was freshly broken (a NO_SIGNAL condition upstream).

    A point exactly equal to current_close does NOT count as broken --
    the close must be strictly beyond it (Section 3 examples use >, <).

    If multiple points are broken by the same close, resolve using the
    highest-timeframe-wins rule (Section 2, 25) via
    PricePointManager.highest_timeframe().
    """
    fresh_bullish = [
        p for p in point_manager.all()
        if previous_close <= p.price < current_close
    ]
    fresh_bearish = [
        p for p in point_manager.all()
        if previous_close >= p.price > current_close
    ]

    if fresh_bullish and not fresh_bearish:
        point = PricePointManager.highest_timeframe(fresh_bullish)
        return BreakoutEvent(direction="BULLISH", point=point, close=current_close)

    if fresh_bearish and not fresh_bullish:
        point = PricePointManager.highest_timeframe(fresh_bearish)
        return BreakoutEvent(direction="BEARISH", point=point, close=current_close)

    if fresh_bullish and fresh_bearish:
        # Both sides broken by the same close -- only possible with an
        # inconsistent point set. Resolve using the same highest-timeframe
        # rule across both candidate sets.
        best_bull = PricePointManager.highest_timeframe(fresh_bullish)
        best_bear = PricePointManager.highest_timeframe(fresh_bearish)
        if best_bull.timeframe_rank >= best_bear.timeframe_rank:
            return BreakoutEvent(direction="BULLISH", point=best_bull, close=current_close)
        return BreakoutEvent(direction="BEARISH", point=best_bear, close=current_close)

    return None
