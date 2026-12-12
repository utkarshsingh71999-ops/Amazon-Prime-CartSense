"""AntiGem — Amazon Prime CartSense Analytics
tests/test_segmentation.py

Phase 4 tests: rule-based customer/session segmentation.
Validates the five PRD segments plus the Unknown-Value audit bucket,
segment metrics, customer-level distinctness, and boundary values.
"""

import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.analytics.segmentation import (  # noqa: E402
    segment_sessions,
    customer_level_summary,
    prime_device_segment_cross,
    SEGMENT_ORDER,
)
from config.settings import PROCESSED_DATA_FILE  # noqa: E402


@pytest.fixture(scope="module")
def df():
    return pd.read_csv(PROCESSED_DATA_FILE)


@pytest.fixture(scope="module")
def seg_df(df):
    return segment_sessions(df)


# ---------------------------------------------------------------------------
# Segment definitions (PRD Section 2.4)
# ---------------------------------------------------------------------------
def test_five_prd_segments_present(seg_df):
    """Exactly the five PRD segments plus the Unknown-Value audit bucket."""
    names = set(seg_df["Segment"]) - {"ALL SESSIONS"}
    expected = set(SEGMENT_ORDER)
    assert names == expected


def test_browsers_have_zero_items(df, seg_df):
    """Browsers = Items_in_Cart == 0."""
    browsers = df[df["Items_in_Cart"] == 0]
    seg = seg_df[seg_df["Segment"] == "Browsers"].iloc[0]
    assert seg["Sessions"] == len(browsers)


def test_purchasers_have_success_stage(df, seg_df):
    """Purchasers = Drop_off_Stage == Success."""
    purch = df[df["Drop_off_Stage"] == "Success"]
    seg = seg_df[seg_df["Segment"] == "Purchasers"].iloc[0]
    assert seg["Sessions"] == len(purch)


def test_low_value_below_50(df, seg_df):
    """Low-Value = abandoned cart, value < $50."""
    low = df[
        (df["Items_in_Cart"] > 0)
        & (df["Drop_off_Stage"] != "Success")
        & (df["Total_Cart_Value"].notna())
        & (df["Total_Cart_Value"] < 50)
    ]
    seg = seg_df[seg_df["Segment"] == "Low-Value Abandoners"].iloc[0]
    assert seg["Sessions"] == len(low)


def test_mid_value_50_to_149_99(df, seg_df):
    """Mid-Value = abandoned cart, $50 <= value < $150."""
    mid = df[
        (df["Items_in_Cart"] > 0)
        & (df["Drop_off_Stage"] != "Success")
        & (df["Total_Cart_Value"].notna())
        & (df["Total_Cart_Value"] >= 50)
        & (df["Total_Cart_Value"] < 150)
    ]
    seg = seg_df[seg_df["Segment"] == "Mid-Value Abandoners"].iloc[0]
    assert seg["Sessions"] == len(mid)


def test_high_value_150_plus(df, seg_df):
    """High-Value = abandoned cart, value >= $150."""
    high = df[
        (df["Items_in_Cart"] > 0)
        & (df["Drop_off_Stage"] != "Success")
        & (df["Total_Cart_Value"].notna())
        & (df["Total_Cart_Value"] >= 150)
    ]
    seg = seg_df[seg_df["Segment"] == "High-Value Abandoners"].iloc[0]
    assert seg["Sessions"] == len(high)


# ---------------------------------------------------------------------------
# Unknown-value handling (must NOT be zero-value)
# ---------------------------------------------------------------------------
def test_unknown_value_not_classified_as_low_value(df, seg_df):
    """Unknown-value abandoned sessions are in their own bucket, not Low-Value."""
    unknown = df[
        (df["Items_in_Cart"] > 0)
        & (df["Drop_off_Stage"] != "Success")
        & (df["Total_Cart_Value"].isna())
    ]
    seg = seg_df[seg_df["Segment"] == "Unknown-Value Abandoners"].iloc[0]
    assert seg["Sessions"] == len(unknown)
    # None of them have Total_Cart_Value == 0
    assert (unknown["Total_Cart_Value"] == 0).sum() == 0


def test_segment_sessions_sum_to_total(seg_df):
    """All segment session counts sum to total sessions (985)."""
    total = seg_df[seg_df["Segment"] != "ALL SESSIONS"]["Sessions"].sum()
    assert total == 985


# ---------------------------------------------------------------------------
# Segment metrics
# ---------------------------------------------------------------------------
def test_percentages_sum_to_100(seg_df):
    """Segment percentages sum to ~100%."""
    pct = seg_df[seg_df["Segment"] != "ALL SESSIONS"]["Pct_of_Sessions"].sum()
    assert abs(pct - 100.0) < 0.05


def test_abandonment_rate_within_abandoner_segments_is_100(seg_df):
    """Abandoner segments have 100% abandonment rate within segment."""
    for seg_name in (
        "Low-Value Abandoners",
        "Mid-Value Abandoners",
        "High-Value Abandoners",
        "Unknown-Value Abandoners",
    ):
        rate = seg_df[seg_df["Segment"] == seg_name][
            "Abandonment_Rate_Within_Segment"
        ].iloc[0]
        assert rate == 100.0


def test_browsers_and_purchasers_abandonment_rate_na(seg_df):
    """Browsers and Purchasers have no abandonment rate (not cart sessions)."""
    for seg_name in ("Browsers", "Purchasers"):
        rate = seg_df[seg_df["Segment"] == seg_name][
            "Abandonment_Rate_Within_Segment"
        ].iloc[0]
        assert pd.isna(rate)


# ---------------------------------------------------------------------------
# Customer-level distinctness
# ---------------------------------------------------------------------------
def test_customer_level_distinct_from_session_level(df):
    """Customer-level summary has fewer rows than sessions (users have multiple sessions)."""
    cust = customer_level_summary(df)
    assert len(cust) < len(df)
    assert len(cust) == df["User_ID"].nunique()


def test_customer_agg_has_required_columns(df):
    """Customer-level summary includes session count, cart value, purchase flag."""
    cust = customer_level_summary(df)
    for col in ("customer_sessions", "total_cart_value", "has_purchase", "prime_status"):
        assert col in cust.columns, f"Missing customer-level column: {col}"


# ---------------------------------------------------------------------------
# Cross-tabs
# ---------------------------------------------------------------------------
def test_cross_tabs_returned(df):
    cross = prime_device_segment_cross(df)
    assert "segment_by_prime" in cross
    assert "segment_by_device" in cross
