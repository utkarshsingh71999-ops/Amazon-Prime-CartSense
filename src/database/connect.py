"""AntiGem — Amazon Prime CartSense Analytics
src/database/connect.py

Phase 5: SQLite database connection helper.

Provides a single connection factory used by the loader and query runner.
SQLite is serverless and file-based, so each call opens a fresh connection
to data/database/cartsense.db.
"""

from __future__ import annotations

import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config.settings import DB_FILE  # noqa: E402


def get_connection(db_file: str = DB_FILE) -> sqlite3.Connection:
    """Open (and create if needed) a SQLite connection to the project database.

    The connection uses row_factory=sqlite3.Row so results can be accessed by
    column name, which makes query results easier to work with.
    """
    os.makedirs(os.path.dirname(db_file), exist_ok=True)
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    return conn


def close_connection(conn: sqlite3.Connection) -> None:
    """Safely close a SQLite connection."""
    try:
        conn.close()
    except Exception:  # pragma: no cover - defensive
        pass
