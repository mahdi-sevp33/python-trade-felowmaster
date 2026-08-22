"""
Trade plan orchestration for Phase 4 order rules.

Given a trigger candle (the candle, on the point's own timeframe, that
closed beyond an important price point) and a direction, builds the
full staged trade plan:

  1) entry_price   = trigger close +/- 0.13%
  2) initial SL     = trigger low/high -/+ 0.1%
  3) target_1       = next 1H/4H/1D point beyond entry (15M excluded)
  6) require (target_1 - entry) / (entry - SL) >= 2.0 to open at all
  4) at target_1: close 70% of the position
  5) after target_1 touched (if trend still in trade direction):
       new SL      = target_1 -/+ 1%
       target_2    = next 1H/4H/1D point beyond target_1

Stage 2 is informational at planning time -- whether to actually take it
depends on the live trend when target_1 is touched, which this function
cannot know in advance.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from data.models import PricePointManager
from strategy import config
from strategy.risk_reward import calculate_risk_reward, passes_min_rr
from risk.stop_loss import calculate_initial_stop_loss, calculate_trailing_stop_loss
from risk.take_profit import calculate_entry_price, select_next_target


@dataclass
class TradeStage:
    stage: int
    stop_loss: float
    close_pct: float                  # fraction of the position closed at this stage
    target_price: Optional[float] = None
    target_timeframe: Optional[str] = None


@dataclass
class TradePlan:
    symbol: str
    direction: str
    valid: bool
    trigger_timeframe: Optional[str] = None
    entry_price: Optional[float] = None
    initial_stop_loss: Optional[float] = None
    target_1: Optional[float] = None
    target_1_timeframe: Optional[str] = None
    risk_reward_initial: Optional[float] = None
    stages: List[TradeStage] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)


def build_trade_plan(
    symbol: str,
    direction: str,
    trigger_candle: dict,
    point_manager: PricePointManager,
) -> TradePlan:
    """
    trigger_candle: dict with 'open', 'high', 'low', 'close', and
    optionally 'timeframe' (the timeframe the broken point belongs to --
    the trigger candle is a candle on that same timeframe, per rule #1).
    """
    reasons = []

    entry_price = calculate_entry_price(direction, trigger_candle["close"])
    initial_sl = calculate_initial_stop_loss(
        direction, trigger_candle["low"], trigger_candle["high"]
    )

    target_1_point = select_next_target(direction, entry_price, point_manager)
    if target_1_point is None:
        reasons.append("No valid 1H/4H/1D target found for target_1")
        return TradePlan(
            symbol=symbol, direction=direction, valid=False,
            trigger_timeframe=trigger_candle.get("timeframe"),
            entry_price=entry_price, initial_stop_loss=initial_sl,
            reasons=reasons,
        )
    target_1 = target_1_point.price

    try:
        rr = calculate_risk_reward(direction, entry_price, initial_sl, target_1)
    except ValueError as e:
        reasons.append(f"Risk/reward calculation failed: {e}")
        return TradePlan(
            symbol=symbol, direction=direction, valid=False,
            trigger_timeframe=trigger_candle.get("timeframe"),
            entry_price=entry_price, initial_stop_loss=initial_sl,
            target_1=target_1, target_1_timeframe=target_1_point.timeframe,
            reasons=reasons,
        )

    if not passes_min_rr(rr, min_rr=config.MIN_RR_INITIAL):
        reasons.append(f"Initial RR {rr:.2f} below minimum {config.MIN_RR_INITIAL}")
        return TradePlan(
            symbol=symbol, direction=direction, valid=False,
            trigger_timeframe=trigger_candle.get("timeframe"),
            entry_price=entry_price, initial_stop_loss=initial_sl,
            target_1=target_1, target_1_timeframe=target_1_point.timeframe,
            risk_reward_initial=rr, reasons=reasons,
        )
    reasons.append(f"Initial RR {rr:.2f} meets minimum {config.MIN_RR_INITIAL} -> opening position")

    stage_1 = TradeStage(
        stage=1,
        stop_loss=initial_sl,
        close_pct=config.PARTIAL_CLOSE_PCT,
        target_price=target_1,
        target_timeframe=target_1_point.timeframe,
    )

    trailing_sl = calculate_trailing_stop_loss(direction, target_1)
    target_2_point = select_next_target(direction, target_1, point_manager)

    if target_2_point is not None:
        stage_2 = TradeStage(
            stage=2,
            stop_loss=trailing_sl,
            close_pct=1.0 - config.PARTIAL_CLOSE_PCT,
            target_price=target_2_point.price,
            target_timeframe=target_2_point.timeframe,
        )
    else:
        reasons.append("No target beyond target_1 yet -- stage 2 holds with trailing stop only")
        stage_2 = TradeStage(
            stage=2,
            stop_loss=trailing_sl,
            close_pct=1.0 - config.PARTIAL_CLOSE_PCT,
            target_price=None,
            target_timeframe=None,
        )

    return TradePlan(
        symbol=symbol,
        direction=direction,
        valid=True,
        trigger_timeframe=trigger_candle.get("timeframe"),
        entry_price=entry_price,
        initial_stop_loss=initial_sl,
        target_1=target_1,
        target_1_timeframe=target_1_point.timeframe,
        risk_reward_initial=rr,
        stages=[stage_1, stage_2],
        reasons=reasons,
    )
