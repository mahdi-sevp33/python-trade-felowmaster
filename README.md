<<<<<<< HEAD
# python-trade-felowmaster-phase4
this is a good proje for structure bot trader 
=======
# SLAP Bot

A modular cryptocurrency trading bot for SOL/USDT on LBank, built with `ccxt`.

## Project structure

```
slap_bot/
├── main.py                  # entry point
├── config/
│   └── settings.py          # global configuration
├── data/
│   ├── market_data.py       # LBank connection + OHLCV fetching
│   └── models.py            # Candle / OHLCVSeries data models
├── indicators/
│   ├── ema.py
│   ├── atr.py
│   ├── volume.py
│   └── candle.py
├── strategy/
│   ├── config.py
│   ├── entry.py
│   ├── confirmation.py
│   ├── targets.py
│   ├── risk_reward.py
│   ├── signals.py
│   └── strategy.py
├── risk/
│   ├── position_size.py
│   ├── stop_loss.py
│   └── take_profit.py
├── execution/
│   ├── broker.py
│   └── orders.py
├── backtest/
│   └── engine.py
├── storage/
│   └── signals.py
└── tests/
    ├── test_strategy.py
    └── test_indicators.py
```

## Build phases

The bot is built in 5 phases. Each phase is fully working and testable
before the next one starts.

| Phase | Focus | Status |
|---|---|---|
| 1 | Data layer — fetch 200 candles (1h & 15m) for SOL/USDT from LBank | ✅ Done |
| 2 | Indicators — EMA, ATR, volume, candlestick patterns | ✅ Done |
| 3 | Strategy — price-point breakout, trend/EMA/volume confirmation, targets, SL/RR | ✅ Done |
| 4 | Risk management — position sizing, stop-loss, take-profit | ⏳ Next |
| 5 | Execution & backtesting | ⏳ Planned |

## Phase 3 — how it works

Price points are manually maintained as a **JSON file next to `main.py`**
(`price_points.json`), not a database or a dedicated module:

```json
{
  "points": [
    {"price": 240.0, "timeframe": "1D", "importance": "very_high", "label": "major_resistance"},
    {"price": 220.0, "timeframe": "4H", "label": "4h_resistance"},
    {"price": 212.0, "timeframe": "1H", "label": "1h_pivot"},
    {"price": 210.5, "timeframe": "15M", "label": "15m_level"}
  ]
}
```

Loaded via `data.models.PricePointManager.load_from_json(...)`, and
evaluated against closed-candle DataFrames:

```python
from data.models import PricePointManager
from strategy.strategy import evaluate

points = PricePointManager.load_from_json("price_points.json")

signal = evaluate(
    symbol="SOL/USDT",
    df_15m=df_15m,   # closed 15m candles, oldest first
    df_1h=df_1h,      # closed 1h candles, oldest first
    point_manager=points,
)

print(signal.signal)   # "BUY", "SELL", or "NO_SIGNAL"
print(signal.reasons)  # step-by-step explanation of the decision
```

`main.py` now runs this automatically after fetching fresh candle data,
and saves every result (including `NO_SIGNAL`, for auditing) via
`storage/signals.py` to `signals_output/signals.csv`.

**File responsibilities:**
- `strategy/entry.py` — breakout/breakdown detection on closed 15M candles (the trade trigger)
- `strategy/confirmation.py` — 1H trend filter, 1H EMA20/50 state, 15M breakout volume classification
- `strategy/targets.py` — take-profit selection (1H/4H/1D points only, 15M excluded)
- `strategy/risk_reward.py` — stop-loss calculation and RR filtering
- `strategy/signals.py` — the `TradeSignal` dataclass
- `strategy/strategy.py` — orchestrates all of the above into BUY/SELL/NO_SIGNAL
- `storage/signals.py` — appends every generated signal to CSV (same append/dedupe philosophy as the Phase 1 data layer)

**Assumptions made (all configurable in `strategy/config.py`):**
- `VOLUME_CLOSE_THRESHOLD = 0.10` — volume within ±10% of the 20-candle average counts as GOOD.
- Simultaneous breakouts resolved by highest timeframe (1D > 4H > 1H > 15M).
- EMA gap "widening" triggers on any increase, no minimum % required.
- Stop-loss reference point = nearest support/resistance to entry (not necessarily highest timeframe).
- A breakout is only "fresh" on the exact transition candle (previous close on one side, current close beyond it) — otherwise an old broken level would fire every candle forever.

Phase 3 never calls the exchange or places orders — `strategy.evaluate()`
works purely on DataFrames and a `PricePointManager`, so the same code
will run inside the Phase 5 backtest engine unchanged.

## Setup

```bash
pip install -r requirements.txt
```

## Run (Phase 1)

```bash
python main.py
```

This connects to LBank, fetches 200 closed candles for `SOL/USDT` on the
`1h` and `15m` timeframes, prints a preview, and saves them to
`data_output/sol_usdt_1h.csv` and `data_output/sol_usdt_15m.csv`.

## Test

```bash
pytest tests/ -v
```

`tests/test_market_data.py` covers the Phase 1 data models and fetcher
(including a live-network test that safely skips if LBank isn't reachable).
`tests/test_indicators.py` covers Phase 2's EMA, ATR, volume, and
candlestick pattern logic (15 tests). `tests/test_strategy.py` covers
price points (JSON loading included), breakout detection, trend, EMA
state, volume classification, target selection, stop-loss, risk/reward,
signal storage, and 7 full end-to-end strategy scenarios (53 tests).
All 68 tests pass.

## Configuration

All tunable values live in `config/settings.py`: symbol, timeframes,
candle limit, retry/backoff behavior, and placeholders for indicator
periods, risk %, and execution mode — used as each phase is built out.
>>>>>>> 7e19d80 (this proje have phase1 until phase3)
