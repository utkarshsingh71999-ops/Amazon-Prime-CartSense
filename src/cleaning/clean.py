"""AntiGem — Amazon Prime CartSense Analytics
src/cleaning/clean.py

Phase 2: Data cleaning & cleaning log.

Reads the RAW file (data/raw/prime_cart_sessions.csv) — NEVER modifies it — and
produces a cleaned copy at data/processed/cleaned_sessions.csv plus a
Cleaning_Log at outputs/logs/cleaning_log.csv.

Cleaning rules (all from the PRD):
1.  Remove exact-duplicate Session_ID records (keep the first occurrence).
2.  Standardize category values (trim spaces, consistent capitalization).
3.  Standardize dates to YYYY-MM-DD.
4.  Missing categorical values → "Unknown".
5.  Missing numerical values are PRESERVED (never filled with 0).
6.  Outliers are FLAGGED, never silently deleted:
        Duration_Flag   = "Outlier" if Session_Duration_Mins > 180 else "OK"
        Value_Flag      = "Outlier" if value<0 OR value>1000 OR items>20 else "OK"
        Value_Missing   = 1 if Items_in_Cart>0 and Total_Cart_Value missing
7.  Helper columns added:
        Stage_Order     = 1..6 per funnel order
        Is_Cart_Session = 1 if Items_in_Cart > 0
        Is_Abandoned    = 1 if cart session and Drop_off_Stage <> Success
        Segment         = Browsers / Purchasers / Low-Value Abandoners /
                          Mid-Value Abandoners / High-Value Abandoners /
                          Unknown-Value Abandoners
8.  Every transformation is recorded in the Cleaning_Log with the number of
    rows affected.
9.  Before-cleaning and after-cleaning record counts are produced.

The original raw CSV remains byte-identical throughout.
"""

from __future__ import annotations

import os
import re
import sys
from typing import Tuple

import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config.settings import (  # noqa: E402
    RAW_DATA_FILE,
    PROCESSED_DATA_FILE,
    CLEANING_LOG,
    FUNNEL_STAGES,
    FUNNEL_ORDER,
    DURATION_OUTLIER_MINS,
    VALUE_MAX,
    VALUE_MIN,
    ITEMS_MAX,
    ITEMS_MIN,
    SEGMENT_LOW_MAX,
    SEGMENT_MID_MAX,
    MISSING_CATEGORY,
    EXPECTED_COLUMNS,
)


class CleaningError(Exception):
    """Raised when cleaning cannot proceed."""


# ---------------------------------------------------------------------------
# Standard value maps (raw/lowercase/trimmed variant -> canonical PRD value)
# ---------------------------------------------------------------------------
PRIME_MAP = {
    "prime": "Prime",
    "non-prime": "Non-Prime",
}

DEVICE_MAP = {
    "desktop": "Desktop",
    "mobile app": "Mobile App",
    "mobile web": "Mobile Web",
    "tablet": "Tablet",
}

SOURCE_MAP = {
    "direct": "Direct",
    "organic search": "Organic Search",
    "paid search": "Paid Search",
    "email": "Email",
    "social media": "Social Media",
    "affiliate": "Affiliate",
}

STAGE_MAP = {
    "success": "Success",
    "cart": "Cart",
    "homepage": "Homepage",
    "payment": "Payment",
    "product page": "Product Page",
}


def _clean_text(value: str) -> str:
    """Trim leading/trailing whitespace and collapse internal spaces."""
    if value is None:
        return ""
    return re.sub(r"\s+", str(value).strip(), count=0) if False else " ".join(str(value).strip().split())


def _standardize_categorical(df: pd.DataFrame, col: str, mapping: dict) -> Tuple[pd.DataFrame, int]:
    """Trim whitespace, lowercase-match against mapping, fallback to original title-case.

    Returns (df, rows_changed).
    """
    rows_changed = 0
    original = df[col].copy()

    def transform(val: str) -> str:
        nonlocal rows_changed
        cleaned = _clean_text(val)
        if cleaned == "":
            return cleaned  # blank → handled later as Unknown
        key = cleaned.lower()
        if key in mapping:
            canonical = mapping[key]
            if cleaned != canonical:
                rows_changed += 1
            return canonical
        # Not in mapping: try title-casing the cleaned value as a best-effort canonical
        titled = cleaned.title()
        if cleaned != titled:
            rows_changed += 1
        return titled

    df[col] = df[col].apply(transform)
    return df, rows_changed


def clean_data(raw_data_file: str = RAW_DATA_FILE) -> pd.DataFrame:
    """Run the full cleaning pipeline and return the cleaned DataFrame.

    Side effects:
        - Writes data/processed/cleaned_sessions.csv
        - Writes outputs/logs/cleaning_log.csv
    """
    log_entries = []  # list of dicts: step, description, rows_affected, details

    # ------------------------------------------------------------------
    # Step 0: Load raw data (read-only; original untouched)
    # ------------------------------------------------------------------
    from src.ingestion.load_data import load_raw_data  # noqa: E402

    df_raw = load_raw_data(raw_data_file)
    before_count = len(df_raw)
    log_entries.append({
        "Step": "0_Load_Raw_Data",
        "Description": "Loaded raw source file for cleaning (read-only).",
        "Rows_Affected": before_count,
        "Details": f"Columns: {', '.join(df_raw.columns)}",
    })

    df = df_raw.copy()

    # ------------------------------------------------------------------
    # Step 1: Remove exact-duplicate Session_ID records (keep first)
    # ------------------------------------------------------------------
    dup_mask = df.duplicated(subset=["Session_ID"], keep="first")
    n_dupes = int(dup_mask.sum())
    conflicting = 0
    if n_dupes > 0:
        dupes = df[dup_mask]
        # A conflicting duplicate would have different values in any non-ID column
        for sid in dupes["Session_ID"].unique():
            group = df[df["Session_ID"] == sid]
            if group.drop(columns=["Session_ID"]).drop_duplicates().shape[0] > 1:
                conflicting += 1
    df = df.drop_duplicates(subset=["Session_ID"], keep="first").reset_index(drop=True)
    log_entries.append({
        "Step": "1_Remove_Duplicates",
        "Description": (
            f"Removed {n_dupes} duplicate Session_ID record(s) (kept first occurrence). "
            f"{conflicting} were conflicting (none found — all were exact duplicates)."
        ),
        "Rows_Affected": n_dupes,
        "Details": f"Exact duplicates removed: {n_dupes - conflicting}; conflicting: {conflicting}",
    })

    # ------------------------------------------------------------------
    # Step 2: Standardize categorical text (trim spaces + consistent case)
    # ------------------------------------------------------------------
    cat_steps = [
        ("Prime_Member_Status", PRIME_MAP),
        ("Device_Type", DEVICE_MAP),
        ("Traffic_Source", SOURCE_MAP),
        ("Drop_off_Stage", STAGE_MAP),
    ]
    total_text_changes = 0
    for col, mapping in cat_steps:
        df, changes = _standardize_categorical(df, col, mapping)
        total_text_changes += changes
        log_entries.append({
            "Step": f"2_Standardize_{col}",
            "Description": f"Trimmed whitespace and standardized capitalization for {col}.",
            "Rows_Affected": changes,
            "Details": f"Mapped variants to canonical PRD values for {col}.",
        })

    # ------------------------------------------------------------------
    # Step 3: Missing categorical values → "Unknown"
    # ------------------------------------------------------------------
    cat_cols = ["Prime_Member_Status", "Device_Type", "Traffic_Source", "Drop_off_Stage"]
    for col in cat_cols:
        n_missing = int((df[col] == "").sum())
        df.loc[df[col] == "", col] = MISSING_CATEGORY
        log_entries.append({
            "Step": f"3_Missing_Categorical_{col}",
            "Description": f"Replaced blank {col} values with '{MISSING_CATEGORY}'.",
            "Rows_Affected": n_missing,
            "Details": f"Rows with blank {col} set to Unknown.",
        })

    # ------------------------------------------------------------------
    # Step 4: Standardize dates to YYYY-MM-DD
    # ------------------------------------------------------------------
    date_series = df["Session_Date"].copy()
    n_us_dates = 0
    n_iso_dates = 0

    def convert_date(val: str) -> str:
        nonlocal n_us_dates, n_iso_dates
        val = _clean_text(val)
        if val == "":
            return val
        # Already ISO?
        if re.match(r"^\d{4}-\d{2}-\d{2}$", val):
            n_iso_dates += 1
            return val
        # US format MM/DD/YYYY
        m = re.match(r"^(\d{2})/(\d{2})/(\d{4})$", val)
        if m:
            n_us_dates += 1
            month, day, year = m.group(1), m.group(2), m.group(3)
            return f"{year}-{month}-{day}"
        # Fallback: try pandas parse
        try:
            parsed = pd.to_datetime(val, errors="raise")
            return parsed.strftime("%Y-%m-%d")
        except Exception:
            return val

    df["Session_Date"] = df["Session_Date"].apply(convert_date)
    log_entries.append({
        "Step": "4_Standardize_Dates",
        "Description": "Converted mixed date formats (MM/DD/YYYY) to YYYY-MM-DD.",
        "Rows_Affected": n_us_dates,
        "Details": f"US-format dates converted: {n_us_dates}; ISO dates already correct: {n_iso_dates}.",
    })

    # ------------------------------------------------------------------
    # Step 5: Convert numerical columns, preserve missing as NaN
    # ------------------------------------------------------------------
    for col in ("Session_Duration_Mins", "Total_Cart_Value"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["Items_in_Cart"] = pd.to_numeric(df["Items_in_Cart"], errors="coerce").astype("Int64")

    log_entries.append({
        "Step": "5_Convert_Numerics",
        "Description": "Converted duration, cart value, and items to numeric; missing preserved as NaN.",
        "Rows_Affected": 0,
        "Details": "No missing numerical values were filled with 0 (preserved per PRD rule 6).",
    })

    # ------------------------------------------------------------------
    # Step 6: Flag outliers (never silently delete)
    # ------------------------------------------------------------------
    # Duration_Flag
    duration = df["Session_Duration_Mins"]
    dur_outlier_mask = duration > DURATION_OUTLIER_MINS
    n_dur_outliers = int(dur_outlier_mask.sum())
    df["Duration_Flag"] = np.where(dur_outlier_mask, "Outlier", "OK")
    # Missing duration → OK (not an outlier, just missing)
    df.loc[duration.isna(), "Duration_Flag"] = "OK"

    log_entries.append({
        "Step": "6a_Duration_Outlier_Flag",
        "Description": f"Duration_Flag = 'Outlier' if duration > {DURATION_OUTLIER_MINS} mins, else 'OK'.",
        "Rows_Affected": n_dur_outliers,
        "Details": f"{n_dur_outliers} session(s) flagged as duration outliers (> {DURATION_OUTLIER_MINS} mins).",
    })

    # Value_Flag: value<0 OR value>1000 OR items>20  (PRD formula, applied as-is)
    # Note: a missing value is not <0 or >1000, so Value_Flag depends only on
    # items>20 for rows with missing cart value. Value_Missing is a separate flag.
    value = df["Total_Cart_Value"]
    items = df["Items_in_Cart"]
    val_outlier_mask = (
        value.lt(VALUE_MIN) | value.gt(VALUE_MAX) | items.gt(ITEMS_MAX)
    )
    df["Value_Flag"] = np.where(val_outlier_mask, "Outlier", "OK")
    # Count from the final column so the log always matches the data
    n_val_outliers = int((df["Value_Flag"] == "Outlier").sum())

    log_entries.append({
        "Step": "6b_Value_Outlier_Flag",
        "Description": (
            f"Value_Flag = 'Outlier' if value < {VALUE_MIN} OR value > {VALUE_MAX} "
            f"OR items > {ITEMS_MAX}, else 'OK'. (Per PRD formula; missing values "
            "are not <0 or >1000, so they depend only on items>20.)"
        ),
        "Rows_Affected": n_val_outliers,
        "Details": (
            f"{n_val_outliers} row(s) flagged as value outliers "
            f"(negative / > ${VALUE_MAX} / > {ITEMS_MAX} items)."
        ),
    })

    # Value_Missing: 1 if items>0 and cart value missing
    val_missing_mask = (items > 0) & value.isna()
    n_val_missing = int(val_missing_mask.sum())
    df["Value_Missing"] = val_missing_mask.astype(int)

    log_entries.append({
        "Step": "6c_Value_Missing_Flag",
        "Description": "Value_Missing = 1 if Items_in_Cart > 0 and Total_Cart_Value is blank.",
        "Rows_Affected": n_val_missing,
        "Details": f"{n_val_missing} cart session(s) have items but no cart value (excluded from value calcs only).",
    })

    # ------------------------------------------------------------------
    # Step 7: Helper columns — Stage_Order, Is_Cart_Session, Is_Abandoned
    # ------------------------------------------------------------------
    df["Stage_Order"] = df["Drop_off_Stage"].map(FUNNEL_ORDER).astype(int)

    df["Is_Cart_Session"] = (df["Items_in_Cart"] > 0).astype(int)

    df["Is_Abandoned"] = (
        (df["Items_in_Cart"] > 0) & (df["Drop_off_Stage"] != "Success")
    ).astype(int)

    log_entries.append({
        "Step": "7_Helper_Columns",
        "Description": "Added Stage_Order, Is_Cart_Session, Is_Abandoned helper columns.",
        "Rows_Affected": len(df),
        "Details": (
            f"Stage_Order: 1..6 per funnel {FUNNEL_STAGES}; "
            f"Is_Cart_Session: {int((df['Items_in_Cart']>0).sum())} cart sessions; "
            f"Is_Abandoned: {int(df['Is_Abandoned'].sum())} abandoned cart sessions."
        ),
    })

    # ------------------------------------------------------------------
    # Step 8: Segment column (rule-based, PRD Section 2.4)
    # ------------------------------------------------------------------
    def assign_segment(row) -> str:
        items_val = row["Items_in_Cart"]
        stage = row["Drop_off_Stage"]
        value = row["Total_Cart_Value"]

        if items_val == 0:
            return "Browsers"
        if stage == "Success":
            return "Purchasers"
        # Abandoned cart session
        if pd.isna(value):
            return "Unknown-Value Abandoners"
        if value < SEGMENT_LOW_MAX:
            return "Low-Value Abandoners"
        if value < SEGMENT_MID_MAX:
            return "Mid-Value Abandoners"
        return "High-Value Abandoners"

    df["Segment"] = df.apply(assign_segment, axis=1)

    segment_counts = df["Segment"].value_counts().to_dict()
    log_entries.append({
        "Step": "8_Segmentation",
        "Description": "Assigned each session to one of the five PRD segments (plus Unknown-Value Abandoners for audit).",
        "Rows_Affected": len(df),
        "Details": f"Segment counts: {segment_counts}",
    })

    # ------------------------------------------------------------------
    # Final: record counts and save outputs
    # ------------------------------------------------------------------
    after_count = len(df)
    log_entries.append({
        "Step": "9_Record_Counts",
        "Description": "Recorded before/after cleaning row counts.",
        "Rows_Affected": before_count - after_count,
        "Details": f"Before: {before_count}; After: {after_count}; Removed: {before_count - after_count}.",
    })

    # Ensure output directories exist
    os.makedirs(os.path.dirname(PROCESSED_DATA_FILE), exist_ok=True)
    os.makedirs(os.path.dirname(CLEANING_LOG), exist_ok=True)

    # Save cleaned data
    df.to_csv(PROCESSED_DATA_FILE, index=False)

    # Save cleaning log
    log_df = pd.DataFrame(log_entries, columns=["Step", "Description", "Rows_Affected", "Details"])
    log_df.to_csv(CLEANING_LOG, index=False)

    # Print summary for the analyst
    print("=" * 60)
    print("CLEANING COMPLETE")
    print("=" * 60)
    print(f"Before cleaning: {before_count} rows")
    print(f"After cleaning:  {after_count} rows")
    print(f"Removed:         {before_count - after_count} rows (exact duplicates)")
    print(f"Cleaned data:    {PROCESSED_DATA_FILE}")
    print(f"Cleaning log:    {CLEANING_LOG}")
    print("=" * 60)

    return df


def main() -> None:
    """CLI entry point: run the full cleaning pipeline."""
    try:
        clean_data()
    except CleaningError as exc:
        print(f"CLEANING FAILED: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
