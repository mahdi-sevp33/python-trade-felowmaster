"""
Market data layer — connects to LBank via ccxt and fetches OHLCV candles.

This is the foundation every later phase builds on: indicators are computed
from this data, strategy signals are derived from indicators, risk sizing
and execution act on those signals.
"""

import time
from datetime import datetime, timezone
from typing import Dict, List, Optional

import ccxt

from config import settings
from data.models import Candle, OHLCVSeries


class MarketDataFetcher:
    """Fetches OHLCV candle data for a configured symbol from LBank."""

    def __init__(self):
        self.exchange = ccxt.lbank({"enableRateLimit": True})
        self.exchange.load_markets()

        if settings.SYMBOL not in self.exchange.symbols:
            matches = [s for s in self.exchange.symbols if "SOL" in s]
            raise ValueError(
                f"{settings.SYMBOL} not found on {settings.EXCHANGE_ID}. "
                f"Similar symbols: {matches[:10]}"
            )

    def fetch_ohlcv(
        self,
        timeframe: str,
        limit: Optional[int] = None,
        drop_unclosed: bool = True,
    ) -> OHLCVSeries:
        """
        Fetch candles for a single timeframe.

        drop_unclosed=True removes the last candle, since it represents
        a period still in progress and its values will keep changing
        until that period ends.
        """
        limit = limit or settings.CANDLE_LIMIT
        raw = self._fetch_with_retry(timeframe, limit)

        if drop_unclosed and len(raw) > 1:
            raw = raw[:-1]

        candles: List[Candle] = [
            Candle(
                timestamp=row[0],
                datetime=datetime.fromtimestamp(row[0] / 1000, tz=timezone.utc),
                open=row[1],
                high=row[2],
                low=row[3],
                close=row[4],
                volume=row[5],
            )
            for row in raw
        ]
        return OHLCVSeries(symbol=settings.SYMBOL, timeframe=timeframe, candles=candles)

    def fetch_multiple(
        self,
        timeframes: Optional[List[str]] = None,
        limit: Optional[int] = None,
        drop_unclosed: bool = True,
    ) -> Dict[str, OHLCVSeries]:
        """Fetch candles for several timeframes at once (e.g. 1h and 15m)."""
        timeframes = timeframes or settings.TIMEFRAMES
        return {
            tf: self.fetch_ohlcv(tf, limit=limit, drop_unclosed=drop_unclosed)
            for tf in timeframes
        }

    def _fetch_with_retry(self, timeframe: str, limit: int) -> list:
        """Call the exchange with retry + exponential backoff for resilience."""
        last_error = None
        for attempt in range(1, settings.MAX_RETRIES + 1):
            try:
                return self.exchange.fetch_ohlcv(
                    settings.SYMBOL, timeframe=timeframe, limit=limit
                )
            except (ccxt.NetworkError, ccxt.ExchangeError) as e:
                last_error = e
                wait = settings.RETRY_BACKOFF_SECONDS * (2 ** (attempt - 1))
                print(
                    f"  Fetch attempt {attempt}/{settings.MAX_RETRIES} failed "
                    f"({timeframe}): {e}. Retrying in {wait}s..."
                )
                time.sleep(wait)
        raise RuntimeError(
            f"Failed to fetch {timeframe} data after {settings.MAX_RETRIES} attempts"
        ) from last_error
