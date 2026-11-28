"""Yahoo Finance provider: prices, dividends and quote snapshots."""

import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

from .base import DataProvider, PRICE_COLUMNS, DIVIDEND_COLUMNS, validate_dates


CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
QUOTE_URL = "https://query1.finance.yahoo.com/v7/finance/quote"
# The quote endpoint has required a session cookie and a crumb since
# 2023.
COOKIE_URL = "https://fc.yahoo.com"
CRUMB_URL = "https://query1.finance.yahoo.com/v1/test/getcrumb"
HEADERS = {"User-Agent": "Mozilla/5.0"}
MAX_RETRIES = 3
RETRY_WAIT = 2
REQUEST_TIMEOUT = 30


def _to_unix(date_string):
    """Convert a calendar date into a UTC Unix timestamp (in
    seconds).
    """
    return int(datetime.strptime(date_string, "%Y-%m-%d")
               .replace(tzinfo=timezone.utc).timestamp())


def _local_dates(timestamps, payload):
    """Convert Yahoo timestamps to the exchange's calendar dates."""
    exchange_timezone = payload.get("meta", {}).get("exchangeTimezoneName") or "UTC"
    dates = pd.to_datetime(timestamps, unit="s", utc=True)
    try:
        return dates.tz_convert(exchange_timezone).tz_localize(None).normalize()
    except (ValueError, KeyError):
        return dates.tz_localize(None).normalize()


class YahooFinanceProvider(DataProvider):
    name = "yahoo"

    def __init__(self):
        # Prices and dividends use the same chart response. Keep only
        # the latest successful payload, avoiding a second identical
        # HTTP call.
        self._chart_key = None
        self._chart_payload = None
        # The quote endpoint needs a session cookie and a crumb.
        self._session = requests.Session()
        self._session.headers.update(HEADERS)
        self._crumb = None

    def _fetch_chart(self, ticker, start, end):
        """Download one Yahoo chart response, with up to three
        attempts.
        """
        start_date, end_date = validate_dates(start, end)
        url = CHART_URL.format(ticker=ticker)

        # UTC query boundaries are padded to cover global exchange time
        # zones. Returned observations are then filtered to the exact
        # requested dates.
        params = {
            "period1": _to_unix((start_date - timedelta(days=1)).isoformat()),
            "period2": _to_unix((end_date + timedelta(days=1)).isoformat()),
            "interval": "1d",
            "events": "div,splits",
        }

        for attempt in range(MAX_RETRIES):
            try:
                response = requests.get(url, params=params, headers=HEADERS,
                                        timeout=REQUEST_TIMEOUT)
                response.raise_for_status()
                chart_data = response.json()["chart"]
                if chart_data.get("error"):
                    raise ValueError(chart_data["error"])
                results = chart_data.get("result")
                if not results:
                    raise ValueError("No data returned by Yahoo Finance.")
                return results[0]
            except (requests.RequestException, ValueError, KeyError, TypeError) as error:
                print(f"[yahoo] Attempt {attempt + 1}/{MAX_RETRIES} failed for {ticker}: {error}")
                if attempt + 1 < MAX_RETRIES:
                    time.sleep(RETRY_WAIT)

        print(f"[yahoo] WARNING: Could not download data for {ticker}.")
        return None

    # ========================================================
    # 3. HISTORICAL OHLCV PRICES
    # ========================================================

    def get_prices(self, ticker, start, end):
        """Download and standardize daily prices; keep raw and adjusted
        close.
        """
        validate_dates(start, end)
        self._chart_key = None
        self._chart_payload = None
        payload = self._fetch_chart(ticker, start, end)
        if payload is None:
            return None

        try:
            timestamps = payload.get("timestamp") or []
            dates = _local_dates(timestamps, payload)
            if not len(dates):
                return pd.DataFrame(columns=PRICE_COLUMNS, index=pd.DatetimeIndex([], name="date"))

            indicators = payload["indicators"]
            quote = indicators["quote"][0]
            adjusted_data = indicators.get("adjclose") or []
            adjusted = adjusted_data[0].get("adjclose") if adjusted_data else None

            # Prefer adjusted close for analysis, as in the professor's
            # code. Keep raw close as a separate field for the original
            # OHLCV data.
            frame = pd.DataFrame({
                "open": quote.get("open"),
                "high": quote.get("high"),
                "low": quote.get("low"),
                "close": quote.get("close"),
                "adj_close": adjusted,
                "volume": quote.get("volume"),
            }, index=dates)
            frame.index.name = "date"
            for column in PRICE_COLUMNS:
                frame[column] = pd.to_numeric(frame[column], errors="coerce")
            frame = frame.replace([np.inf, -np.inf], np.nan)
            frame["adj_close"] = frame["adj_close"].fillna(frame["close"])
            frame = frame.dropna(subset=["close"])
            frame = frame[(frame.index >= pd.Timestamp(start)) & (frame.index < pd.Timestamp(end))]
            frame = frame[~frame.index.duplicated(keep="last")].sort_index()
            self._chart_key = (ticker, start, end)
            self._chart_payload = payload
            return frame
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
            print(f"[yahoo] Invalid price response for {ticker}: {error}")
            return None

    def get_instrument_details(self, ticker):
        """Reference information from the latest cached chart
        response.
        """
        if self._chart_key is None or self._chart_key[0] != ticker:
            return {}
        meta = (self._chart_payload or {}).get("meta", {})
        return {key: value for key, value in {
            "currency": meta.get("currency"),
            "exchange": meta.get("exchangeName"),
        }.items() if isinstance(value, str) and value}

    # ========================================================
    # 4. HISTORICAL DIVIDENDS
    # ========================================================

    def get_dividends(self, ticker, start, end):
        validate_dates(start, end)
        if self._chart_key == (ticker, start, end):
            payload = self._chart_payload
        else:
            payload = self._fetch_chart(ticker, start, end)
        self._chart_key = None
        self._chart_payload = None
        empty = pd.DataFrame(columns=DIVIDEND_COLUMNS)
        if payload is None:
            return empty

        try:
            events = list(payload.get("events", {}).get("dividends", {}).values())
            if not events:
                return empty
            dates = _local_dates([item["date"] for item in events], payload)
            frame = pd.DataFrame({"date": dates, "amount": [item["amount"] for item in events]})
            frame["amount"] = pd.to_numeric(frame["amount"], errors="coerce")
            frame = frame.replace([np.inf, -np.inf], np.nan).dropna()
            frame = frame[(frame["date"] >= pd.Timestamp(start)) & (frame["date"] < pd.Timestamp(end))
                          & (frame["amount"] >= 0)]
            # Multiple payments on the same calendar date share one
            # database key.
            return frame.groupby("date", as_index=False)["amount"].sum().sort_values("date")
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            print(f"[yahoo] Dividends unavailable for {ticker}: {error}")
            return empty

    # ========================================================
    # 5. FINANCIAL FUNDAMENTALS
    # ========================================================

    def _get_crumb(self):
        """Cookie and crumb for the quote endpoint, fetched once per
        run.
        """
        if self._crumb is None:
            self._crumb = ""  # failed handshake: do not retry on every ticker
            # fc.yahoo.com answers 404 but sets the cookie the crumb
            # needs.
            self._session.get(COOKIE_URL, timeout=REQUEST_TIMEOUT)
            response = self._session.get(CRUMB_URL, timeout=REQUEST_TIMEOUT)
            text = response.text.strip()
            if response.status_code == 200 and text and "<" not in text:
                self._crumb = text
        if not self._crumb:
            raise ValueError("Yahoo did not return a crumb")
        return self._crumb

    def get_fundamentals(self, ticker):
        """Latest quote snapshot; missing fields stay missing."""
        try:
            response = self._session.get(
                QUOTE_URL, params={"symbols": ticker, "crumb": self._get_crumb()},
                timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            rows = response.json()["quoteResponse"]["result"]
            if not rows:
                return {}
            row = rows[0]
            snapshot = {
                "market_cap": row.get("marketCap"),
                "pe_ratio": row.get("trailingPE"),
                "eps": row.get("epsTrailingTwelveMonths"),
                "pb_ratio": row.get("priceToBook"),
                "dividend_yield": row.get("trailingAnnualDividendYield"),
                "forward_pe": row.get("forwardPE"),
                "shares_outstanding": row.get("sharesOutstanding"),
                "dividend_rate": row.get("trailingAnnualDividendRate"),
                "beta": row.get("beta"),
                "total_assets": row.get("totalAssets"),
                "bid": row.get("bid"),
                "ask": row.get("ask"),
                "open_interest": row.get("openInterest"),
                "implied_volatility": row.get("impliedVolatility"),
                "regular_market_price": row.get("regularMarketPrice"),
                "week_52_high": row.get("fiftyTwoWeekHigh"),
                "week_52_low": row.get("fiftyTwoWeekLow"),
            }
            return {key: value for key, value in snapshot.items() if value is not None}
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError) as error:
            # Yahoo may restrict this endpoint. Missing fundamentals do
            # not trigger mock data, and do not invalidate genuine price
            # history.
            print(f"[yahoo] Fundamentals not available for {ticker}: {error}")
            return {}
