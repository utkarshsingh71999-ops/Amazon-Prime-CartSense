"""AntiGem — Amazon Prime CartSense Analytics
src/ingestion/explore.py

Phase 1: Exploratory Data Analysis.
Profiles the raw CSV in detail and writes an EDA report to outputs/logs/eda_report.txt.
Read-only: the original raw file is never modified.
"""

from __future__ import annotations

import os
import re
import sys
from collections import Counter

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config.settings import RAW_DATA_FILE  # noqa: E402
from src.ingestion.load_data import load_raw_data  # noqa: E402

REPORT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "outputs",
    "logs",
    "eda_report.txt",
)


def profile_column(df: pd.DataFrame, col: str) -> str:
    """Return a text profile for a single column."""
    lines = []
    series = df[col]
    n_missing = int((series == "").sum())
    n_unique = int(series.nunique())
    lines.append(f"  Column: {col}")
    lines.append(f"    Missing (blank): {n_missing}")
    lines.append(f"    Unique values:   {n_unique}")

    if col in ("Session_Duration_Mins", "Total_Cart_Value", "Items_in_Cart"):
        numeric = pd.to_numeric(series, errors="coerce")
        valid = numeric.dropna()
        if len(valid) > 0:
            lines.append(f"    Numeric range:   {valid.min()} to {valid.max()}")
            lines.append(f"    Non-numeric:     {int(numeric.isna().sum() - (series == '').sum())}")
        else:
            lines.append("    Numeric range:   (no valid values)")
    else:
        # Top 10 values
        top = series[series != ""].value_counts().head(10)
        lines.append("    Top values:")
        for val, cnt in top.items():
            lines.append(f"      '{val}': {cnt}")

    return "\n".join(lines)


def main() -> None:
    df = load_raw_data()
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)

    report_lines = []
    report_lines.append("=" * 70)
    report_lines.append("EXPLORATORY DATA ANALYSIS REPORT")
    report_lines.append("Amazon Prime CartSense — Cart Abandonment Analytics")
    report_lines.append(f"Source: {RAW_DATA_FILE}")
    report_lines.append("=" * 70)
    report_lines.append("")
    report_lines.append(f"Total rows:   {len(df)}")
    report_lines.append(f"Total columns: {len(df.columns)}")
    report_lines.append("")
    report_lines.append("COLUMN PROFILES")
    report_lines.append("-" * 70)
    for col in df.columns:
        report_lines.append(profile_column(df, col))
        report_lines.append("")

    # Duplicates
    report_lines.append("-" * 70)
    report_lines.append("DUPLICATE ANALYSIS")
    report_lines.append("-" * 70)
    dup_session_ids = df[df.duplicated(subset=["Session_ID"], keep=False)]
    report_lines.append(f"Rows with duplicate Session_ID: {len(dup_session_ids)}")
    report_lines.append(f"Unique Session_IDs that are duplicated: {dup_session_ids['Session_ID'].nunique()}")
    # Check whether duplicates are exact or conflicting
    if len(dup_session_ids) > 0:
        grouped = dup_session_ids.sort_values("Session_ID").groupby("Session_ID")
        exact_dupes = 0
        conflicting = 0
        for sid, group in grouped:
            if group.drop(columns=["Session_ID"]).drop_duplicates().shape[0] == 1:
                exact_dupes += 1
            else:
                conflicting += 1
        report_lines.append(f"Exact duplicate records:   {exact_dupes} Session_IDs")
        report_lines.append(f"Conflicting records:       {conflicting} Session_IDs")

    # Date formats
    report_lines.append("")
    report_lines.append("-" * 70)
    report_lines.append("DATE FORMAT ANALYSIS (Session_Date)")
    report_lines.append("-" * 70)
    dates = df["Session_Date"]
    iso = dates.str.match(r"^\d{4}-\d{2}-\d{2}$").sum()
    us = dates.str.match(r"^\d{2}/\d{2}/\d{4}$").sum()
    other = len(dates) - iso - us
    report_lines.append(f"YYYY-MM-DD (ISO):  {iso}")
    report_lines.append(f"MM/DD/YYYY (US):   {us}")
    report_lines.append(f"Other/unknown:     {other}")

    # Funnel stage values
    report_lines.append("")
    report_lines.append("-" * 70)
    report_lines.append("DROP-OFF STAGE VALUES (raw, before cleaning)")
    report_lines.append("-" * 70)
    for val, cnt in df["Drop_off_Stage"].value_counts().items():
        report_lines.append(f"  '{val}': {cnt}")

    # Prime status values
    report_lines.append("")
    report_lines.append("-" * 70)
    report_lines.append("PRIME MEMBER STATUS VALUES (raw, before cleaning)")
    report_lines.append("-" * 70)
    for val, cnt in df["Prime_Member_Status"].value_counts().items():
        report_lines.append(f"  '{val}': {cnt}")

    # Duration outliers
    report_lines.append("")
    report_lines.append("-" * 70)
    report_lines.append("DURATION OUTLIERS (>180 mins)")
    report_lines.append("-" * 70)
    dur = pd.to_numeric(df["Session_Duration_Mins"], errors="coerce")
    outliers = dur[dur > 180]
    report_lines.append(f"Sessions with duration > 180 mins: {len(outliers)}")
    if len(outliers) > 0:
        report_lines.append(f"Values: {sorted(outliers.tolist())}")

    # Value outliers
    report_lines.append("")
    report_lines.append("-" * 70)
    report_lines.append("CART VALUE OUTLIERS & NEGATIVES")
    report_lines.append("-" * 70)
    val = pd.to_numeric(df["Total_Cart_Value"], errors="coerce")
    neg = val[val < 0]
    high = val[val > 1000]
    report_lines.append(f"Negative cart values: {len(neg)}  -> {sorted(neg.round(2).tolist())}")
    report_lines.append(f"Cart values > 1000:   {len(high)} -> {sorted(high.round(2).tolist())}")

    # Item outliers
    report_lines.append("")
    report_lines.append("-" * 70)
    report_lines.append("ITEM COUNT OUTLIERS (>20 items)")
    report_lines.append("-" * 70)
    items = pd.to_numeric(df["Items_in_Cart"], errors="coerce")
    big_items = items[items > 20]
    report_lines.append(f"Sessions with > 20 items: {len(big_items)} -> {sorted(big_items.tolist())}")

    # Blank cart value with items > 0
    report_lines.append("")
    report_lines.append("-" * 70)
    report_lines.append("BLANK CART VALUE WITH ITEMS > 0")
    report_lines.append("-" * 70)
    items_num = pd.to_numeric(df["Items_in_Cart"], errors="coerce")
    val_num = pd.to_numeric(df["Total_Cart_Value"], errors="coerce")
    blank_val_items = df[(items_num > 0) & (val_num.isna())]
    report_lines.append(f"Count: {len(blank_val_items)}")

    report_lines.append("")
    report_lines.append("=" * 70)
    report_lines.append("END OF EDA REPORT")
    report_lines.append("=" * 70)

    report_text = "\n".join(report_lines)
    print(report_text)

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(report_text + "\n")
    print(f"\nEDA report saved to: {REPORT_PATH}")


if __name__ == "__main__":
    main()
