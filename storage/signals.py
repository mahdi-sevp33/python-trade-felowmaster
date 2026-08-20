"""
Persistence layer for generated strategy signals (Section 20).

Every TradeSignal returned by strategy.strategy.evaluate() -- including
NO_SIGNAL results, useful for auditing why the bot did or didn't act --
can be appended to a CSV file. This mirrors the same
"read existing, combine, de-duplicate, rewrite" pattern the Phase 1
data layer uses for candle CSVs, so the file grows into one continuous
signal history instead of being overwritten each time.
"""

import os
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Optional

import pandas as pd

from strategy.signals import TradeSignal

DEFAULT_SIGNALS_CSV = os.path.join("signals_output", "signals.csv")


def _signal_to_row(signal: TradeSignal) -> dict:
    """Flatten a TradeSignal into a single CSV-friendly row."""
    row = asdict(signal)
    row["reasons"] = " | ".join(row["reasons"]) if row["reasons"] else ""
    row["saved_at"] = datetime.now(timezone.utc).isoformat()
    return row


def save_signal(signal: TradeSignal, filename: Optional[str] = None) -> str:
    """
    Append a single TradeSignal to the CSV file, creating it (and its
    parent directory) if it doesn't exist yet.

    Returns the path the signal was saved to.
    """
    filename = filename or DEFAULT_SIGNALS_CSV
    directory = os.path.dirname(filename)
    if directory:
        os.makedirs(directory, exist_ok=True)

    new_row = pd.DataFrame([_signal_to_row(signal)])

    if os.path.exists(filename):
        existing = pd.read_csv(filename)
        combined = pd.concat([existing, new_row], ignore_index=True)
    else:
        combined = new_row

    combined.to_csv(filename, index=False)
    return filename


def save_signals(signals: list, filename: Optional[str] = None) -> str:
    """Append multiple TradeSignals in one call (single file write)."""
    filename = filename or DEFAULT_SIGNALS_CSV
    directory = os.path.dirname(filename)
    if directory:
        os.makedirs(directory, exist_ok=True)

    new_rows = pd.DataFrame([_signal_to_row(s) for s in signals])

    if os.path.exists(filename):
        existing = pd.read_csv(filename)
        combined = pd.concat([existing, new_rows], ignore_index=True)
    else:
        combined = new_rows

    combined.to_csv(filename, index=False)
    return filename


def load_signals(filename: Optional[str] = None) -> pd.DataFrame:
    """Load the full saved signal history. Returns an empty DataFrame if none exists yet."""
    filename = filename or DEFAULT_SIGNALS_CSV
    if not os.path.exists(filename):
        return pd.DataFrame()
    return pd.read_csv(filename)


def load_actionable_signals(filename: Optional[str] = None) -> pd.DataFrame:
    """Load only rows where signal is BUY or SELL (excludes NO_SIGNAL rows)."""
    df = load_signals(filename)
    if df.empty:
        return df
    return df[df["signal"].isin(["BUY", "SELL"])].reset_index(drop=True)



