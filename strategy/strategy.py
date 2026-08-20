"""
Phase 3 strategy orchestration (Section 10-11).

Combines entry.py (breakout detection), confirmation.py (1H trend, EMA,
volume), targets.py, and risk_reward.py into a single BUY/SELL/NO_SIGNAL
decision. Never places orders (Section 16) -- only returns a
TradeSignal for Phase 4/5 to act on.

No exchange API calls happen here (Section 23) -- this function works
purely on supplied DataFrames and a PricePointManager, so the exact same
code can run live or inside a backtest.
"""

import pandas as pd

from data.models import PricePointManager
from strategy import config
from strategy.entry import detect_breakout
from strategy.confirmation import determine_trend, analyze_ema, analyze_breakout_volume
from strategy.risk_reward import (
    select_stop_loss_reference,
    calculate_stop_loss,
    calculate_risk_reward,
    passes_min_rr,
)
from strategy.signals import TradeSignal
from strategy.targets import select_take_profit


def evaluate(
    symbol: str,
    df_15m: pd.DataFrame,
    df_1h: pd.DataFrame,
    point_manager: PricePointManager,
) -> TradeSignal:
    """
    df_15m, df_1h: CLOSED candles only, oldest first (Section 4, 18 --
    never pass an in-progress candle). The last row of df_15m is the
    breakout candle being evaluated right now.
    """
    reasons = []

    # ---- 1) Entry: breakout detection (Section 3-4) ----
    if len(df_15m) < 2:
        reasons.append("Not enough closed 15M candles to detect breakout")
        return TradeSignal.no_signal(symbol, "15m", reasons)

    current_close = df_15m["close"].iloc[-1]
    previous_close = df_15m["close"].iloc[-2]

    breakout = detect_breakout(current_close, previous_close, point_manager)
    if breakout is None:
        reasons.append("No confirmed breakout on the latest closed 15M candle")
        return TradeSignal.no_signal(symbol, "15m", reasons)

    direction = "BUY" if breakout.direction == "BULLISH" else "SELL"
    reasons.append(
        f"{breakout.direction} breakout of {breakout.point.timeframe} "
        f"point {breakout.point.price} (close={current_close})"
    )

    # ---- 2) Confirmation: 1H trend filter (Section 8) ----
    try:
        trend = determine_trend(df_1h)
    except ValueError as e:
        reasons.append(f"Trend filter unavailable: {e}")
        return TradeSignal.no_signal(symbol, "15m", reasons)

    expected_trend = "BULLISH" if direction == "BUY" else "BEARISH"
    if trend != expected_trend:
        reasons.append(f"1H trend is {trend}, expected {expected_trend} for {direction}")
        return TradeSignal.no_signal(symbol, "15m", reasons)
    reasons.append(f"1H trend confirms {trend}")

    # ---- 3) Confirmation: EMA20/EMA50 condition on 1H (Section 6-7) ----
    try:
        ema_state = analyze_ema(df_1h)
    except ValueError as e:
        reasons.append(f"EMA analysis unavailable: {e}")
        return TradeSignal.no_signal(symbol, "15m", reasons)

    expected_ema_direction = "BULLISH" if direction == "BUY" else "BEARISH"
    if ema_state.direction != expected_ema_direction:
        reasons.append(
            f"1H EMA20/50 direction is {ema_state.direction}, "
            f"expected {expected_ema_direction} for {direction}"
        )
        return TradeSignal.no_signal(symbol, "15m", reasons)

    fresh_crossover = ema_state.fresh_bullish_crossover or ema_state.fresh_bearish_crossover
    reasons.append(
        f"1H EMA {ema_state.direction} (gap={ema_state.gap:.4f}, "
        f"widening={ema_state.gap_widening}, fresh_crossover={fresh_crossover})"
    )

    # ---- 4) Confirmation: 15M breakout volume (Section 9) ----
    try:
        volume_state = analyze_breakout_volume(df_15m)
    except ValueError as e:
        reasons.append(f"Volume analysis unavailable: {e}")
        return TradeSignal.no_signal(symbol, "15m", reasons)

    reasons.append(
        f"Breakout volume {volume_state.breakout_volume:.2f} vs avg "
        f"{volume_state.average_volume:.2f} -> {volume_state.strength}"
    )

    # ---- 5) Target selection (Section 12, 1H/4H/1D only) ----
    entry_price = current_close
    take_profit_point = select_take_profit(direction, entry_price, point_manager)
    if take_profit_point is None:
        reasons.append("No valid 1H/4H/1D target found in trade direction")
        return TradeSignal.no_signal(symbol, "15m", reasons)
    take_profit = take_profit_point.price
    reasons.append(f"Take profit target: {take_profit} ({take_profit_point.timeframe})")

    # ---- 6) Stop loss (Section 13) ----
    sl_reference = select_stop_loss_reference(direction, entry_price, point_manager)
    if sl_reference is None:
        reasons.append("No valid support/resistance point found for stop loss")
        return TradeSignal.no_signal(symbol, "15m", reasons)
    stop_loss = calculate_stop_loss(direction, sl_reference.price)
    reasons.append(
        f"Stop loss: {stop_loss:.4f} (from {sl_reference.timeframe} point {sl_reference.price})"
    )

    # ---- 7) Risk/Reward (Section 14) ----
    try:
        rr = calculate_risk_reward(direction, entry_price, stop_loss, take_profit)
    except ValueError as e:
        reasons.append(f"Risk/reward calculation failed: {e}")
        return TradeSignal.no_signal(symbol, "15m", reasons)

    if not passes_min_rr(rr):
        reasons.append(f"RR {rr:.2f} below minimum {config.MIN_RR}")
        return TradeSignal.no_signal(symbol, "15m", reasons)
    reasons.append(f"RR {rr:.2f} meets minimum {config.MIN_RR}")

    # ---- Final signal ----
    candle_time = None
    if "datetime" in df_15m.columns:
        candle_time = df_15m["datetime"].iloc[-1]

    return TradeSignal(
        signal=direction,
        symbol=symbol,
        timeframe="15m",
        entry_price=entry_price,
        stop_loss=stop_loss,
        take_profit=take_profit,
        risk_reward=rr,
        breakout_point=breakout.point.price,
        breakout_timeframe=breakout.point.timeframe,
        trend=trend,
        ema20=ema_state.ema20,
        ema50=ema_state.ema50,
        ema_gap=ema_state.gap,
        ema_gap_widening=ema_state.gap_widening,
        fresh_crossover=fresh_crossover,
        volume=volume_state.breakout_volume,
        average_volume_20=volume_state.average_volume,
        volume_strength=volume_state.strength,
        candle_time=candle_time,
        reasons=reasons,
    )
