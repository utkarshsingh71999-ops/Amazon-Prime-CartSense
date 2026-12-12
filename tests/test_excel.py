"""AntiGem — Amazon Prime CartSense Analytics
tests/test_excel.py

Phase 6 tests: Excel workbook.
Validates sheet count, sheet names, chart presence, KPI reconciliation with
Python/SQL, and headline KPIs on the Dashboard.
"""

import os
import sys

import pandas as pd
import pytest
from openpyxl import load_workbook

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import EXCEL_REPORT  # noqa: E402


@pytest.fixture(scope="module")
def wb():
    return load_workbook(EXCEL_REPORT)


# ---------------------------------------------------------------------------
# Structure
# ---------------------------------------------------------------------------
def test_excel_file_exists():
    assert os.path.isfile(EXCEL_REPORT), f"Excel report missing: {EXCEL_REPORT}"


def test_all_required_sheets(wb):
    required = [
        "Raw_Data", "Cleaned_Data", "Cleaning_Log", "KPI_Summary",
        "Funnel_Analysis", "Abandonment_Analysis", "Customer_Segments", "Dashboard",
    ]
    for name in required:
        assert name in wb.sheetnames, f"Missing sheet: {name}"


def test_raw_data_matches_source(wb):
    """Raw_Data sheet row count matches the source CSV."""
    raw_csv = pd.read_csv("data/raw/prime_cart_sessions.csv")
    ws = wb["Raw_Data"]
    # Count data rows (title row 1, header row 2, data from row 3, note at end)
    n_csv = len(raw_csv)
    n_sheet = ws.max_row - 3
    assert n_sheet == n_csv


def test_cleaned_data_row_count(wb):
    """Cleaned_Data has 985 rows."""
    ws = wb["Cleaned_Data"]
    n_sheet = ws.max_row - 3  # title + header + trailing note
    assert n_sheet == 985


# ---------------------------------------------------------------------------
# KPI reconciliation
# ---------------------------------------------------------------------------
def test_kpi_summary_reconciles_with_python(wb):
    """KPI values in Excel match Python-calculated values (full precision)."""
    import pandas as pd
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from src.analytics.kpis import compute_all_kpis

    df = pd.read_csv("data/processed/cleaned_sessions.csv")
    kpis = compute_all_kpis(df)

    ws = wb["KPI_Summary"]
    # Find rows by KPI name in column 1
    kpi_map = {}
    for r in range(4, ws.max_row + 1):
        name = ws.cell(row=r, column=1).value
        if name:
            kpi_map[name] = r

    # Overall Conversion Rate
    r = kpi_map["Overall Conversion Rate"]
    excel_val = ws.cell(row=r, column=2).value
    py_val = kpis["Overall Conversion Rate"]["value"]
    assert abs(excel_val - py_val) < 1e-12

    # Cart Abandonment Rate
    r = kpi_map["Cart Abandonment Rate"]
    excel_val = ws.cell(row=r, column=2).value
    py_val = kpis["Cart Abandonment Rate"]["value"]
    assert abs(excel_val - py_val) < 1e-12

    # Revenue at Risk
    r = kpi_map["Revenue at Risk"]
    excel_val = ws.cell(row=r, column=2).value
    py_val = kpis["Revenue at Risk"]["value"]
    assert abs(excel_val - py_val) < 1e-6

    # Average Abandoned Cart Value
    r = kpi_map["Average Abandoned Cart Value"]
    excel_val = ws.cell(row=r, column=2).value
    py_val = kpis["Average Abandoned Cart Value"]["value"]
    assert abs(excel_val - py_val) < 1e-9


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def test_dashboard_has_three_charts(wb):
    ws = wb["Dashboard"]
    assert len(ws._charts) == 3, f"Expected 3 charts, found {len(ws._charts)}"


def test_chart_titles(wb):
    ws = wb["Dashboard"]
    titles = []
    for ch in ws._charts:
        t = ch.title.tx.rich.p[0].r[0].t if ch.title else ""
        titles.append(t)
    assert any("Funnel" in t for t in titles), f"Missing funnel chart: {titles}"
    assert any("Prime" in t and "Device" in t for t in titles), f"Missing prime/device chart: {titles}"
    assert any("Revenue at Risk" in t and "Traffic Source" in t for t in titles), f"Missing revenue chart: {titles}"


def test_chart_types(wb):
    """Chart 1 horizontal bar, Charts 2 & 3 column."""
    ws = wb["Dashboard"]
    chart1 = ws._charts[0]
    chart2 = ws._charts[1]
    chart3 = ws._charts[2]
    assert chart1.type == "bar", f"Chart 1 should be horizontal bar, got {chart1.type}"
    assert chart2.type == "col", f"Chart 2 should be clustered column, got {chart2.type}"
    assert chart3.type == "col", f"Chart 3 should be stacked column, got {chart3.type}"


def test_charts_have_titles_and_axis_labels(wb):
    """Every chart must have a title and axis labels."""
    ws = wb["Dashboard"]
    for ch in ws._charts:
        assert ch.title is not None, "Chart missing title"
        assert ch.y_axis.title is not None, f"Chart missing y-axis title: {ch.title}"
        assert ch.x_axis.title is not None, f"Chart missing x-axis title: {ch.title}"


# ---------------------------------------------------------------------------
# Dashboard headline KPIs
# ---------------------------------------------------------------------------
def test_dashboard_headline_kpis(wb):
    """Dashboard must have 4 headline KPIs: Conversion Rate, Cart Abandonment Rate,
    Revenue at Risk, Average Abandoned Cart Value."""
    ws = wb["Dashboard"]
    labels = []
    for r in range(1, 20):
        v = ws.cell(row=r, column=1).value
        if v:
            labels.append(v)
    text = " ".join(str(l) for l in labels)
    assert "Conversion Rate" in text
    assert "Cart Abandonment Rate" in text
    assert "Revenue at Risk" in text
    assert "Average Abandoned Cart Value" in text


# ---------------------------------------------------------------------------
# Funnel validation
# ---------------------------------------------------------------------------
def test_funnel_reached_non_increasing(wb):
    ws = wb["Funnel_Analysis"]
    reached = []
    for r in range(2, ws.max_row + 1):
        v = ws.cell(row=r, column=3).value
        if isinstance(v, (int, float)):
            reached.append(v)
    assert len(reached) == 6
    for i in range(len(reached) - 1):
        assert reached[i] >= reached[i + 1], f"Funnel not non-increasing at index {i}"


# ---------------------------------------------------------------------------
# Segments
# ---------------------------------------------------------------------------
def test_customer_segments_present(wb):
    ws = wb["Customer_Segments"]
    names = []
    for r in range(1, ws.max_row + 1):
        v = ws.cell(row=r, column=1).value
        if v:
            names.append(v)
    expected = {"Browsers", "Purchasers", "Low-Value Abandoners",
                "Mid-Value Abandoners", "High-Value Abandoners"}
    assert expected.issubset(set(names)), f"Missing segments: {expected - set(names)}"


# ---------------------------------------------------------------------------
# Cleaning log
# ---------------------------------------------------------------------------
def test_cleaning_log_present(wb):
    ws = wb["Cleaning_Log"]
    has_dupes = any("Duplicate" in str(ws.cell(row=r, column=1).value or "")
                    for r in range(1, ws.max_row + 1))
    assert has_dupes, "Cleaning log missing duplicate-removal step"
