"""AntiGem — Amazon Prime CartSense Analytics
tests/test_database.py

Phase 5 tests: SQLite database and SQL analysis.
Validates database creation, row counts, schema, query execution,
and validation query results.
"""

import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import DB_FILE  # noqa: E402


def test_database_file_exists():
    """The SQLite database file must exist after Phase 5 load."""
    assert os.path.isfile(DB_FILE), f"Database not found: {DB_FILE}"


def test_table_row_count():
    """cart_sessions table must contain 985 rows (cleaned data)."""
    conn = sqlite3.connect(DB_FILE)
    try:
        count = conn.execute("SELECT COUNT(*) FROM cart_sessions").fetchone()[0]
    finally:
        conn.close()
    assert count == 985


def test_table_schema_columns():
    """cart_sessions must have all expected columns."""
    expected = [
        "Session_ID", "User_ID", "Session_Date", "Prime_Member_Status",
        "Device_Type", "Traffic_Source", "Session_Duration_Mins",
        "Items_in_Cart", "Total_Cart_Value", "Drop_off_Stage",
        "Duration_Flag", "Value_Flag", "Value_Missing", "Stage_Order",
        "Is_Cart_Session", "Is_Abandoned", "Segment",
    ]
    conn = sqlite3.connect(DB_FILE)
    try:
        cols = [row[1] for row in conn.execute("PRAGMA table_info(cart_sessions)").fetchall()]
    finally:
        conn.close()
    for col in expected:
        assert col in cols, f"Missing column: {col}"


def test_no_duplicate_session_ids_in_db():
    """No duplicate Session_ID in the database table."""
    conn = sqlite3.connect(DB_FILE)
    try:
        dupes = conn.execute(
            "SELECT COUNT(*) - COUNT(DISTINCT Session_ID) FROM cart_sessions"
        ).fetchone()[0]
    finally:
        conn.close()
    assert dupes == 0


def test_segment_column_valid_values():
    """Segment values must be from the allowed set."""
    valid = {
        "Browsers", "Purchasers", "Low-Value Abandoners",
        "Mid-Value Abandoners", "High-Value Abandoners",
        "Unknown-Value Abandoners",
    }
    conn = sqlite3.connect(DB_FILE)
    try:
        values = [r[0] for r in conn.execute("SELECT DISTINCT Segment FROM cart_sessions").fetchall()]
    finally:
        conn.close()
    assert set(values) == valid


def test_sql_queries_file_exists():
    """queries.sql must exist."""
    assert os.path.isfile("sql/queries.sql")


def test_validation_queries_file_exists():
    """validation_queries.sql must exist."""
    assert os.path.isfile("sql/validation_queries.sql")


def test_all_validation_queries_pass():
    """Every validation query must return PASS."""
    conn = sqlite3.connect(DB_FILE)
    try:
        # Read and run each validation statement
        with open("sql/validation_queries.sql", "r") as f:
            sql = f.read()
        # Strip comment lines and split on semicolons
        lines = [l for l in sql.splitlines() if l.strip() and not l.strip().startswith("--")]
        statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
        for stmt in statements:
            cur = conn.execute(stmt)
            row = cur.fetchone()
            if row is None:
                continue  # placeholder with no rows
            result = row[1] if len(row) > 1 else row[0]
            assert result == "PASS", f"Validation failed: {stmt[:80]}... result={result}"
    finally:
        conn.close()


def test_kpi_reconciliation_sql_vs_python():
    """SQL KPI results must match Python-calculated KPIs (reconciliation test)."""
    conn = sqlite3.connect(DB_FILE)
    try:
        # Overall conversion rate from SQL
        row = conn.execute(
            "SELECT SUM(CASE WHEN Drop_off_Stage = 'Success' THEN 1 ELSE 0 END) AS purchases, "
            "COUNT(*) AS total FROM cart_sessions"
        ).fetchone()
        sql_conversion = row[0] / row[1] if row[1] else 0

        # Cart abandonment rate from SQL
        row = conn.execute(
            "SELECT SUM(CASE WHEN Drop_off_Stage <> 'Success' THEN 1 ELSE 0 END) AS abandoned, "
            "COUNT(*) AS cart_sessions FROM cart_sessions WHERE Items_in_Cart > 0"
        ).fetchone()
        sql_abandonment = row[0] / row[1] if row[1] else 0

        # Revenue at risk from SQL
        row = conn.execute(
            "SELECT SUM(Total_Cart_Value) FROM cart_sessions "
            "WHERE Items_in_Cart > 0 AND Drop_off_Stage <> 'Success' "
            "AND Value_Flag = 'OK' AND Total_Cart_Value > 0"
        ).fetchone()
        sql_revenue = row[0] if row[0] else 0
    finally:
        conn.close()

    # Python-calculated values (from kpis.py)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from src.analytics.kpis import (  # noqa: E402
        compute_overall_conversion_rate,
        compute_cart_abandonment_rate,
        compute_revenue_at_risk,
    )
    import pandas as pd

    df = pd.read_csv("data/processed/cleaned_sessions.csv")
    py_conversion = compute_overall_conversion_rate(df)["value"]
    py_abandonment = compute_cart_abandonment_rate(df)["value"]
    py_revenue = compute_revenue_at_risk(df)["value"]

    assert abs(sql_conversion - py_conversion) < 1e-9
    assert abs(sql_abandonment - py_abandonment) < 1e-9
    assert abs(sql_revenue - py_revenue) < 1e-6
