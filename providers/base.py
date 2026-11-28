"""Provider interface: every data source implements it."""

from abc import ABC, abstractmethod
from datetime import date

import pandas as pd


PRICE_COLUMNS = ("open", "high", "low", "close", "adj_close", "volume")
DIVIDEND_COLUMNS = ("date", "amount")


def validate_dates(start, end):
    """Convert ISO dates and require an inclusive start and exclusive
    end.
    """
    start_date = date.fromisoformat(start)
    end_date = date.fromisoformat(end)
    if start_date >= end_date:
        raise ValueError("The start date must precede the exclusive end date.")
    return start_date, end_date


class DataProvider(ABC):
    """Contract that every financial data source must satisfy."""

    name: str = "abstract"

    @abstractmethod
    def get_prices(self, ticker: str, start: str, end: str) -> pd.DataFrame | None:
        """Daily OHLCV data, indexed by date (start <= date < end).

        Return None on retrieval failure, or an empty frame if no
        observations are available. The close column is required;
        adj_close is preferred for return calculations. Dates are
        timezone-naive calendar dates. Optional daily fields:
        open_interest, settlement, implied_volatility, bid, ask and
        yield_to_maturity. Never put a current quote into a historical
        daily observation.
        """

    @abstractmethod
    def get_dividends(self, ticker: str, start: str, end: str) -> pd.DataFrame:
        """Cash dividends: columns date and amount; empty if
        unavailable.
        """

    @abstractmethod
    def get_fundamentals(self, ticker: str) -> dict:
        """Latest available numeric snapshot in the common internal
        format.

        Return an empty dictionary when the snapshot is
        unavailable.
        """

    def get_instrument_details(self, ticker: str) -> dict:
        """Optional standardized reference/contract metadata.

        Return only verified attributes; never invent an expiry or
        strike. Existing connectors need not implement this optional
        method.
        """
        return {}

    # This optional probe is not called automatically by the data
    # manager.
    def health_check(self) -> bool:
        """Test the provider using a fixed historical interval."""
        try:
            data = self.get_prices("AAPL", "2024-01-01", "2024-02-01")
            return data is not None and not data.empty and bool(data["close"].notna().any())
        except Exception:
            return False
