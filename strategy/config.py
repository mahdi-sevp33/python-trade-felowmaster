"""
Central configuration for Phase 3 strategy logic (Section 22).

Every tunable value used across breakout detection, EMA analysis,
volume analysis, stop-loss, and risk/reward lives here so strategy
optimization never requires touching logic files.
"""

# ---- EMA analysis (Section 6-7) ----
EMA_FAST_PERIOD = 20
EMA_SLOW_PERIOD = 50

# ---- 1H trend filter (Section 8) ----
TREND_LOOKBACK = 10  # compare previous closed 1H close vs. close N candles before it

# ---- Volume analysis (Section 9) ----
VOLUME_LOOKBACK = 20  # candles used for the average; excludes the breakout candle itself

# Assumption (user-confirmed placeholder, change anytime): volume within
# +/-10% of the 20-candle average counts as GOOD. Above that band is
# STRONG, below it is WEAK.
VOLUME_CLOSE_THRESHOLD = 0.10

# ---- Stop loss (Section 13) ----
STOP_LOSS_PERCENT = 0.01  # 1% beyond the reference support/resistance point

# ---- Risk/Reward (Section 14) ----
MIN_RR = 2.0

# ---- Target selection (Section 12) ----
# 15M points are excluded from Take Profit selection by hard rule (not a
# tunable -- this is a structural requirement of the strategy, not a
# parameter to optimize).
TP_ELIGIBLE_TIMEFRAMES = ["1H", "4H", "1D"]

# ---- Simultaneous breakout resolution (Section 25) ----
# Assumption (user-confirmed): when multiple points are broken by the
# same candle close, the point from the highest-priority timeframe wins
# (1D > 4H > 1H > 15M). See points.manager.PricePointManager.highest_timeframe().
