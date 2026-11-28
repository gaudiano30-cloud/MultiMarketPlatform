"""Starred instruments per user, in their own SQLite file."""

import sqlite3
import time
from contextlib import contextmanager

from config import DATA_DIR

WATCHLIST_PATH = DATA_DIR / "watchlist.sqlite3"

# Owner used when no authenticated session is available (local or
# desktop).
LOCAL_OWNER = "local"


@contextmanager
def _connection():
    WATCHLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(WATCHLIST_PATH), timeout=15)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialise() -> None:
    """One row per owner and instrument; re-starring is not an error."""
    with _connection() as database:
        database.execute("""
            CREATE TABLE IF NOT EXISTS watchlist (
                owner TEXT NOT NULL,
                ticker TEXT NOT NULL,
                added_at INTEGER NOT NULL,
                PRIMARY KEY (owner, ticker)
            )
        """)


def current_owner() -> str:
    """Signed-in username, or the shared local owner.

    Dash callbacks run inside a Flask request, so the authentication
    service registered by protect_dash can be reached here. Any failure
    degrades to the local list rather than losing the user's selections.
    """
    try:
        from flask import current_app, has_request_context, session
        if not has_request_context():
            return LOCAL_OWNER
        service = current_app.extensions.get("mfe_auth_service")
        if service is None:
            return LOCAL_OWNER
        user = service.current_user(session.get("auth_token"))
        return user["username"] if user else LOCAL_OWNER
    except Exception:
        return LOCAL_OWNER


def tickers(owner: str | None = None) -> list[str]:
    """Starred instruments, most recently added first.

    The file lives on an ephemeral filesystem in a cloud deployment, so
    a missing table is recreated rather than being allowed to break the
    page.
    """
    owner = current_owner() if owner is None else owner
    try:
        with _connection() as database:
            rows = database.execute(
                "SELECT ticker FROM watchlist WHERE owner = ? ORDER BY added_at DESC",
                (owner,),
            ).fetchall()
    except sqlite3.DatabaseError:
        initialise()
        return []
    return [row["ticker"] for row in rows]


def toggle(ticker: str, owner: str | None = None) -> list[str]:
    """Add or remove one instrument and return the updated list."""
    owner = current_owner() if owner is None else owner
    if not ticker:
        return tickers(owner)
    with _connection() as database:
        existing = database.execute(
            "SELECT 1 FROM watchlist WHERE owner = ? AND ticker = ?", (owner, ticker)
        ).fetchone()
        if existing:
            database.execute(
                "DELETE FROM watchlist WHERE owner = ? AND ticker = ?", (owner, ticker))
        else:
            database.execute(
                "INSERT INTO watchlist (owner, ticker, added_at) VALUES (?, ?, ?)",
                (owner, ticker, int(time.time())),
            )
    return tickers(owner)
