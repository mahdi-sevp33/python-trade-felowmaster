"""
Global configuration for SLAP Bot.

Centralizing config here means every module (data, indicators, strategy,
risk, execution) reads from the same source of truth instead of hardcoding
values in multiple places.
"""

# ---- Exchange ----
EXCHANGE_ID = "lbank"
SYMBOL = "SOL/USDT"

# LBank public OHLCV data does not require API keys.
# Fill these in only when Phase 5 (execution) needs to place real orders.
API_KEY = ""
API_SECRET = ""

# ---- Timeframes ----
TIMEFRAMES = ["1h", "15m"]
CANDLE_LIMIT = 200  # number of candles to fetch per request

# ---- Resilience (network/API retry behavior) ----
MAX_RETRIES = 5
RETRY_BACKOFF_SECONDS = 5  # base delay; doubles each retry attempt

# ---- Data storage ----
DATA_DIR = "data_output"

# ---- Future phases (placeholders, wired in as we build them) ----
# Indicators (Phase 2)
EMA_PERIODS = [9, 21, 50]
ATR_PERIOD = 14

# Risk management (Phase 4)
RISK_PER_TRADE_PCT = 1.0     # % of account risked per trade
DEFAULT_RR_RATIO = 2.0       # reward:risk ratio for take-profit sizing

# Execution (Phase 5)
DRY_RUN = True  # paper-trading mode; no real orders until explicitly disabled
