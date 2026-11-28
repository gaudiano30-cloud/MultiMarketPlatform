"""Read-only queries over the market databases."""

import pandas as pd
from config import (DB_PATH, MOCK_DB_PATH, DISTRIBUTION_TYPES,
                    snapshot_fields)
from .connection import get_connection, database_exists


def _database_path(source):
    if source == "yahoo":
        return DB_PATH
    if source == "mock":
        return MOCK_DB_PATH
    raise ValueError(f"Unknown source: {source}")


def source_available(source):
    return database_exists(db_path=_database_path(source))


def source_for_ticker(ticker):
    """Use mock only if the ticker has no real price history at all."""
    for source in ("yahoo", "mock"):
        if source_available(source):
            with get_connection(read_only=True, db_path=_database_path(source)) as connection:
                if connection.execute(
                        "SELECT 1 FROM prices WHERE ticker = ? LIMIT 1", (ticker,)).fetchone():
                    return source
    return "yahoo"


def list_markets(*, source="yahoo") -> pd.DataFrame:
    """Return market catalogue including region and coordinates for the
    globe.
    """
    query = """SELECT market_code, label, asset_class, currency,
                      region, city, latitude, longitude, kind
               FROM markets ORDER BY asset_class, region, label"""
    with get_connection(read_only=True, db_path=_database_path(source)) as connection:
        return pd.read_sql_query(query, connection)


def list_instruments(market_code: str, include_benchmark: bool = False, *,
                     source="yahoo") -> pd.DataFrame:
    query = """SELECT ticker, name, is_benchmark, instrument_type, price_kind FROM instruments
               WHERE market_code = ? AND (is_benchmark = 0 OR ? = 1)
               ORDER BY name"""
    with get_connection(read_only=True, db_path=_database_path(source)) as connection:
        return pd.read_sql_query(query, connection, params=(market_code, int(include_benchmark)))


def get_instrument(ticker, *, source="yahoo") -> dict:
    """Return classification and optional reference/contract
    information.
    """
    with get_connection(read_only=True, db_path=_database_path(source)) as connection:
        row = connection.execute(
            "SELECT * FROM instruments WHERE ticker = ?", (ticker,)).fetchone()
    return dict(row) if row else {}


def get_prices(ticker: str, start: str | None = None, end: str |
               None = None, *, source="yahoo") -> pd.DataFrame:
    query = "SELECT date, open, high, low, close, adj_close, volume, open_interest, settlement, implied_volatility, bid, ask, yield_to_maturity FROM prices WHERE ticker = ?"
    params = [ticker]
    if start:
        query += " AND date >= ?"
        params.append(start)
    if end:
        query += " AND date <= ?"
        params.append(end)
    query += " ORDER BY date"
    with get_connection(read_only=True, db_path=_database_path(source)) as connection:
        frame = pd.read_sql_query(query, connection, params=params, parse_dates=["date"])
    instrument_type = get_instrument(ticker, source=source).get("instrument_type", "UNKNOWN")
    # Hide inapplicable legacy values until observations are refreshed.
    if instrument_type in {"FX_SPOT", "FX_FORWARD", "INDEX", "BOND_YIELD"}:
        frame["volume"] = float("nan")
    if instrument_type not in DISTRIBUTION_TYPES:
        frame["adj_close"] = float("nan")
    return frame.set_index("date")


def get_market_closes(market_code: str, start: str | None = None,
                      end: str | None = None, *, source="yahoo") -> pd.DataFrame:
    query = """SELECT p.date, i.name, CASE WHEN i.instrument_type IN ('STOCK', 'EQUITY_ETF', 'BOND_ETF')
                    THEN COALESCE(p.adj_close, p.close) ELSE p.close END AS adj_close
               FROM prices p JOIN instruments i ON i.ticker = p.ticker
               WHERE i.market_code = ? AND i.is_benchmark = 0"""
    params = [market_code]
    if start:
        query += " AND p.date >= ?"
        params.append(start)
    if end:
        query += " AND p.date <= ?"
        params.append(end)
    with get_connection(read_only=True, db_path=_database_path(source)) as connection:
        frame = pd.read_sql_query(query, connection, params=params, parse_dates=["date"])
    if frame.empty:
        return frame
    return frame.pivot(index="date", columns="name", values="adj_close").sort_index()


def get_dividends(ticker: str, *, source="yahoo") -> pd.DataFrame:
    instrument_type = get_instrument(ticker, source=source).get("instrument_type", "UNKNOWN")
    if instrument_type not in DISTRIBUTION_TYPES:
        return pd.DataFrame({"date": pd.Series(dtype="datetime64[ns]"),
                             "amount": pd.Series(dtype="float64")})
    query = "SELECT date, amount FROM dividends WHERE ticker = ? ORDER BY date"
    with get_connection(read_only=True, db_path=_database_path(source)) as connection:
        return pd.read_sql_query(query, connection, params=(ticker,), parse_dates=["date"])


def get_snapshot(ticker: str, *, source="yahoo") -> dict:
    """Read the latest snapshot, including its retrieval timestamp."""
    instrument_type = get_instrument(ticker, source=source).get("instrument_type", "UNKNOWN")
    with get_connection(read_only=True, db_path=_database_path(source)) as connection:
        row = connection.execute(
            "SELECT * FROM fundamentals WHERE ticker = ?", (ticker,)).fetchone()
    if not row:
        return {}
    if source == "mock" and instrument_type != "STOCK":
        # Old mock databases contain fabricated equity ratios for other
        # types.
        return {}
    allowed = snapshot_fields(instrument_type)
    result = {key: value for key, value in dict(row).items()
              if key in allowed or key in {"ticker", "snapshot_at"}}
    return result if any(result.get(key) is not None for key in allowed) else {}


def get_fundamentals(ticker: str, *, source="yahoo") -> dict:
    """Numeric snapshot for the existing dashboard (timestamp is
    separate).
    """
    return {key: value for key, value in get_snapshot(ticker, source=source).items()
            if key != "snapshot_at"}


def get_metadata(*, source="yahoo") -> pd.DataFrame:
    query = """SELECT m.ticker, i.name, m.provider, m.last_update, m.status, m.rows_loaded
               FROM metadata m JOIN instruments i ON i.ticker = m.ticker
               ORDER BY m.last_update DESC"""
    with get_connection(read_only=True, db_path=_database_path(source)) as connection:
        return pd.read_sql_query(query, connection)


def last_update_timestamp(*, source="yahoo") -> str | None:
    """Date and time of the most recent successful collection, or
    None.
    """
    with get_connection(read_only=True, db_path=_database_path(source)) as connection:
        row = connection.execute(
            "SELECT last_update FROM metadata WHERE status = 'OK' ORDER BY last_update DESC LIMIT 1"
        ).fetchone()
    if not row or not row["last_update"]:
        return None
    return row["last_update"][:16].replace("T", " ")
