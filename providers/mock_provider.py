"""Synthetic price generator, clearly separated from real data."""

import hashlib

import numpy as np
import pandas as pd

from .base import DataProvider, PRICE_COLUMNS, validate_dates
from config import DISTRIBUTION_TYPES, INSTRUMENT_TYPES, TRADING_DAYS


INITIAL_PRICE = 100.0
# Yields are quoted in percentage points, so a synthetic yield series has
# to start near a plausible level instead of the 100 used for prices, and
# it carries no upward drift.
YIELD_INITIAL = 4.0
YIELD_ANNUAL_VOL = 0.20
SIMULATION_ORIGIN = "1900-01-01"
REFERENCE_DATE = "2015-01-01"


class MockProvider(DataProvider):
    name = "mock"

    def __init__(self, seed: int = 42, annual_vol: float = 0.25, drift: float = 0.05):
        self._seed = seed
        self._annual_vol = annual_vol
        self._drift = drift
        if not np.isfinite(annual_vol) or annual_vol < 0 or not np.isfinite(drift):
            raise ValueError("Invalid simulation parameters.")

    def _rng(self, ticker, stream):
        """Stable random seed across Python sessions and independent
        streams.
        """
        key = f"{self._seed}:{ticker}:{stream}".encode("utf-8")
        digest = hashlib.sha256(key).digest()
        return np.random.default_rng(int.from_bytes(digest[:8], "big"))

    # ========================================================
    # 3. SYNTHETIC HISTORICAL PRICES
    # ========================================================

    def get_prices(self, ticker, start, end):
        validate_dates(start, end)
        if pd.Timestamp(start) < pd.Timestamp(SIMULATION_ORIGIN):
            raise ValueError("Mock dates before 1900 are not supported.")
        # Generate from a fixed origin so overlapping requests agree
        # exactly. Normalize the artificial series to 100 at the
        # reference date.
        horizon = max(pd.Timestamp(end), pd.Timestamp(REFERENCE_DATE) + pd.Timedelta(days=1))
        dates = pd.bdate_range(SIMULATION_ORIGIN, horizon, inclusive="left", name="date")
        steps = len(dates)
        quotes_yield = INSTRUMENT_TYPES.get(ticker) == "BOND_YIELD"
        initial = YIELD_INITIAL if quotes_yield else INITIAL_PRICE
        annual_vol = YIELD_ANNUAL_VOL if quotes_yield else self._annual_vol
        drift = 0.0 if quotes_yield else self._drift
        daily_vol = annual_vol / np.sqrt(TRADING_DAYS)
        daily_drift = (drift - 0.5 * annual_vol ** 2) / TRADING_DAYS
        shocks = self._rng(ticker, "close").normal(daily_drift, daily_vol, steps)
        log_prices = np.cumsum(shocks)
        reference = dates.searchsorted(pd.Timestamp(REFERENCE_DATE))
        close = initial * np.exp(log_prices - log_prices[reference])

        # Positive open and consistent OHLC bounds. Independent random
        # streams preserve earlier values when a longer period is
        # requested.
        opening = close * np.exp(self._rng(ticker, "open").normal(0, 0.002, steps))
        high = np.maximum(opening, close) * \
            np.exp(abs(self._rng(ticker, "high").normal(0, 0.004, steps)))
        low = np.minimum(opening, close) * \
            np.exp(-abs(self._rng(ticker, "low").normal(0, 0.004, steps)))
        volume = self._rng(ticker, "volume").integers(100_000, 5_000_000, steps)
        frame = pd.DataFrame({"open": opening, "high": high, "low": low,
                              "close": close, "adj_close": close, "volume": volume},
                             index=dates, columns=PRICE_COLUMNS)
        instrument_type = INSTRUMENT_TYPES.get(ticker, "UNKNOWN")
        if instrument_type in {"FX_SPOT", "FX_FORWARD", "INDEX", "BOND_YIELD"}:
            frame["volume"] = np.nan
        if instrument_type not in DISTRIBUTION_TYPES:
            frame["adj_close"] = np.nan
        return frame[(frame.index >= pd.Timestamp(start)) & (frame.index < pd.Timestamp(end))]

    # ========================================================
    # 4. SYNTHETIC DIVIDENDS AND FUNDAMENTALS
    # ========================================================

    def get_dividends(self, ticker, start, end):
        validate_dates(start, end)
        if INSTRUMENT_TYPES.get(ticker) not in DISTRIBUTION_TYPES:
            return pd.DataFrame(columns=["date", "amount"])
        # The same artificial June/December schedule regardless of query
        # start.
        dates = pd.date_range(f"{pd.Timestamp(start).year}-06-30", end,
                              freq=pd.offsets.MonthEnd(6))
        dates = dates[(dates >= pd.Timestamp(start)) & (dates < pd.Timestamp(end))]
        return pd.DataFrame({"date": dates, "amount": [0.35] * len(dates)})

    def get_fundamentals(self, ticker):
        # No fictitious equity ratios for futures, funds, FX or indices.
        if INSTRUMENT_TYPES.get(ticker) != "STOCK":
            return {}
        rng = self._rng(ticker, "fundamentals")
        eps = round(float(rng.uniform(0.5, 6)), 2)
        return {
            "market_cap": float(rng.integers(1_000_000_000, 90_000_000_000)),
            "pe_ratio": round(float(rng.uniform(8, 28)), 2),
            "eps": eps,
            "pb_ratio": round(float(rng.uniform(0.6, 4)), 2),
            "dividend_yield": round(float(rng.uniform(0, 0.06)), 4),
        }
