"""
Stop-loss validation and calculation for Phase 4.
"""

from strategy import config
from strategy.signals import TradeSignal


def validate_stop_loss(signal: TradeSignal) -> bool:
    if signal.entry_price is None or signal.stop_loss is None:
        return False
    if signal.signal == "BUY":
        return signal.stop_loss < signal.entry_price
    if signal.signal == "SELL":
        return signal.stop_loss > signal.entry_price
    return False


def stop_loss_distance(signal: TradeSignal) -> float:
    if not validate_stop_loss(signal):
        raise ValueError(f"Invalid stop loss for signal: {signal.signal}")
    return abs(signal.entry_price - signal.stop_loss)


def stop_loss_distance_pct(signal: TradeSignal) -> float:
    return stop_loss_distance(signal) / signal.entry_price * 100


def calculate_atr_stop_loss(direction: str, entry_price: float, atr_value: float, multiplier: float = 1.5) -> float:
    if direction == "BUY":
        return entry_price - (atr_value * multiplier)
    if direction == "SELL":
        return entry_price + (atr_value * multiplier)
    raise ValueError(f"Unknown direction: {direction}")


def initial_stop_loss_from_trigger_candle(
    direction: str,
    trigger_high: float,
    trigger_low: float,
    buffer_pct: float = None,
) -> float:
    """
    BUY:  SL = trigger candle's LOW  * (1 - buffer_pct)   [0.1% below low]
    SELL: SL = trigger candle's HIGH * (1 + buffer_pct)   [0.1% above high]
    """
    buffer_pct = buffer_pct if buffer_pct is not None else config.TRIGGER_SL_BUFFER_PCT
    if direction == "BUY":
        return trigger_low * (1 - buffer_pct)
    if direction == "SELL":
        return trigger_high * (1 + buffer_pct)
    raise ValueError(f"Unknown direction: {direction}")


def trailing_stop_after_target(
    direction: str,
    target_price: float,
    buffer_pct: float = None,
) -> float:
    """
    After target_1 is touched, the stop loss trails to just beyond that
    target: BUY -> 1% below target_1; SELL -> 1% above target_1.
    """
    buffer_pct = buffer_pct if buffer_pct is not None else config.TRAILING_SL_BUFFER_PCT
    if direction == "BUY":
        return target_price * (1 - buffer_pct)
    if direction == "SELL":
        return target_price * (1 + buffer_pct)
    raise ValueError(f"Unknown direction: {direction}")


def calculate_initial_stop_loss(
    direction: str,
    trigger_low: float,
    trigger_high: float,
    offset_pct: float = None,
) -> float:
    """
    Initial stop loss (Phase 4 order rule #2):
    BUY:  0.1% below the trigger candle's LOW
    SELL: 0.1% above the trigger candle's HIGH
    """
    offset_pct = offset_pct if offset_pct is not None else settings_offset()
    if direction == "BUY":
        return trigger_low * (1 - offset_pct)
    if direction == "SELL":
        return trigger_high * (1 + offset_pct)
    raise ValueError(f"Unknown direction: {direction}")


def calculate_trailing_stop_loss(
    direction: str,
    touched_target_price: float,
    offset_pct: float = None,
) -> float:
    """
    Stop loss after target_1 is touched (Phase 4 order rule #5):
    BUY:  1% below target_1
    SELL: 1% above target_1
    """
    from strategy import config
    offset_pct = offset_pct if offset_pct is not None else config.TRAILING_SL_OFFSET_PCT
    if direction == "BUY":
        return touched_target_price * (1 - offset_pct)
    if direction == "SELL":
        return touched_target_price * (1 + offset_pct)
    raise ValueError(f"Unknown direction: {direction}")


def settings_offset() -> float:
    from strategy import config
    return config.INITIAL_SL_OFFSET_PCT
