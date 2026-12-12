"""AntiGem — Amazon Prime CartSense Analytics
src/database/load_to_sqlite.py

Phase 5: Load the cleaned dataset into SQLite.

Reads data/processed/cleaned_sessions.csv (produced by Phase 2), creates the
cart_sessions table using sql/schema.sql, and inserts all rows.

Raw data is never touched — only the cleaned copy is loaded.
"""

from __future__ import annotations

import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config.settings import (  # noqa: E402
    PROCESSED_DATA_FILE,
    DB_FILE,
)
from src.database.connect import get_connection, close_connection  # noqa: E402


def load_cleaned_to_sqlite(
    cleaned_file: str = PROCESSED_DATA_FILE,
    db_file: str = DB_FILE,
    schema_file: str = None,
) -> int:
    """Load cleaned sessions into SQLite.

    Parameters
    ----------
    cleaned_file : str
        Path to the cleaned CSV (default: data/processed/cleaned_sessions.csv).
    db_file : str
        Path to the SQLite database file.
    schema_file : str
        Path to sql/schema.sql. Defaults to sql/schema.sql next to the project root.

    Returns
    -------
    int
        Number of rows inserted.

    Raises
    ------
    FileNotFoundError
        If the cleaned CSV does not exist (run Phase 2 first).
    """
    if schema_file is None:
        schema_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "sql",
            "schema.sql",
        )

    if not os.path.isfile(cleaned_file):
        raise FileNotFoundError(
            f"Cleaned data not found: {cleaned_file}\n"
            "Run Phase 2 (src/cleaning/clean.py) first to generate it."
        )

    # Read cleaned data
    df = pd.read_csv(cleaned_file)

    # Ensure column order matches the schema table definition
    expected_cols = [
        "Session_ID", "User_ID", "Session_Date", "Prime_Member_Status",
        "Device_Type", "Traffic_Source", "Session_Duration_Mins",
        "Items_in_Cart", "Total_Cart_Value", "Drop_off_Stage",
        "Duration_Flag", "Value_Flag", "Value_Missing", "Stage_Order",
        "Is_Cart_Session", "Is_Abandoned", "Segment",
    ]
    missing = [c for c in expected_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Cleaned data missing columns: {missing}")

    df = df[expected_cols]

    # Convert NaN/pd.NA to None for SQLite NULL storage
    df = df.where(pd.notna(df), None)

    # Read and execute schema
    with open(schema_file, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    conn = get_connection(db_file)
    try:
        conn.executescript(schema_sql)

        # Insert rows using parameterized INSERT (safe, SQLite-compatible)
        placeholders = ", ".join(["?"] * len(expected_cols))
        col_list = ", ".join(expected_cols)
        insert_sql = f"INSERT INTO cart_sessions ({col_list}) VALUES ({placeholders})"

        rows = [tuple(row) for row in df.itertuples(index=False, name=None)]
        conn.executemany(insert_sql, rows)
        conn.commit()

        inserted = conn.execute("SELECT COUNT(*) FROM cart_sessions").fetchone()[0]
    finally:
        close_connection(conn)

    print(f"Loaded {inserted} rows into {db_file} (table: cart_sessions)")
    return inserted


def main() -> None:
    """CLI entry point: load cleaned data into SQLite."""
    try:
        load_cleaned_to_sqlite()
    except Exception as exc:  # pragma: no cover - CLI safety net
        print(f"SQLITE LOAD FAILED: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
