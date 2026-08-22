"""
SLAP Bot — entry point.

Phase 1: connects to LBank, fetches 200 candles each for SOL/USDT on
the 1h and 15m timeframes, saves them to CSV under data_output/.

Phase 3: loads your manually-specified price points from
price_points.json (next to this file), runs the strategy against the
freshly-fetched candles, prints the resulting signal, and saves it to
signals_output/signals.csv via storage/signals.py.

Install dependencies first:
    pip install ccxt pandas pytest

Usage:
    python main.py
"""

import os

from config import settings
from data.market_data import MarketDataFetcher
from data.models import PricePointManager
from strategy.strategy import evaluate
from storage.signals import save_signal

PRICE_POINTS_FILE = os.path.join(os.path.dirname(__file__), "price_points.json")


def main():
    print("=== SLAP Bot — Phase 1: Data Layer ===")
    print(f"Symbol: {settings.SYMBOL}")
    print(f"Timeframes: {settings.TIMEFRAMES}")
    print(f"Candle limit: {settings.CANDLE_LIMIT}\n")

    fetcher = MarketDataFetcher()
    series_by_timeframe = fetcher.fetch_multiple()

    os.makedirs(settings.DATA_DIR, exist_ok=True)

    dataframes = {}
    for timeframe, series in series_by_timeframe.items():
        df = series.to_dataframe()
        dataframes[timeframe] = df

        print(f"--- {timeframe} ({len(df)} closed candles) ---")
        print(df.tail(5).to_string(index=False))

        filename = os.path.join(settings.DATA_DIR, f"sol_usdt_{timeframe}.csv")
        df.to_csv(filename, index=False)
        print(f"Saved to {filename}\n")

    print("=== Phase 3: Strategy ===")
    if not os.path.exists(PRICE_POINTS_FILE):
        print(f"No price_points.json found at {PRICE_POINTS_FILE} — skipping strategy evaluation.")
        return

    point_manager = PricePointManager.load_from_json(PRICE_POINTS_FILE)
    print(f"Loaded {len(point_manager.all())} price points from {PRICE_POINTS_FILE}")

    df_15m = dataframes.get("15m")
    df_1h = dataframes.get("1h")

    if df_15m is None or df_1h is None:
        print("Need both 1h and 15m data to evaluate the strategy — skipping.")
        return

    signal = evaluate(
        symbol=settings.SYMBOL,
        df_15m=df_15m,
        df_1h=df_1h,
        point_manager=point_manager,
    )

    print(f"\nSignal: {signal.signal}")
    for reason in signal.reasons:
        print(f"  - {reason}")

    saved_path = save_signal(signal)
    print(f"\nSignal saved to {saved_path}")


if __name__ == "__main__":
    main()



