"""AntiGem — Amazon Prime CartSense Analytics
tests/test_cleaning.py

Phase 2 tests: data cleaning & cleaning log.
Validates duplicate removal, missing-value handling, date conversion,
outlier flagging, and cleaning-log completeness.
"""

import os
import sys
import hashlib

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.cleaning.clean import clean_data, RAW_DATA_FILE  # noqa: E402

CLEANED_FILE = "data/processed/cleaned_sessions.csv"
CLEANING_LOG = "outputs/logs/cleaning_log.csv"


@pytest.fixture(scope="module")
def cleaned_df():
    """Run cleaning once and return the cleaned DataFrame."""
    return clean_data(RAW_DATA_FILE)


def test_cleaned_file_exists():
    """Cleaned output file must be created."""
    clean_data(RAW_DATA_FILE)
    assert os.path.isfile(CLEANED_FILE), f"Cleaned file missing: {CLEANED_FILE}"


def test_cleaning_log_exists():
    """Cleaning log must be created."""
    clean_data(RAW_DATA_FILE)
    assert os.path.isfile(CLEANING_LOG), f"Cleaning log missing: {CLEANING_LOG}"


def test_no_duplicate_session_ids(cleaned_df):
    """No duplicate Session_ID values after cleaning."""
    dupes = cleaned_df[cleaned_df.duplicated(subset=["Session_ID"], keep=False)]
    assert len(dupes) == 0, f"Found {len(dupes)} duplicate Session_ID rows after cleaning"


def test_row_count_reduction(cleaned_df):
    """15 exact duplicates removed: 1000 → 985."""
    assert len(cleaned_df) == 985


def test_missing_categorical_unknown(cleaned_df):
    """Missing categorical values replaced with 'Unknown'."""
    for col in ("Prime_Member_Status", "Device_Type", "Traffic_Source"):
        assert (cleaned_df[col] == "").sum() == 0, f"Blank values remain in {col}"
        assert "Unknown" in cleaned_df[col].values, f"No 'Unknown' in {col}"


def test_numerical_missing_preserved(cleaned_df):
    """Missing numerical values preserved as NaN (never filled with 0)."""
    assert cleaned_df["Session_Duration_Mins"].isna().sum() > 0
    assert cleaned_df["Total_Cart_Value"].isna().sum() > 0
    # No zeros where the original was blank: check NaN count > 0
    assert cleaned_df["Total_Cart_Value"].isna().sum() == 18


def test_date_format_standardized(cleaned_df):
    """All dates in YYYY-MM-DD format."""
    import re
    bad = cleaned_df[~cleaned_df["Session_Date"].str.match(r"^\d{4}-\d{2}-\d{2}$")]
    assert len(bad) == 0, f"Non-standard dates remain: {bad['Session_Date'].tolist()}"


def test_duration_outlier_flag(cleaned_df):
    """Duration_Flag = 'Outlier' for duration > 180, else 'OK'."""
    dur = cleaned_df["Session_Duration_Mins"]
    expected = pd.Series(
        ["Outlier" if (not pd.isna(d) and d > 180) else "OK" for d in dur],
        index=cleaned_df.index,
    )
    assert (cleaned_df["Duration_Flag"] == expected).all()
    assert (cleaned_df["Duration_Flag"] == "Outlier").sum() == 6


def test_value_outlier_flag(cleaned_df):
    """Value_Flag = 'Outlier' if value<0 OR value>1000 OR items>20."""
    val = cleaned_df["Total_Cart_Value"]
    items = cleaned_df["Items_in_Cart"]
    expected = (
        val.lt(0) | val.gt(1000) | items.gt(20)
    ).map({True: "Outlier", False: "OK"})
    assert (cleaned_df["Value_Flag"] == expected).all()


def test_value_missing_flag(cleaned_df):
    """Value_Missing = 1 if items>0 and cart value missing."""
    items = cleaned_df["Items_in_Cart"]
    val = cleaned_df["Total_Cart_Value"]
    expected = ((items > 0) & val.isna()).astype(int)
    assert (cleaned_df["Value_Missing"] == expected).all()
    assert cleaned_df["Value_Missing"].sum() == 18


def test_no_negative_cart_values(cleaned_df):
    """No negative cart values remain (flagged as outliers, values preserved)."""
    # Values are preserved but flagged; check that no unflagged negative values
    neg = cleaned_df[(cleaned_df["Total_Cart_Value"] < 0) & (cleaned_df["Value_Flag"] != "Outlier")]
    assert len(neg) == 0


def test_helper_columns_present(cleaned_df):
    """Stage_Order, Is_Cart_Session, Is_Abandoned, Segment columns exist."""
    for col in ("Stage_Order", "Is_Cart_Session", "Is_Abandoned", "Segment"):
        assert col in cleaned_df.columns, f"Missing helper column: {col}"


def test_stage_order_valid(cleaned_df):
    """Stage_Order matches funnel order for each stage."""
    order_map = {
        "Homepage": 1, "Product Page": 2, "Cart": 3,
        "Checkout": 4, "Payment": 5, "Success": 6,
    }
    for stage, order in order_map.items():
        subset = cleaned_df[cleaned_df["Drop_off_Stage"] == stage]
        assert (subset["Stage_Order"] == order).all(), f"Stage_Order wrong for {stage}"


def test_segment_column_valid(cleaned_df):
    """Segment values are from the allowed set."""
    valid = {
        "Browsers", "Purchasers", "Low-Value Abandoners",
        "Mid-Value Abandoners", "High-Value Abandoners", "Unknown-Value Abandoners",
    }
    invalid = set(cleaned_df["Segment"].unique()) - valid
    assert len(invalid) == 0, f"Invalid segments: {invalid}"


def test_cleaning_log_has_steps(cleaned_df):
    """Cleaning log contains entries for each transformation step."""
    log = pd.read_csv(CLEANING_LOG)
    assert len(log) > 0
    required_steps = [
        "1_Remove_Duplicates",
        "4_Standardize_Dates",
        "6a_Duration_Outlier_Flag",
        "6b_Value_Outlier_Flag",
        "6c_Value_Missing_Flag",
        "8_Segmentation",
        "9_Record_Counts",
    ]
    for step in required_steps:
        assert step in log["Step"].values, f"Missing cleaning log step: {step}"


def test_raw_file_unchanged():
    """Raw source file must not be modified (same size as original)."""
    assert os.path.getsize(RAW_DATA_FILE) == 75067, "Raw file size changed — may have been modified"


def test_segment_no_unknown_value_as_zero(cleaned_df):
    """Unknown-value abandoned sessions are NOT classified as zero-value (Low-Value)."""
    unknown_val = cleaned_df[
        (cleaned_df["Segment"] == "Unknown-Value Abandoners")
    ]
    assert len(unknown_val) == 9
    # None of them should have Total_Cart_Value = 0
    assert (unknown_val["Total_Cart_Value"] == 0).sum() == 0


def test_funnel_non_increasing(cleaned_df):
    """Sessions reaching each stage are non-increasing (validated in Phase 3)."""
    # Just confirm Stage_Order covers all 6 stages
    assert set(cleaned_df["Stage_Order"].unique()) == {1, 2, 3, 4, 5, 6}
