"""FINANCIAL DATA MANAGER ---------------------- Updates the financial
market catalogue, retrieves data through a common provider interface,
validates and stores observations in SQLite.

Run from the project root: python -m database.data_manager --catalog-
only python -m database.data_manager --new-only --start 2020-01-01
python -m database.data_manager --market EQ_US_NASDAQ --start 2020-01-01
python -m database.data_manager --verify python -m database.data_manager
--mock --start 2024-01-01

Yahoo Finance is the default provider. If Yahoo cannot supply valid
prices for a ticker, the MockProvider is used for that ticker only. Mock
data are stored in a separate database, never in the production file.
"""

from __future__ import annotations

import argparse
import math
import time
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from config import (BENCHMARKS, DB_PATH, HISTORY_START, MARKETS, MOCK_DB_PATH,
                    INSTRUMENT_TYPES, INSTRUMENT_DETAILS, DISTRIBUTION_TYPES,
                    PRICE_KINDS, snapshot_fields)
from providers.base import validate_dates
from .connection import (get_connection, initialise_schema,
                         PRICES_EXTRA_COLUMNS, FUNDAMENTALS_EXTRA_COLUMNS)

if TYPE_CHECKING:
    from providers.base import DataProvider


REQUEST_PAUSE = 1  # seconds between Yahoo instruments, as in the professor's code


def _instrument_type(connection, ticker):
    row = connection.execute(
        "SELECT instrument_type FROM instruments WHERE ticker = ?", (ticker,)
    ).fetchone()
    return row["instrument_type"] if row else "UNKNOWN"


def _load_catalogue(connection) -> None:
    """Insert or update the catalogue without deleting linked
    observations.
    """
    for code, market in MARKETS.items():
        connection.execute(
            """INSERT INTO markets
               (market_code, label, asset_class, currency, region, city, latitude, longitude, kind)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(market_code) DO UPDATE SET
                 label=excluded.label, asset_class=excluded.asset_class,
                 currency=excluded.currency, region=excluded.region,
                 city=excluded.city, latitude=excluded.latitude,
                 longitude=excluded.longitude, kind=excluded.kind""",
            (code, market["label"], market["asset_class"], market["currency"],
             market["region"], market["city"], market["latitude"],
             market["longitude"], market["kind"]),
        )
        instruments = dict(market["instruments"])
        if market.get("benchmark"):
            benchmark = market["benchmark"]
            instruments[benchmark] = BENCHMARKS.get(benchmark, benchmark)
        for ticker, name in instruments.items():
            is_benchmark = int(ticker == market.get("benchmark"))
            instrument_type = INSTRUMENT_TYPES[ticker]
            details = INSTRUMENT_DETAILS.get(ticker, {})
            connection.execute(
                """INSERT INTO instruments
                   (ticker, name, market_code, is_benchmark, instrument_type,
                    price_kind, base_currency, quote_currency)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(ticker) DO UPDATE SET
                     name=excluded.name, market_code=excluded.market_code,
                     is_benchmark=excluded.is_benchmark,
                     instrument_type=excluded.instrument_type,
                     price_kind=excluded.price_kind,
                     base_currency=COALESCE(excluded.base_currency, instruments.base_currency),
                     quote_currency=COALESCE(excluded.quote_currency, instruments.quote_currency)""",
                (ticker, name, code, is_benchmark, instrument_type,
                 PRICE_KINDS[instrument_type], details.get("base_currency"),
                 details.get("quote_currency")),
            )
            # Contract attributes can also be explicitly supplied in
            # config.
            save_instrument_details(connection, ticker, details)


def _number(value):
    """Convert missing or non-finite numeric values to SQL NULL."""
    if pd.isna(value):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def save_instrument_details(connection, ticker, details):
    """Update only supplied reference attributes; do not overwrite with
    NULL.
    """
    allowed = ("currency", "base_currency", "quote_currency", "exchange", "isin",
               "underlying_ticker", "expiry_date", "strike", "option_type",
               "contract_size", "coupon_rate")
    instrument_type = _instrument_type(connection, ticker)
    contract_fields = {"underlying_ticker", "expiry_date", "strike",
                       "option_type", "contract_size", "coupon_rate"}
    applicable = set()
    if instrument_type in {"FUTURE", "FUTURE_CONTINUOUS", "OPTION", "FX_FORWARD"}:
        applicable |= {"underlying_ticker", "contract_size"}
    if instrument_type in {"FUTURE", "OPTION", "FX_FORWARD", "BOND"}:
        applicable.add("expiry_date")
    if instrument_type == "OPTION":
        applicable |= {"strike", "option_type"}
    if instrument_type == "BOND":
        applicable.add("coupon_rate")
    allowed = tuple(k for k in allowed if k not in contract_fields or k in applicable)
    for key in allowed:
        value = details.get(key)
        if value is not None:
            if key in {"strike", "contract_size", "coupon_rate"}:
                value = _number(value)
            elif not isinstance(value, str) or not value.strip():
                continue
            if value is not None:
                connection.execute(f"UPDATE instruments SET {key} = ? WHERE ticker = ?",
                                   (value, ticker))


def save_prices(connection, ticker, prices):
    """Validate the common OHLCV format and save one row per
    ticker/date.
    """
    rows = []
    if prices is None or prices.empty:
        return 0

    instrument_type = _instrument_type(connection, ticker)
    extra_columns = tuple(PRICES_EXTRA_COLUMNS)
    for index, row in prices.iterrows():
        day = pd.Timestamp(index)
        close = _number(row["close"])
        if pd.isna(day) or close is None:
            continue
        volume = _number(row.get("volume"))
        # Spot FX has no centralized exchange volume; an index or yield
        # is not a traded security. Never interpret these fields as
        # traded volume.
        if instrument_type in {"FX_SPOT", "FX_FORWARD", "INDEX", "BOND_YIELD"}:
            volume = None
        adjusted = (_number(row.get("adj_close"))
                    if instrument_type in DISTRIBUTION_TYPES else None)
        extra = []
        for field in extra_columns:
            applicable = (
                field in {"bid", "ask"}
                or field in {"open_interest", "settlement"} and instrument_type in
                {"FUTURE", "FUTURE_CONTINUOUS", "OPTION"}
                or field == "implied_volatility" and instrument_type == "OPTION"
                or field == "yield_to_maturity" and instrument_type == "BOND"
            )
            extra.append(_number(row.get(field)) if applicable else None)
        rows.append((
            ticker, day.strftime("%Y-%m-%d"),
            _number(row.get("open")), _number(row.get("high")),
            _number(row.get("low")), close, adjusted,
            int(volume) if volume is not None and volume >= 0 else None, *extra,
        ))

    # The column names are fixed by the internal schema, never by user
    # input.
    columns = ("ticker", "date", "open", "high", "low", "close",
               "adj_close", "volume", *extra_columns)
    placeholders = ", ".join("?" for _ in columns)
    updates = ", ".join(
        f"{col}=COALESCE(excluded.{col}, prices.{col})" if col in extra_columns
        else f"{col}=excluded.{col}" for col in columns[2:]
    )
    connection.executemany(f"""
        INSERT INTO prices ({", ".join(columns)}) VALUES ({placeholders})
        ON CONFLICT(ticker, date) DO UPDATE SET {updates}
    """, rows)
    return len(rows)


def save_dividends(connection, ticker, dividends):
    """Save dividend payments using the provider-independent format."""
    if _instrument_type(connection, ticker) not in DISTRIBUTION_TYPES:
        return
    if dividends is None or dividends.empty:
        return

    rows = []
    for day, amount in zip(dividends["date"], dividends["amount"]):
        day = pd.Timestamp(day)
        amount = _number(amount)
        if pd.notna(day) and amount is not None and amount >= 0:
            rows.append((ticker, day.strftime("%Y-%m-%d"), amount))

    connection.executemany("""
        INSERT INTO dividends (ticker, date, amount)
        VALUES (?, ?, ?)
        ON CONFLICT(ticker, date) DO UPDATE SET amount=excluded.amount
    """, rows)


def save_fundamentals(connection, ticker, snapshot):
    """Save the latest available financial indicators."""
    if not snapshot:
        return
    allowed = snapshot_fields(_instrument_type(connection, ticker))
    columns = ("market_cap", "pe_ratio", "eps", "pb_ratio", "dividend_yield",
               *[key for key in FUNDAMENTALS_EXTRA_COLUMNS if key != "snapshot_at"])
    values = {key: _number(snapshot.get(key)) for key in columns if key in allowed}
    values = {key: value for key, value in values.items() if value is not None}
    if not values:
        return
    # Replace the snapshot as a whole; do not label stale fields as
    # fresh.
    all_columns = ("ticker", *columns, "snapshot_at")
    updates = ", ".join(f"{key}=excluded.{key}" for key in all_columns[1:])
    connection.execute(f"""
        INSERT INTO fundamentals ({", ".join(all_columns)})
        VALUES ({", ".join("?" for _ in all_columns)})
        ON CONFLICT(ticker) DO UPDATE SET {updates}
    """, (ticker, *(values.get(key) for key in columns),
          datetime.now().astimezone().isoformat(timespec="seconds")))


def _write_metadata(connection, ticker, provider, status, rows=0, message=None):
    connection.execute(
        """INSERT INTO metadata
           (ticker, provider, last_update, status, rows_loaded, message)
           VALUES (?, ?, ?, ?, ?, ?)
           ON CONFLICT(ticker) DO UPDATE SET
             provider=excluded.provider, last_update=excluded.last_update,
             status=excluded.status, rows_loaded=excluded.rows_loaded,
             message=excluded.message""",
        (ticker, provider, datetime.now().isoformat(timespec="seconds"),
         status, rows, message),
    )


def _check_database_source(connection, provider):
    """Prevent a real/synthetic mixture even when a custom path is
    supplied.
    """
    is_mock = str(provider.name).lower() == "mock"
    sources = connection.execute("SELECT DISTINCT provider FROM metadata").fetchall()
    if any((str(row["provider"]).lower() == "mock") != is_mock for row in sources):
        raise ValueError("Database contains metadata from the opposite data type")
    for table in ("prices", "dividends", "fundamentals"):
        unknown = connection.execute(f"""
            SELECT 1 FROM {table} AS data
            LEFT JOIN metadata m ON m.ticker = data.ticker
            WHERE m.ticker IS NULL LIMIT 1
        """).fetchone()
        if unknown:
            raise ValueError("Database contains observations with unknown provenance")


def _load_instrument(connection, provider, ticker, start, end):
    """Retrieve and save data; return the outcome for the fallback
    decision.
    """
    # Do not silently mix sources in a table whose key is only
    # ticker/date.
    existing = connection.execute("""
        SELECT provider FROM metadata WHERE ticker = ?
    """, (ticker,)).fetchone()
    has_prices = connection.execute(
        "SELECT 1 FROM prices WHERE ticker = ? LIMIT 1", (ticker,)
    ).fetchone()
    if has_prices and (existing is None or existing["provider"] != provider.name):
        print(f"  {ticker}: existing data from another or unknown source; use a separate database")
        return "SKIPPED"

    # Only failures to retrieve valid prices trigger the fallback.
    try:
        prices = provider.get_prices(ticker, start, end)
        if prices is None or prices.empty or "close" not in prices.columns:
            raise ValueError("No price observations returned")
        valid = any(
            pd.notna(pd.Timestamp(day)) and _number(close) is not None
            for day, close in prices["close"].items()
        )
        if not valid:
            raise ValueError("No valid price observations returned")
    except Exception as error:
        _write_metadata(connection, ticker, provider.name, "FAILED", message=str(error)[:500])
        connection.commit()
        print(f"  {ticker}: {provider.name} price retrieval failed: {error}")
        return "NO_PRICES"

    try:
        rows = save_prices(connection, ticker, prices)
        if not rows:
            raise ValueError("No valid price observations saved")

        instrument_type = _instrument_type(connection, ticker)
        # Optional reference data from the same cached chart payload.
        details_method = getattr(provider, "get_instrument_details", None)
        if details_method is not None:
            try:
                details = details_method(ticker) or {}
            except Exception as error:
                print(f"  {ticker}: optional reference data unavailable: {error}")
                details = {}
            save_instrument_details(connection, ticker, details)

        if instrument_type in DISTRIBUTION_TYPES:
            dividends = provider.get_dividends(ticker, start, end)
            save_dividends(connection, ticker, dividends)

        # The real provider may supply quote metrics for all
        # instruments. The mock model only generates equity
        # fundamentals; do not use those synthetic numbers for funds,
        # currencies, bonds or futures.
        if provider.name != "mock" or instrument_type == "STOCK":
            snapshot = provider.get_fundamentals(ticker)
            save_fundamentals(connection, ticker, snapshot)

        _write_metadata(connection, ticker, provider.name, "OK", rows)
        # Commit after each instrument, as in the professor's program.
        connection.commit()
        print(f"  {ticker}: {rows} price observations saved ({provider.name})")
        return "OK"

    except Exception as error:
        # Roll back only the current instrument; earlier commits are
        # preserved.
        connection.rollback()
        _write_metadata(connection, ticker, provider.name, "FAILED", message=str(error)[:500])
        connection.commit()
        print(f"  {ticker}: ERROR {error}")
        return "FAILED"


def run(provider: DataProvider | None = None, start: str = HISTORY_START, end: str | None = None, *,
        catalog_only: bool = False, new_only: bool = False,
        markets: list[str] | None = None, db_path=None) -> None:
    """Update the catalogue and optionally retrieve historical data."""
    # As in the professor's program, end is exclusive; include today if
    # available.
    end = end or (date.today() + timedelta(days=1)).isoformat()
    if not catalog_only:
        validate_dates(start, end)
    selected = list(MARKETS) if markets is None else markets
    unknown = sorted(set(selected) - set(MARKETS))
    if unknown:
        raise ValueError(f"Unknown market code: {', '.join(unknown)}")

    if not catalog_only and provider is None:
        # Select the default connector here, not in the database access
        # layer.
        from providers.yahoo_provider import YahooFinanceProvider
        provider = YahooFinanceProvider()

    if provider is not None and str(provider.name).lower() == "mock":
        db_path = MOCK_DB_PATH if db_path is None else db_path
        if Path(db_path).resolve() == Path(DB_PATH).resolve():
            raise ValueError("Mock data cannot be written to the production database")

    # Fallback is enabled only for Yahoo, not for other injected
    # providers.
    use_fallback = provider is not None and str(provider.name).lower() == "yahoo"
    mock_provider = None
    real_path = Path(DB_PATH if db_path is None else db_path).resolve()
    mock_path = (MOCK_DB_PATH if real_path == Path(DB_PATH).resolve()
                 else real_path.with_name(real_path.stem + "_mock.db"))
    if provider is not None and str(provider.name).lower(
    ) != "mock" and real_path == MOCK_DB_PATH.resolve():
        raise ValueError("Yahoo data cannot be written to the mock database")

    if use_fallback and mock_path.resolve() in {real_path, Path(DB_PATH).resolve()}:
        raise ValueError("The fallback database must be separate from the real database")

    print("=" * 55)
    print("MULTI-MARKET FINANCIAL DATABASE")
    print("=" * 55)

    initialise_schema(db_path=db_path)
    with get_connection(db_path=db_path) as connection:
        if provider is not None and not catalog_only:
            _check_database_source(connection, provider)
        _load_catalogue(connection)
        connection.commit()
        count = connection.execute("SELECT COUNT(*) AS n FROM markets").fetchone()["n"]
        print(f"Catalogue updated: {count} markets. Existing history preserved.")

        if catalog_only:
            return

        for code in selected:
            market = MARKETS[code]
            tickers = list(market["instruments"])
            if market.get("benchmark") and market["benchmark"] not in tickers:
                tickers.append(market["benchmark"])

            print(f"\n{market['label']}")
            if not tickers:
                print("  No instruments configured")
                continue

            for ticker in tickers:
                if new_only:
                    row = connection.execute(
                        "SELECT 1 FROM prices WHERE ticker = ? LIMIT 1", (ticker,)
                    ).fetchone()
                    if row:
                        print(f"  {ticker}: historical data already available, skipping")
                        continue
                status = _load_instrument(connection, provider, ticker, start, end)

                # The provider retrieves the data; this module
                # coordinates and saves it.
                if use_fallback and status == "NO_PRICES":
                    # A separate database prevents synthetic
                    # observations from replacing or being mixed with
                    # genuine financial data.
                    print(f"  {ticker}: switching to MockProvider (SYNTHETIC DATA)")
                    if mock_provider is None:
                        from providers.mock_provider import MockProvider
                        mock_provider = MockProvider()
                        initialise_schema(db_path=mock_path)
                        with get_connection(db_path=mock_path) as mock_connection:
                            _check_database_source(mock_connection, mock_provider)
                            _load_catalogue(mock_connection)
                            mock_connection.commit()

                    with get_connection(db_path=mock_path) as mock_connection:
                        _load_instrument(mock_connection, mock_provider, ticker, start, end)

                if use_fallback:
                    time.sleep(REQUEST_PAUSE)

    print("\nDatabase update completed.")


def verify_database(*, db_path=None):
    """Check catalogue coverage, historical observations and foreign
    keys.
    """
    with get_connection(read_only=True, db_path=db_path) as connection:
        market_rows = connection.execute(
            "SELECT market_code, label, asset_class FROM markets ORDER BY asset_class, label"
        ).fetchall()
        actual_codes = {row["market_code"] for row in market_rows}
        missing = sorted(set(MARKETS) - actual_codes)
        print(f"Markets in database: {len(market_rows)} / {len(MARKETS)} configured")
        print("By asset class:", dict(
            sorted(Counter(row["asset_class"] for row in market_rows).items())))
        print("Missing markets:", missing or "none")
        print("\nCATALOGUE STATUS (instruments / tickers with prices):")
        for row in market_rows:
            code = row["market_code"]
            instruments = connection.execute(
                "SELECT COUNT(*) AS n FROM instruments WHERE market_code = ?", (code,)
            ).fetchone()["n"]
            loaded = connection.execute(
                """SELECT COUNT(DISTINCT p.ticker) AS n
                   FROM prices p JOIN instruments i ON i.ticker = p.ticker
                   WHERE i.market_code = ?""", (code,)
            ).fetchone()["n"]
            print(
                f"  {code:19} {instruments:2} instruments / {loaded:2} with prices  {row['label']}")
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        print("\nForeign key violations:", len(violations))
        print("Price observations:", connection.execute(
            "SELECT COUNT(*) FROM prices").fetchone()[0])
        if missing or violations:
            raise SystemExit("ERROR: incomplete catalogue or foreign key violations")


def main():
    parser = argparse.ArgumentParser(
        description="Multi-market financial data manager (Yahoo with synthetic fallback)")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--catalog-only", action="store_true",
                       help="Update catalogue without downloads")
    modes.add_argument("--verify", action="store_true", help="Verify the database without writing")
    parser.add_argument("--new-only", action="store_true",
                        help="Skip tickers with existing prices")
    parser.add_argument("--market", action="append", dest="markets", metavar="CODE")
    parser.add_argument("--mock", action="store_true",
                        help="Use synthetic data in a separate database")
    parser.add_argument("--start", default=HISTORY_START)
    parser.add_argument("--end", default=None)
    args = parser.parse_args()

    db_path = MOCK_DB_PATH if args.mock else None
    if args.verify:
        verify_database(db_path=db_path)
        return

    provider = None
    if args.mock and not args.catalog_only:
        from providers.mock_provider import MockProvider
        provider = MockProvider()

    run(provider, start=args.start, end=args.end, catalog_only=args.catalog_only,
        new_only=args.new_only, markets=args.markets, db_path=db_path)


if __name__ == "__main__":
    main()
