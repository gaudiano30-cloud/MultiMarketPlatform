"""SQLite connections and schema."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from config import DB_PATH


PRAGMAS = ("PRAGMA foreign_keys = ON",)

# Table 1: financial market catalogue.
MARKETS = """
CREATE TABLE IF NOT EXISTS markets (
    market_code TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    asset_class TEXT NOT NULL,
    currency TEXT,
    region TEXT,
    city TEXT,
    latitude REAL,
    longitude REAL,
    kind TEXT
)
"""

# Table 2: instruments and their associated markets.
INSTRUMENTS = """
CREATE TABLE IF NOT EXISTS instruments (
    ticker TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    market_code TEXT NOT NULL,
    is_benchmark INTEGER NOT NULL DEFAULT 0 CHECK (is_benchmark IN (0, 1)),
    instrument_type TEXT NOT NULL DEFAULT 'UNKNOWN',
    price_kind TEXT NOT NULL DEFAULT 'UNKNOWN',
    currency TEXT,
    base_currency TEXT,
    quote_currency TEXT,
    exchange TEXT,
    isin TEXT,
    underlying_ticker TEXT,
    expiry_date TEXT,
    strike REAL,
    option_type TEXT,
    contract_size REAL,
    coupon_rate REAL,
    FOREIGN KEY (market_code) REFERENCES markets(market_code)
)
"""
# The foreign key links each instrument to its market.

# Table 3: historical OHLCV prices.
PRICES = """
CREATE TABLE IF NOT EXISTS prices (
    ticker TEXT NOT NULL,
    date TEXT NOT NULL,
    open REAL,
    high REAL,
    low REAL,
    close REAL NOT NULL,
    adj_close REAL,
    volume INTEGER,
    open_interest REAL,
    settlement REAL,
    implied_volatility REAL,
    bid REAL,
    ask REAL,
    yield_to_maturity REAL,
    PRIMARY KEY (ticker, date),
    FOREIGN KEY (ticker) REFERENCES instruments(ticker)
)
"""
# The composite primary key prevents duplicate ticker/date observations.

# Table 4: historical dividend payments.
DIVIDENDS = """
CREATE TABLE IF NOT EXISTS dividends (
    ticker TEXT NOT NULL,
    date TEXT NOT NULL,
    amount REAL NOT NULL CHECK (amount >= 0),
    PRIMARY KEY (ticker, date),
    FOREIGN KEY (ticker) REFERENCES instruments(ticker)
)
"""

# Table 5: latest available financial fundamentals.
FUNDAMENTALS = """
CREATE TABLE IF NOT EXISTS fundamentals (
    ticker TEXT PRIMARY KEY,
    market_cap REAL,
    pe_ratio REAL,
    eps REAL,
    pb_ratio REAL,
    dividend_yield REAL,
    forward_pe REAL,
    shares_outstanding REAL,
    dividend_rate REAL,
    beta REAL,
    total_assets REAL,
    expense_ratio REAL,
    duration REAL,
    yield_to_maturity REAL,
    bid REAL,
    ask REAL,
    open_interest REAL,
    implied_volatility REAL,
    regular_market_price REAL,
    week_52_high REAL,
    week_52_low REAL,
    snapshot_at TEXT,
    FOREIGN KEY (ticker) REFERENCES instruments(ticker)
)
"""

# Table 6: status of the latest data collection attempt for each ticker.
METADATA = """
CREATE TABLE IF NOT EXISTS metadata (
    ticker TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    last_update TEXT NOT NULL,
    status TEXT NOT NULL,
    rows_loaded INTEGER DEFAULT 0,
    message TEXT,
    FOREIGN KEY (ticker) REFERENCES instruments(ticker)
)
"""

TABLES = (MARKETS, INSTRUMENTS, PRICES, DIVIDENDS, FUNDAMENTALS, METADATA)


MARKETS_EXTRA_COLUMNS = {
    "region": "TEXT",
    "city": "TEXT",
    "latitude": "REAL",
    "longitude": "REAL",
    "kind": "TEXT",
}

INSTRUMENTS_EXTRA_COLUMNS = {
    'instrument_type': "TEXT NOT NULL DEFAULT 'UNKNOWN'",
    'price_kind': "TEXT NOT NULL DEFAULT 'UNKNOWN'",
    'currency': 'TEXT',
    'base_currency': 'TEXT',
    'quote_currency': 'TEXT',
    'exchange': 'TEXT',
    'isin': 'TEXT',
    'underlying_ticker': 'TEXT',
    'expiry_date': 'TEXT',
    'strike': 'REAL',
    'option_type': 'TEXT',
    'contract_size': 'REAL',
    'coupon_rate': 'REAL',
}

PRICES_EXTRA_COLUMNS = {
    'open_interest': 'REAL',
    'settlement': 'REAL',
    'implied_volatility': 'REAL',
    'bid': 'REAL',
    'ask': 'REAL',
    'yield_to_maturity': 'REAL',
}

FUNDAMENTALS_EXTRA_COLUMNS = {
    'forward_pe': 'REAL',
    'shares_outstanding': 'REAL',
    'dividend_rate': 'REAL',
    'beta': 'REAL',
    'total_assets': 'REAL',
    'expense_ratio': 'REAL',
    'duration': 'REAL',
    'yield_to_maturity': 'REAL',
    'bid': 'REAL',
    'ask': 'REAL',
    'open_interest': 'REAL',
    'implied_volatility': 'REAL',
    'regular_market_price': 'REAL',
    'week_52_high': 'REAL',
    'week_52_low': 'REAL',
    'snapshot_at': 'TEXT',
}

# Apply additive migrations to both real and synthetic databases.
SCHEMA_UPGRADES = {
    "markets": MARKETS_EXTRA_COLUMNS,
    "instruments": INSTRUMENTS_EXTRA_COLUMNS,
    "prices": PRICES_EXTRA_COLUMNS,
    "fundamentals": FUNDAMENTALS_EXTRA_COLUMNS,
}

INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_instruments_type ON instruments(instrument_type)",
    "CREATE INDEX IF NOT EXISTS idx_prices_date ON prices(date)",
    "CREATE INDEX IF NOT EXISTS idx_instruments_market ON instruments(market_code)",
    "CREATE INDEX IF NOT EXISTS idx_markets_asset_region ON markets(asset_class, region)",
)
ALL_STATEMENTS = PRAGMAS + TABLES + INDEXES


@contextmanager
def get_connection(read_only: bool = False, *, db_path=None):
    """Open a connection and always close it after use."""
    path = Path(DB_PATH if db_path is None else db_path).resolve()

    if read_only:
        # Read-only mode prevents accidental writes from the dashboard.
        connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path)

    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
    finally:
        connection.close()


def create_database_tables(connection):
    """Create missing tables and indexes without deleting existing
    data.
    """
    cursor = connection.cursor()

    for statement in TABLES:
        cursor.execute(statement)

    # Existing observations are retained. New fields start as NULL or
    # UNKNOWN.
    for table, columns in SCHEMA_UPGRADES.items():
        cursor.execute(f"PRAGMA table_info({table})")
        existing = {row[1] for row in cursor.fetchall()}
        for column, data_type in columns.items():
            if column not in existing:
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {data_type}")

    for statement in INDEXES:
        cursor.execute(statement)

    connection.commit()


def initialise_schema(*, db_path=None) -> None:
    """Initialise the configured database or an explicitly selected
    database.
    """
    with get_connection(db_path=db_path) as connection:
        create_database_tables(connection)


def database_exists(*, db_path=None) -> bool:
    """Check whether the financial database has all six required
    tables.
    """
    required = {"markets", "instruments", "prices", "dividends", "fundamentals", "metadata"}
    try:
        with get_connection(read_only=True, db_path=db_path) as connection:
            rows = connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        return required.issubset({row["name"] for row in rows})
    except sqlite3.Error:
        return False
