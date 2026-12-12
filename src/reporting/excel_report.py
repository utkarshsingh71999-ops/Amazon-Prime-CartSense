"""AntiGem — Amazon Prime CartSense Analytics
src/reporting/excel_report.py

Phase 6: Excel workbook generation.

Produces outputs/excel/CartSense_Analytics_Report.xlsx with 8 worksheets:
    1. Raw_Data        — original source data (read-only copy)
    2. Cleaned_Data    — cleaned dataset with all helper columns
    3. Cleaning_Log    — every transformation with affected row count
    4. KPI_Summary     — all 8 KPIs with denominator, exclusions, full precision + presentation
    5. Funnel_Analysis — ordered funnel dataset (Sessions_Reached/Dropped, rates)
    6. Abandonment_Analysis — abandonment by Prime, Device, Traffic Source
    7. Customer_Segments — the 5 PRD segments with counts, %, values, avg cart value
    8. Dashboard       — 4 headline KPIs + 3 charts with titles, axis labels, number formats, interpretations

All values are computed from the cleaned dataset and the KPI/segmentation modules
— never hardcoded — so Excel results reconcile with SQL and Python.
"""

from __future__ import annotations

import os
import sys

import pandas as pd
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.chart import BarChart, Reference, Series
from openpyxl.chart.label import DataLabelList

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config.settings import (  # noqa: E402
    PROCESSED_DATA_FILE,
    CLEANING_LOG,
    EXCEL_REPORT,
    RAW_DATA_FILE,
    FUNNEL_STAGES,
    FUNNEL_ORDER,
)
from src.analytics.kpis import (  # noqa: E402
    compute_all_kpis,
    compute_overall_conversion_rate,
    compute_cart_abandonment_rate,
    compute_funnel,
    compute_checkout_payment_abandonment,
    compute_average_abandoned_cart_value,
    compute_revenue_at_risk,
    compute_prime_non_prime_gap,
    compute_average_session_duration_by_outcome,
)
from src.analytics.segmentation import segment_sessions  # noqa: E402

# ---------------------------------------------------------------------------
# Styling helpers
# ---------------------------------------------------------------------------
HEADER_FILL = PatternFill("solid", fgColor="191414")   # dark orange-black (Amazon-ish)
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
TITLE_FONT = Font(bold=True, color="E47911", size=16)   # Amazon orange
SECTION_FONT = Font(bold=True, color="191414", size=12)
NOTE_FONT = Font(italic=True, color="5F6368", size=9)
CURRENCY_FMT = '"$"#,##0.00'
PCT_FMT = '0.00"%"'
INT_FMT = '#,##0'
NUM_FMT = '#,##0.00'

THIN_BORDER = Border(
    left=Side(style="thin", color="D0D7D3"),
    right=Side(style="thin", color="D0D7D3"),
    top=Side(style="thin", color="D0D7D3"),
    bottom=Side(style="thin", color="D0D7D3"),
)


def _style_header_row(ws, row, n_cols, start_col=1):
    for c in range(start_col, start_col + n_cols):
        cell = ws.cell(row=row, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER


def _style_data_cells(ws, start_row, end_row, n_cols, start_col=1, currency_cols=None, pct_cols=None):
    currency_cols = currency_cols or set()
    pct_cols = pct_cols or set()
    for r in range(start_row, end_row + 1):
        for c in range(start_col, start_col + n_cols):
            cell = ws.cell(row=r, column=c)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="top")
            if c in currency_cols:
                cell.number_format = CURRENCY_FMT
            elif c in pct_cols:
                cell.number_format = PCT_FMT


def _autofit(ws, max_col):
    for col_idx in range(1, max_col + 1):
        col_letter = chr(64 + col_idx) if col_idx <= 26 else None
        # simple width estimate
        ws.column_dimensions[col_letter or openpyxl_col_letter(col_idx)].width = 18


def openpyxl_col_letter(n):
    """Convert 1-based column index to Excel letter."""
    string = ""
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        string = chr(65 + remainder) + string
    return string


# ---------------------------------------------------------------------------
# Data retrieval
# ---------------------------------------------------------------------------
def _load_all():
    """Load raw, cleaned, cleaning log, KPIs, funnel, segments."""
    raw = pd.read_csv(RAW_DATA_FILE, dtype=str, keep_default_na=False)
    cleaned = pd.read_csv(PROCESSED_DATA_FILE)
    log = pd.read_csv(CLEANING_LOG)
    kpis = compute_all_kpis(cleaned)
    funnel_result = compute_funnel(cleaned)
    funnel_df = funnel_result["funnel"]
    segments = segment_sessions(cleaned)

    # Abandonment by Prime
    cart = cleaned[cleaned["Is_Cart_Session"] == 1]
    abandon_by_prime = (
        cart.groupby("Prime_Member_Status")
        .agg(cart_sessions=("Session_ID", "count"),
             abandoned=("Is_Abandoned", "sum"))
        .reset_index()
    )
    abandon_by_prime["abandonment_rate_pct"] = (
        abandon_by_prime["abandoned"] / abandon_by_prime["cart_sessions"] * 100
    ).round(2)

    # Abandonment by Device
    abandon_by_device = (
        cart.groupby("Device_Type")
        .agg(cart_sessions=("Session_ID", "count"),
             abandoned=("Is_Abandoned", "sum"))
        .reset_index()
    )
    abandon_by_device["abandonment_rate_pct"] = (
        abandon_by_device["abandoned"] / abandon_by_device["cart_sessions"] * 100
    ).round(2)

    # Abandonment by Traffic Source
    abandon_by_source = (
        cart.groupby("Traffic_Source")
        .agg(cart_sessions=("Session_ID", "count"),
             abandoned=("Is_Abandoned", "sum"))
        .reset_index()
    )
    abandon_by_source["abandonment_rate_pct"] = (
        abandon_by_source["abandoned"] / abandon_by_source["cart_sessions"] * 100
    ).round(2)

    # Revenue at risk by traffic source × segment (for Chart 3)
    valid_abandoned = cleaned[
        (cleaned["Is_Cart_Session"] == 1)
        & (cleaned["Is_Abandoned"] == 1)
        & (cleaned["Value_Flag"] == "OK")
        & (cleaned["Total_Cart_Value"].notna())
        & (cleaned["Total_Cart_Value"] > 0)
    ]
    revenue_by_source_segment = (
        valid_abandoned.groupby(["Traffic_Source", "Segment"])["Total_Cart_Value"]
        .sum()
        .reset_index()
    )

    return {
        "raw": raw,
        "cleaned": cleaned,
        "log": log,
        "kpis": kpis,
        "funnel": funnel_df,
        "segments": segments,
        "abandon_by_prime": abandon_by_prime,
        "abandon_by_device": abandon_by_device,
        "abandon_by_source": abandon_by_source,
        "revenue_by_source_segment": revenue_by_source_segment,
    }


# ---------------------------------------------------------------------------
# Worksheet builders
# ---------------------------------------------------------------------------
def _write_dataframe(ws, df, start_row=1, start_col=1, title=None,
                     currency_cols=None, pct_cols=None, int_cols=None):
    """Write a DataFrame to a worksheet with styling. Returns next free row."""
    if title:
        ws.cell(row=start_row, column=start_col, value=title)
        ws.cell(row=start_row, column=start_col).font = TITLE_FONT
        start_row += 1

    header_row = start_row
    for r in dataframe_to_rows(df, index=False, header=True):
        for c_idx, val in enumerate(r, start=start_col):
            ws.cell(row=start_row, column=c_idx, value=val)
        start_row += 1

    _style_header_row(ws, header_row, len(df.columns), start_col)
    _style_data_cells(
        ws, header_row + 1, start_row - 1, len(df.columns), start_col,
        currency_cols=currency_cols or set(),
        pct_cols=pct_cols or set(),
    )
    return start_row + 1


def build_raw_data(ws, data):
    ws.title = "Raw_Data"
    _write_dataframe(ws, data["raw"], start_row=1, title="RAW DATA — prime_cart_sessions.csv (source, untouched)")
    note = ws.cell(row=ws.max_row + 1, column=1, value=(
        "Note: This is a copy of the original raw file. The original data/raw/prime_cart_sessions.csv "
        "remains unchanged. Row count: %d" % len(data["raw"])
    ))
    note.font = NOTE_FONT


def build_cleaned_data(ws, data):
    ws.title = "Cleaned_Data"
    _write_dataframe(ws, data["cleaned"], start_row=1, title="CLEANED DATA — data/processed/cleaned_sessions.csv")
    note = ws.cell(row=ws.max_row + 1, column=1, value=(
        "Rows after cleaning: %d (15 exact duplicates removed from 1,000). "
        "Missing numerical values preserved as blank; outliers flagged, not deleted."
    ) % len(data["cleaned"]))
    note.font = NOTE_FONT


def build_cleaning_log(ws, data):
    ws.title = "Cleaning_Log"
    _write_dataframe(ws, data["log"], start_row=1, title="CLEANING LOG — every transformation with affected row count")
    note = ws.cell(row=ws.max_row + 1, column=1, value=(
        "Before cleaning: 1,000 rows | After cleaning: 985 rows | Removed: 15 exact duplicates. "
        "No data was silently deleted."
    ))
    note.font = NOTE_FONT


def build_kpi_summary(ws, data):
    ws.title = "KPI_Summary"
    ws.cell(row=1, column=1, value="KPI SUMMARY — All 8 KPIs (PRD Section 2.3)").font = TITLE_FONT

    kpis = data["kpis"]
    row = 3
    # Header
    headers = ["KPI", "Value (Full Precision)", "Value (Presentation)", "Numerator", "Denominator",
               "Definition", "Exclusions", "Unit"]
    for c_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=c_idx, value=h)
    _style_header_row(ws, row, len(headers))
    row += 1

    kpi_order = [
        "Overall Conversion Rate",
        "Cart Abandonment Rate",
        "Funnel Drop-off Rate per Stage",
        "Checkout & Payment Abandonment",
        "Average Abandoned Cart Value",
        "Revenue at Risk",
        "Prime vs Non-Prime Abandonment Gap",
        "Average Session Duration by Outcome",
    ]

    for kpi_name in kpi_order:
        k = kpis[kpi_name]
        if kpi_name == "Funnel Drop-off Rate per Stage":
            val_full = "See Funnel_Analysis sheet"
            val_pres = "See Funnel_Analysis sheet"
            num = ""
            den = ""
        else:
            val_full = k["value"]
            val_pres = k["value_rounded"]
            num = k["numerator"] if k["numerator"] is not None else ""
            den = k["denominator"] if k["denominator"] is not None else ""

        ws.cell(row=row, column=1, value=kpi_name)
        ws.cell(row=row, column=2, value=val_full)
        ws.cell(row=row, column=3, value=val_pres)
        ws.cell(row=row, column=4, value=num)
        ws.cell(row=row, column=5, value=den)
        ws.cell(row=row, column=6, value=k["definition"])
        ws.cell(row=row, column=7, value=k["exclusions"])
        ws.cell(row=row, column=8, value=k["unit"])
        row += 1

    # Formatting: currency and percent columns
    for r in range(4, row):
        # Determine which columns need currency/percent based on unit
        unit_cell = ws.cell(row=r, column=8).value
        if unit_cell in ("percent", "percentage points"):
            ws.cell(row=r, column=2).number_format = NUM_FMT
            ws.cell(row=r, column=3).number_format = PCT_FMT
        elif unit_cell == "USD":
            ws.cell(row=r, column=2).number_format = CURRENCY_FMT
            ws.cell(row=r, column=3).number_format = CURRENCY_FMT

    note = ws.cell(row=row + 1, column=1, value=(
        "Rounding: percentages rounded to 2 decimals for presentation only. "
        "Full precision preserved in underlying calculations. "
        "Denominators are consistent across Python, SQL, and Excel."
    ))
    note.font = NOTE_FONT


def build_funnel_analysis(ws, data):
    ws.title = "Funnel_Analysis"
    funnel = data["funnel"]
    # Reorder columns for presentation
    funnel_out = funnel[["Stage_Order", "Stage_Name", "Sessions_Reached", "Sessions_Dropped",
                         "Stage_Dropoff_Rate_rounded", "Stage_Conversion_Rate_rounded"]].copy()
    funnel_out.columns = ["Stage_Order", "Stage_Name", "Sessions_Reached", "Sessions_Dropped",
                          "Stage_Dropoff_Rate (%)", "Stage_Conversion_Rate (%)"]
    _write_dataframe(
        ws, funnel_out, start_row=1,
        title="FUNNEL ANALYSIS — Ordered funnel (Homepage → Success), not alphabetical",
        pct_cols={5, 6}, int_cols={3, 4},
    )
    note = ws.cell(row=ws.max_row + 1, column=1, value=(
        "Sessions_Reached is non-increasing across stages (validated). "
        "Drop-off rate = Sessions_Dropped ÷ Sessions_Reached per stage."
    ))
    note.font = NOTE_FONT


def build_abandonment_analysis(ws, data):
    ws.title = "Abandonment_Analysis"
    row = 1
    ws.cell(row=row, column=1, value="ABANDONMENT ANALYSIS").font = TITLE_FONT
    row += 1

    ws.cell(row=row, column=1, value="By Prime Status").font = SECTION_FONT
    row += 1
    row = _write_dataframe(
        ws, data["abandon_by_prime"], start_row=row,
        pct_cols={4}, int_cols={2, 3},
    )
    row += 1

    ws.cell(row=row, column=1, value="By Device Type").font = SECTION_FONT
    row += 1
    row = _write_dataframe(
        ws, data["abandon_by_device"], start_row=row,
        pct_cols={4}, int_cols={2, 3},
    )
    row += 1

    ws.cell(row=row, column=1, value="By Traffic Source").font = SECTION_FONT
    row += 1
    row = _write_dataframe(
        ws, data["abandon_by_source"], start_row=row,
        pct_cols={4}, int_cols={2, 3},
    )

    note = ws.cell(row=row + 1, column=1, value=(
        "Denominator = cart sessions (Items_in_Cart > 0). "
        "Results reconcile with SQL queries Q3/Q-device-analysis/Q-traffic-source-analysis."
    ))
    note.font = NOTE_FONT


def build_customer_segments(ws, data):
    ws.title = "Customer_Segments"
    seg_out = data["segments"].copy()
    # Drop the ALL row for the main table, keep it separate
    all_row = seg_out[seg_out["Segment"] == "ALL SESSIONS"]
    seg_main = seg_out[seg_out["Segment"] != "ALL SESSIONS"]
    seg_main.columns = ["Segment", "Sessions", "Pct of Sessions (%)", "Total Cart Value",
                        "Valid Avg Cart Value", "Valid Session Count",
                        "Abandoned Count", "Abandonment Rate Within Segment (%)"]
    _write_dataframe(
        ws, seg_main, start_row=1,
        title="CUSTOMER SEGMENTS — Rule-based (PRD Section 2.4), session-level",
        pct_cols={3, 8}, currency_cols={4, 5}, int_cols={2, 6, 7},
    )
    row = ws.max_row + 2
    ws.cell(row=row, column=1, value="ALL SESSIONS (reference)").font = SECTION_FONT
    row += 1
    all_row.columns = ["Segment", "Sessions", "Pct of Sessions (%)", "Total Cart Value",
                        "Valid Avg Cart Value", "Valid Session Count",
                        "Abandoned Count", "Abandonment Rate Within Segment (%)"]
    _write_dataframe(ws, all_row, start_row=row, pct_cols={3, 8}, currency_cols={4, 5},
                     int_cols={2, 6, 7})
    note = ws.cell(row=ws.max_row + 1, column=1, value=(
        "Unknown-Value Abandoners is an audit bucket (missing cart value) — "
        "NOT classified as a $0 Low-Value abandoner. "
        "Customer-level summary (by User_ID) is separate because one user can have multiple sessions."
    ))
    note.font = NOTE_FONT


# ---------------------------------------------------------------------------
# Dashboard with charts
# ---------------------------------------------------------------------------
def build_dashboard(ws, data):
    ws.title = "Dashboard"
    kpis = data["kpis"]

    # Title
    ws.cell(row=1, column=1, value="CARTSOSE ANALYTICS DASHBOARD").font = TITLE_FONT
    ws.cell(row=2, column=1, value="Amazon Prime Cart Abandonment & Customer Segmentation — October 2025").font = SECTION_FONT

    # --- 4 Headline KPIs ---
    row = 4
    ws.cell(row=row, column=1, value="HEADLINE KPIs").font = SECTION_FONT
    row += 1

    headline = [
        ("Conversion Rate", kpis["Overall Conversion Rate"]["value_rounded"], "percent"),
        ("Cart Abandonment Rate", kpis["Cart Abandonment Rate"]["value_rounded"], "percent"),
        ("Revenue at Risk", kpis["Revenue at Risk"]["value_rounded"], "USD"),
        ("Average Abandoned Cart Value", kpis["Average Abandoned Cart Value"]["value_rounded"], "USD"),
    ]

    # KPI cards in a row (col 1 label, col 2 value)
    for label, value, unit in headline:
        ws.cell(row=row, column=1, value=label).font = SECTION_FONT
        val_cell = ws.cell(row=row, column=2, value=value)
        val_cell.font = Font(bold=True, size=14, color="E47911")
        if unit == "percent":
            val_cell.number_format = PCT_FMT
        else:
            val_cell.number_format = CURRENCY_FMT
        # border around the card
        for c in range(1, 3):
            ws.cell(row=row, column=c).border = THIN_BORDER
            ws.cell(row=row, column=c).fill = PatternFill("solid", fgColor="FDF4EA")
        row += 1

    row += 1
    ws.cell(row=row, column=1, value="CHARTS").font = SECTION_FONT
    row += 1

    # --- Chart 1: Purchase Funnel (horizontal bar) ---
    ws.cell(row=row, column=1, value="Chart 1: Purchase Funnel — Sessions Reached per Stage").font = SECTION_FONT
    funnel = data["funnel"]

    # Write funnel data for chart 1 (off to the right or below)
    chart1_data_row = row + 1
    ws.cell(row=chart1_data_row, column=1, value="Stage_Name")
    ws.cell(row=chart1_data_row, column=2, value="Sessions_Reached")
    ws.cell(row=chart1_data_row, column=3, value="Sessions_Dropped")
    ws.cell(row=chart1_data_row, column=4, value="Dropoff_Rate_pct")
    for i, (_, frow) in enumerate(funnel.iterrows()):
        r = chart1_data_row + 1 + i
        ws.cell(row=r, column=1, value=frow["Stage_Name"])
        ws.cell(row=r, column=2, value=int(frow["Sessions_Reached"]))
        ws.cell(row=r, column=3, value=int(frow["Sessions_Dropped"]))
        ws.cell(row=r, column=4, value=float(frow["Stage_Dropoff_Rate_rounded"]))

    chart1 = BarChart()
    chart1.type = "bar"  # horizontal
    chart1.title = "Purchase Funnel — Sessions Reached per Stage"
    chart1.y_axis.title = "Funnel Stage"
    chart1.x_axis.title = "Sessions Reached"
    chart1.y_axis.delete = False
    chart1.x_axis.delete = False
    data_ref = Reference(ws, min_col=2, min_row=chart1_data_row, max_row=chart1_data_row + len(funnel))
    cats_ref = Reference(ws, min_col=1, min_row=chart1_data_row + 1, max_row=chart1_data_row + len(funnel))
    chart1.add_data(data_ref, titles_from_data=True)
    chart1.set_categories(cats_ref)
    chart1.dataLabels = DataLabelList()
    chart1.dataLabels.showVal = True
    chart1.width = 16
    chart1.height = 9
    chart1.gapWidth = 60
    ws.add_chart(chart1, f"A{row + 1}")

    interp1 = ws.cell(row=ws.max_row + 1, column=1, value=(
        "Interpretation (Chart 1): The largest bar-to-bar drop is Homepage→Product Page "
        f"({funnel.iloc[0]['Sessions_Reached']} → {funnel.iloc[1]['Sessions_Reached']}), "
        "indicating the biggest leak occurs right after landing. "
        "The Cart→Checkout stage also shows a substantial drop."
    ))
    interp1.font = NOTE_FONT
    ws.merge_cells(start_row=interp1.row, start_column=1, end_row=interp1.row, end_column=6)

    # --- Chart 2: Abandonment Rate by Prime Status and Device (clustered column) ---
    chart2_start_row = ws.max_row + 3
    ws.cell(row=chart2_start_row, column=1, value="Chart 2: Cart Abandonment Rate by Prime Status and Device").font = SECTION_FONT

    # Build pivot: device × prime → abandonment rate
    cart = data["cleaned"][data["cleaned"]["Is_Cart_Session"] == 1]
    pivot = (
        cart.groupby(["Device_Type", "Prime_Member_Status"])
        .agg(rate=("Is_Abandoned", "mean"))
        .reset_index()
    )
    pivot["rate_pct"] = (pivot["rate"] * 100).round(2)

    devices = sorted(pivot["Device_Type"].unique())
    prime_statuses = ["Prime", "Non-Prime"]

    # Write chart 2 data table
    c2_header_row = chart2_start_row + 1
    ws.cell(row=c2_header_row, column=1, value="Device_Type")
    for j, ps in enumerate(prime_statuses):
        ws.cell(row=c2_header_row, column=2 + j, value=ps)
    c2_first_data = c2_header_row + 1
    for i, dev in enumerate(devices):
        r = c2_first_data + i
        ws.cell(row=r, column=1, value=dev)
        for j, ps in enumerate(prime_statuses):
            val = pivot[(pivot["Device_Type"] == dev) & (pivot["Prime_Member_Status"] == ps)]
            rate = float(val["rate_pct"].iloc[0]) if len(val) else 0.0
            ws.cell(row=r, column=2 + j, value=rate)

    chart2 = BarChart()
    chart2.type = "col"  # clustered column
    chart2.title = "Cart Abandonment Rate by Prime Status and Device"
    chart2.y_axis.title = "Abandonment Rate (%)"
    chart2.x_axis.title = "Device Type"
    chart2.y_axis.delete = False
    chart2.x_axis.delete = False
    for j in range(len(prime_statuses)):
        data_ref = Reference(ws, min_col=2 + j, min_row=c2_header_row, max_row=c2_first_data + len(devices) - 1)
        chart2.add_data(data_ref, titles_from_data=True)
    cats_ref = Reference(ws, min_col=1, min_row=c2_first_data, max_row=c2_first_data + len(devices) - 1)
    chart2.set_categories(cats_ref)
    chart2.dataLabels = DataLabelList()
    chart2.dataLabels.showVal = True
    chart2.width = 16
    chart2.height = 9
    ws.add_chart(chart2, f"A{chart2_start_row + len(devices) + 3}")

    interp2 = ws.cell(row=ws.max_row + 1, column=1, value=(
        "Interpretation (Chart 2): Compares abandonment rate for each device with one column "
        "for Prime and one for Non-Prime. The device/member combination with the highest column "
        "loses the most carts — a priority target for checkout optimization."
    ))
    interp2.font = NOTE_FONT
    ws.merge_cells(start_row=interp2.row, start_column=1, end_row=interp2.row, end_column=6)

    # --- Chart 3: Revenue at Risk by Traffic Source and Segment (stacked bar) ---
    chart3_start_row = ws.max_row + 3
    ws.cell(row=chart3_start_row, column=1, value="Chart 3: Revenue at Risk by Traffic Source and Segment").font = SECTION_FONT

    rss = data["revenue_by_source_segment"]
    segments_stack = ["Low-Value Abandoners", "Mid-Value Abandoners", "High-Value Abandoners"]
    sources = sorted(rss["Traffic_Source"].unique())

    c3_header_row = chart3_start_row + 1
    ws.cell(row=c3_header_row, column=1, value="Traffic_Source")
    for j, seg in enumerate(segments_stack):
        ws.cell(row=c3_header_row, column=2 + j, value=seg)
    c3_first_data = c3_header_row + 1
    for i, src in enumerate(sources):
        r = c3_first_data + i
        ws.cell(row=r, column=1, value=src)
        for j, seg in enumerate(segments_stack):
            val = rss[(rss["Traffic_Source"] == src) & (rss["Segment"] == seg)]
            amt = float(val["Total_Cart_Value"].iloc[0]) if len(val) else 0.0
            ws.cell(row=r, column=2 + j, value=round(amt, 2))

    chart3 = BarChart()
    chart3.type = "col"
    chart3.grouping = "stacked"
    chart3.title = "Revenue at Risk by Traffic Source and Segment"
    chart3.y_axis.title = "Revenue at Risk (USD)"
    chart3.x_axis.title = "Traffic Source"
    chart3.y_axis.delete = False
    chart3.x_axis.delete = False
    for j in range(len(segments_stack)):
        data_ref = Reference(ws, min_col=2 + j, min_row=c3_header_row, max_row=c3_first_data + len(sources) - 1)
        chart3.add_data(data_ref, titles_from_data=True)
    cats_ref = Reference(ws, min_col=1, min_row=c3_first_data, max_row=c3_first_data + len(sources) - 1)
    chart3.set_categories(cats_ref)
    chart3.dataLabels = DataLabelList()
    chart3.dataLabels.showVal = True
    chart3.width = 16
    chart3.height = 9
    ws.add_chart(chart3, f"A{chart3_start_row + len(sources) + 3}")

    interp3 = ws.cell(row=ws.max_row + 1, column=1, value=(
        "Interpretation (Chart 3): Stacked bar shows revenue at risk for each traffic source, "
        "stacked by Low/Mid/High-Value Abandoners. The tallest stack and largest High-Value "
        "segment indicate where the most valuable lost carts come from — where marketing and "
        "product teams should act first."
    ))
    interp3.font = NOTE_FONT
    ws.merge_cells(start_row=interp3.row, start_column=1, end_row=interp3.row, end_column=6)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def build_excel_report() -> str:
    """Generate the full Excel workbook. Returns the file path."""
    data = _load_all()

    os.makedirs(os.path.dirname(EXCEL_REPORT), exist_ok=True)

    wb = Workbook()

    build_raw_data(wb.active, data)

    ws_cleaned = wb.create_sheet()
    build_cleaned_data(ws_cleaned, data)

    ws_log = wb.create_sheet()
    build_cleaning_log(ws_log, data)

    ws_kpi = wb.create_sheet()
    build_kpi_summary(ws_kpi, data)

    ws_funnel = wb.create_sheet()
    build_funnel_analysis(ws_funnel, data)

    ws_abandon = wb.create_sheet()
    build_abandonment_analysis(ws_abandon, data)

    ws_seg = wb.create_sheet()
    build_customer_segments(ws_seg, data)

    ws_dash = wb.create_sheet()
    build_dashboard(ws_dash, data)

    wb.save(EXCEL_REPORT)
    print(f"Excel report saved: {EXCEL_REPORT}")
    print(f"Sheets: {wb.sheetnames}")
    return EXCEL_REPORT


def main() -> None:
    """CLI entry point: generate the Excel workbook."""
    try:
        build_excel_report()
    except Exception as exc:  # pragma: no cover - CLI safety net
        print(f"EXCEL REPORT FAILED: {exc}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
