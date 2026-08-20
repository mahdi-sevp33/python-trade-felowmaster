"""
Tests for the Phase 1 data layer (data/models.py, data/market_data.py).

Run with:
    pytest tests/test_market_data.py -v
"""

import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from data.models import Candle, OHLCVSeries


def test_candle_creation():
    c = Candle(
        timestamp=1700000000000,
        datetime=datetime.now(timezone.utc),
        open=100.0,
        high=105.0,
        low=99.0,
        close=103.0,
        volume=1500.0,
    )
    assert c.high >= c.close >= c.low
    assert c.volume > 0


def test_ohlcv_series_to_dataframe():
    candles = [
        Candle(1000, datetime.now(timezone.utc), 100, 101, 99, 100.5, 10),
        Candle(2000, datetime.now(timezone.utc), 100.5, 102, 100, 101.5, 12),
    ]
    series = OHLCVSeries(symbol="SOL/USDT", timeframe="1h", candles=candles)
    df = series.to_dataframe()

    assert len(df) == 2
    assert list(df.columns) == ["datetime", "open", "high", "low", "close", "volume"]


def test_ohlcv_series_latest():
    candles = [
        Candle(1000, datetime.now(timezone.utc), 100, 101, 99, 100.5, 10),
        Candle(2000, datetime.now(timezone.utc), 100.5, 102, 100, 101.5, 12),
    ]
    series = OHLCVSeries(symbol="SOL/USDT", timeframe="1h", candles=candles)
    assert series.latest().close == 101.5


def test_empty_series_latest_raises():
    series = OHLCVSeries(symbol="SOL/USDT", timeframe="1h", candles=[])
    try:
        series.latest()
        assert False, "Expected ValueError for empty series"
    except ValueError:
        pass


def test_fetch_ohlcv_live():
    """
    Integration test — requires network access to LBank.
    Safely skips if the network is unavailable (e.g. in a sandboxed environment).
    """
    try:
        from data.market_data import MarketDataFetcher
    except ImportError:
        print("Skipping: ccxt not installed")
        return

    try:
        fetcher = MarketDataFetcher()
    except Exception as e:
        print(f"Skipping live test — could not reach LBank: {e}")
        return

    series = fetcher.fetch_ohlcv("1h", limit=10)
    assert len(series) > 0
    assert series.latest().close > 0


if __name__ == "__main__":
    test_candle_creation()
    test_ohlcv_series_to_dataframe()
    test_ohlcv_series_latest()
    test_empty_series_latest_raises()
    test_fetch_ohlcv_live()
    print("All Phase 1 tests passed.")
