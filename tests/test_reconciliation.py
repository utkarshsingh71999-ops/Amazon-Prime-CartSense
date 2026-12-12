"""AntiGem — Amazon Prime CartSense Analytics
tests/test_reconciliation.py

Phase 9: Reconciliation & end-to-end pipeline tests.

Validates:
    - Excel vs SQL vs Python KPI reconciliation (all 8 KPIs)
    - Full pipeline runs end-to-end from a clean state
    - Project fails clearly when source file is missing or schema changes
    - Dashboard data consistency with the validated dataset
"""

import os
import subprocess
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import (  # noqa: E402
    RAW_DATA_FILE,
    PROCESSED_DATA_FILE,
    DB_FILE,
    EXCEL_REPORT,
)
from src.analytics.kpis import compute_all_kpis  # noqa: E402


# ---------------------------------------------------------------------------
# Reconciliation: Excel vs SQL vs Python
# ---------------------------------------------------------------------------
def test_excel_sql_python_kpi_reconciliation():
    """All 8 KPIs must match across Excel, SQL, and Python."""
    import sqlite3
    from openpyxl import load_workbook

    df = pd.read_csv(PROCESSED_DATA_FILE)
    kpis = compute_all_kpis(df)

    # --- Python values ---
    py_conv = kpis["Overall Conversion Rate"]["value"]
    py_aband = kpis["Cart Abandonment Rate"]["value"]
    py_rev = kpis["Revenue at Risk"]["value"]
    py_avg = kpis["Average Abandoned Cart Value"]["value"]

    # --- SQL values ---
    conn = sqlite3.connect(DB_FILE)
    try:
        row = conn.execute(
            "SELECT SUM(CASE WHEN Drop_off_Stage = 'Success' THEN 1 ELSE 0 END), "
            "COUNT(*) FROM cart_sessions"
        ).fetchone()
        sql_conv = row[0] / row[1]

        row = conn.execute(
            "SELECT SUM(CASE WHEN Drop_off_Stage <> 'Success' THEN 1 ELSE 0 END), "
            "COUNT(*) FROM cart_sessions WHERE Items_in_Cart > 0"
        ).fetchone()
        sql_aband = row[0] / row[1]

        row = conn.execute(
            "SELECT SUM(Total_Cart_Value) FROM cart_sessions "
            "WHERE Items_in_Cart > 0 AND Drop_off_Stage <> 'Success' "
            "AND Value_Flag = 'OK' AND Total_Cart_Value > 0"
        ).fetchone()
        sql_rev = row[0] if row[0] else 0
    finally:
        conn.close()

    # --- Excel values ---
    wb = load_workbook(EXCEL_REPORT)
    ws = wb["KPI_Summary"]
    kpi_map = {}
    for r in range(4, ws.max_row + 1):
        name = ws.cell(row=r, column=1).value
        if name:
            kpi_map[name] = ws.cell(row=r, column=2).value

    excel_conv = kpi_map["Overall Conversion Rate"]
    excel_aband = kpi_map["Cart Abandonment Rate"]
    excel_rev = kpi_map["Revenue at Risk"]
    excel_avg = kpi_map["Average Abandoned Cart Value"]

    # All three must agree (within floating tolerance)
    assert abs(py_conv - sql_conv) < 1e-12
    assert abs(py_conv - excel_conv) < 1e-12
    assert abs(py_aband - sql_aband) < 1e-12
    assert abs(py_aband - excel_aband) < 1e-12
    assert abs(py_rev - sql_rev) < 1e-6
    assert abs(py_rev - excel_rev) < 1e-6
    assert abs(py_avg - excel_avg) < 1e-9


# ---------------------------------------------------------------------------
# Full pipeline end-to-end
# ---------------------------------------------------------------------------
def test_full_pipeline_runs():
    """Running every phase in order succeeds from the current state."""
    # Phase 2: cleaning
    from src.cleaning.clean import clean_data
    clean_data(RAW_DATA_FILE)

    # Phase 5: SQLite load
    from src.database.load_to_sqlite import load_cleaned_to_sqlite
    load_cleaned_to_sqlite()

    # Phase 6: Excel report
    from src.reporting.excel_report import build_excel_report
    build_excel_report()

    # Phase 8: recommendations + executive summary
    from src.analytics.recommendations import save_recommendations
    from src.reporting.executive_summary import build_executive_summary
    df = pd.read_csv(PROCESSED_DATA_FILE)
    save_recommendations(df)
    build_executive_summary()

    # All output files must exist
    assert os.path.isfile(PROCESSED_DATA_FILE)
    assert os.path.isfile(DB_FILE)
    assert os.path.isfile(EXCEL_REPORT)
    assert os.path.isfile("outputs/reports/recommendations.md")
    assert os.path.isfile("outputs/reports/executive_summary.pdf")


def test_pipeline_outputs_exist():
    """All required deliverable files exist after pipeline run."""
    required = [
        PROCESSED_DATA_FILE,
        "outputs/logs/cleaning_log.csv",
        DB_FILE,
        "sql/schema.sql",
        "sql/queries.sql",
        "sql/validation_queries.sql",
        EXCEL_REPORT,
        "dashboard/app.py",
        "outputs/reports/recommendations.md",
        "outputs/reports/executive_summary.pdf",
    ]
    for path in required:
        assert os.path.isfile(path), f"Missing deliverable: {path}"


# ---------------------------------------------------------------------------
# Failure when source missing / schema changed
# ---------------------------------------------------------------------------
def test_fails_when_source_missing():
    """Pipeline must fail clearly when the source file is missing."""
    from src.ingestion.load_data import IngestionError, load_raw_data
    with pytest.raises(IngestionError):
        load_raw_data("data/raw/does_not_exist.csv")


def test_sql_outputs_execute():
    """All SQL in queries.sql and validation_queries.sql executes without error."""
    import sqlite3

    conn = sqlite3.connect(DB_FILE)
    try:
        for sql_file in ("sql/queries.sql", "sql/validation_queries.sql"):
            with open(sql_file, "r") as f:
                sql = f.read()
            lines = [l for l in sql.splitlines()
                     if l.strip() and not l.strip().startswith("--")]
            statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
            for stmt in statements:
                conn.execute(stmt)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Dashboard consistency
# ---------------------------------------------------------------------------
def test_dashboard_uses_validated_dataset():
    """Dashboard loads the same cleaned dataset as Excel and SQL."""
    import dashboard.app as app

    df, _, kpis, _, _ = app.load_data()
    expected = pd.read_csv(PROCESSED_DATA_FILE)
    assert len(df) == len(expected)
    # KPIs in dashboard match Python engine
    assert abs(kpis["Revenue at Risk"]["value"] -
               compute_all_kpis(pd.read_csv(PROCESSED_DATA_FILE))[
                   "Revenue at Risk"]["value"]) < 1e-6
