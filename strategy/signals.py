"""
TradeSignal data model (Section 16).

Phase 3 only produces this structured signal -- it never places orders.
Phase 4 (risk management) and Phase 5 (execution/backtest) consume it.
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class TradeSignal:
    signal: str  # "BUY", "SELL", or "NO_SIGNAL"
    symbol: str
    timeframe: str  # execution timeframe, "15m"

    entry_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    risk_reward: Optional[float] = None

    breakout_point: Optional[float] = None
    breakout_timeframe: Optional[str] = None

    trend: Optional[str] = None

    ema20: Optional[float] = None
    ema50: Optional[float] = None
    ema_gap: Optional[float] = None
    ema_gap_widening: Optional[bool] = None
    fresh_crossover: Optional[bool] = None

    volume: Optional[float] = None
    average_volume_20: Optional[float] = None
    volume_strength: Optional[str] = None

    candle_time: Optional[object] = None  # datetime of the evaluated 15m candle, if known

    reasons: List[str] = field(default_factory=list)

    @classmethod
    def no_signal(cls, symbol: str, timeframe: str, reasons: List[str]) -> "TradeSignal":
        return cls(signal="NO_SIGNAL", symbol=symbol, timeframe=timeframe, reasons=reasons)
