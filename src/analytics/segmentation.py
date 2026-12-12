"""AntiGem — Amazon Prime CartSense Analytics
src/analytics/segmentation.py

Phase 4: Rule-based customer/session segmentation.

Implements the five PRD segments (Section 2.4) on the cleaned dataset:

    Browsers              : Items_in_Cart = 0
    Purchasers            : Drop_off_Stage = 'Success'
    Low-Value Abandoners  : abandoned cart, Total_Cart_Value < $50
    Mid-Value Abandoners  : abandoned cart, $50 <= Total_Cart_Value < $150
    High-Value Abandoners : abandoned cart, Total_Cart_Value >= $150

Sessions with missing cart value that are abandoned are placed in the audit
bucket 'Unknown-Value Abandoners' and are NOT classified as zero-value
abandoners (per PRD rule: do not classify unknown-value sessions as $0).

Provides, per segment:
    - Session count
    - Segment percentage (of all sessions)
    - Segment cart value (sum)
    - Valid average cart value (excludes outliers / missing / <= 0)
    - Segment abandonment metrics where applicable

Session-level segmentation is kept distinct from unique customer-level
reporting: a separate table aggregates sessions by User_ID so the analyst
can see how many sessions each customer contributed.
"""

from __future__ import annotations

import os
import sys
from typing import Dict

import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config.settings import (  # noqa: E402
    SEGMENT_LOW_MAX,
    SEGMENT_MID_MAX,
)

# Canonical segment order for reporting
SEGMENT_ORDER = [
    "Browsers",
    "Purchasers",
    "Low-Value Abandoners",
    "Mid-Value Abandoners",
    "High-Value Abandoners",
    "Unknown-Value Abandoners",  # audit bucket, not one of the five PRD segments
]


def _valid_value_mask(df: pd.DataFrame) -> pd.Series:
    """Rows with a valid cart value for averaging: Value_Flag == OK, notna, > 0."""
    return (
        (df["Value_Flag"] == "OK")
        & (df["Total_Cart_Value"].notna())
        & (df["Total_Cart_Value"] > 0)
    )


def segment_sessions(df: pd.DataFrame) -> pd.DataFrame:
    """Return a per-segment summary DataFrame with all required metrics.

    Columns:
        segment, sessions, pct_of_sessions, total_cart_value,
        valid_avg_cart_value, abandoned_count, abandonment_rate_within_segment
    """
    total_sessions = int(len(df))
    rows = []

    for segment in SEGMENT_ORDER:
        sub = df[df["Segment"] == segment]
        n = int(len(sub))
        pct = n / total_sessions if total_sessions else 0.0

        # Total cart value of the segment (using available values; NaN → 0 for sum)
        total_cart_value = float(sub["Total_Cart_Value"].fillna(0).sum())

        # Valid average cart value (excludes outliers, missing, <= 0)
        valid_sub = sub[_valid_value_mask(sub)]
        valid_n = int(len(valid_sub))
        valid_avg = float(valid_sub["Total_Cart_Value"].mean()) if valid_n else 0.0

        # Abandonment metrics where applicable
        # For Browsers and Purchasers, abandonment is conceptually N/A
        if segment in ("Browsers", "Purchasers"):
            abandoned_count = 0
            abandonment_rate = None
        else:
            abandoned_count = int(sub["Is_Abandoned"].sum())
            abandonment_rate = abandoned_count / n if n else 0.0

        rows.append({
            "Segment": segment,
            "Sessions": n,
            "Pct_of_Sessions": round(pct * 100, 2),
            "Total_Cart_Value": round(total_cart_value, 2),
            "Valid_Avg_Cart_Value": round(valid_avg, 2),
            "Valid_Session_Count": valid_n,
            "Abandoned_Count": abandoned_count,
            "Abandonment_Rate_Within_Segment": (
                round(abandonment_rate * 100, 2) if abandonment_rate is not None else None
            ),
        })

    seg_df = pd.DataFrame(rows)

    # Add an ALL row for reference
    all_valid = df[_valid_value_mask(df)]
    all_row = {
        "Segment": "ALL SESSIONS",
        "Sessions": total_sessions,
        "Pct_of_Sessions": 100.0,
        "Total_Cart_Value": round(float(df["Total_Cart_Value"].fillna(0).sum()), 2),
        "Valid_Avg_Cart_Value": round(float(all_valid["Total_Cart_Value"].mean()), 2)
        if len(all_valid) else 0.0,
        "Valid_Session_Count": int(len(all_valid)),
        "Abandoned_Count": int(df["Is_Abandoned"].sum()),
        "Abandonment_Rate_Within_Segment": round(
            int(df["Is_Abandoned"].sum()) / int((df["Is_Cart_Session"] == 1).sum()) * 100, 2
        ),
    }
    seg_df = pd.concat([seg_df, pd.DataFrame([all_row])], ignore_index=True)

    return seg_df


def customer_level_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate sessions to unique customers (User_ID).

    Distinct from session-level segmentation because one user can have
    multiple sessions. Shows:
        - sessions per customer
        - total cart value per customer
        - whether the customer has at least one purchase
    """
    agg = (
        df.groupby("User_ID")
        .agg(
            customer_sessions=("Session_ID", "count"),
            total_cart_value=("Total_Cart_Value", lambda s: float(s.fillna(0).sum())),
            has_purchase=("Drop_off_Stage", lambda s: int((s == "Success").sum() > 0)),
            has_abandoned_cart=("Is_Abandoned", "sum"),
            prime_status=("Prime_Member_Status", "first"),
        )
        .reset_index()
    )
    agg["total_cart_value"] = agg["total_cart_value"].round(2)
    return agg


def prime_device_segment_cross(df: pd.DataFrame) -> dict:
    """Cross-tabulations useful for recommendations:
       - segment × Prime status
       - segment × Device_Type
    """
    return {
        "segment_by_prime": pd.crosstab(df["Segment"], df["Prime_Member_Status"]),
        "segment_by_device": pd.crosstab(df["Segment"], df["Device_Type"]),
    }


def print_segment_report(seg_df: pd.DataFrame) -> None:
    """Human-readable segment report."""
    print("=" * 78)
    print("CUSTOMER / SESSION SEGMENTATION REPORT")
    print("=" * 78)
    print(seg_df.to_string(index=False))
    print("\nNotes:")
    print("  * Sessions = session-level count (one row per session in cleaned data).")
    print("  * Pct_of_Sessions = share of all 985 cleaned sessions.")
    print("  * Valid_Avg_Cart_Value excludes Value_Flag='Outlier', missing, and <=0.")
    print("  * Unknown-Value Abandoners is an audit bucket (missing cart value) — "
          "NOT counted as a $0 Low-Value abandoner.")
    print("=" * 78)


def main() -> None:
    """CLI entry point: load cleaned data, segment, print report."""
    from src.cleaning.clean import PROCESSED_DATA_FILE  # noqa: E402

    if not os.path.isfile(PROCESSED_DATA_FILE):
        from src.cleaning.clean import clean_data  # noqa: E402
        clean_data()

    df = pd.read_csv(PROCESSED_DATA_FILE)

    seg_df = segment_sessions(df)
    print_segment_report(seg_df)

    # Customer-level summary (distinct from session-level)
    cust = customer_level_summary(df)
    print("\n--- CUSTOMER-LEVEL SUMMARY (unique users) ---")
    print(f"Unique customers: {len(cust)}")
    print(f"Customers with >= 1 purchase: {int(cust['has_purchase'].sum())}")
    print(f"Customers with >= 1 abandoned cart: {int(cust['has_abandoned_cart'].sum())}")
    print(cust.head(10).to_string(index=False))

    # Cross-tabs
    cross = prime_device_segment_cross(df)
    print("\n--- Segment × Prime Status ---")
    print(cross["segment_by_prime"].to_string())
    print("\n--- Segment × Device Type ---")
    print(cross["segment_by_device"].to_string())


if __name__ == "__main__":
    main()
