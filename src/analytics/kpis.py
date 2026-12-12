"""AntiGem — Amazon Prime CartSense Analytics
src/analytics/kpis.py

Phase 3: KPI calculation engine.

Computes all eight PRD KPIs from the cleaned dataset
(data/processed/cleaned_sessions.csv) and builds the funnel dataset.

Design principles (PRD Section 8):
- Denominator and exclusions documented for every KPI.
- Percentages rounded ONLY for presentation; full precision preserved internally.
- Consistent filters across Python, SQL and Excel.
- Outliers are flagged, never silently deleted (use Value_Flag / Duration_Flag).
- Missing numerical values never treated as zero.

All functions return a dict with:
    value            : full-precision float (for storage / reconciliation)
    value_rounded    : presentation-rounded float (2 decimals for pct, 2 for USD)
    numerator        : float
    denominator      : float
    definition       : plain-English formula
    exclusions       : what was excluded and why
"""

from __future__ import annotations

import os
import sys
from typing import Dict, Tuple

import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config.settings import (  # noqa: E402
    FUNNEL_STAGES,
    FUNNEL_ORDER,
)

# ---------------------------------------------------------------------------
# Presentation rounding
# ---------------------------------------------------------------------------
def _pct(value: float) -> float:
    """Round a percentage for presentation only (2 decimals)."""
    return round(value * 100, 2)


def _usd(value: float) -> float:
    """Round a USD amount for presentation only (2 decimals)."""
    return round(value, 2)


# ---------------------------------------------------------------------------
# Filter helpers (shared across all KPIs — guarantees consistent denominators)
# ---------------------------------------------------------------------------
def _all_sessions(df: pd.DataFrame) -> pd.DataFrame:
    """All sessions (denominator for overall conversion rate)."""
    return df


def _cart_sessions(df: pd.DataFrame) -> pd.DataFrame:
    """Cart sessions: Items_in_Cart > 0 (denominator for abandonment rates)."""
    return df[df["Is_Cart_Session"] == 1].copy()


def _abandoned_carts(df: pd.DataFrame) -> pd.DataFrame:
    """Abandoned cart sessions: cart session and Drop_off_Stage <> Success."""
    return df[(df["Is_Cart_Session"] == 1) & (df["Is_Abandoned"] == 1)].copy()


def _valid_value_abandoned(df: pd.DataFrame) -> pd.DataFrame:
    """Abandoned carts with valid cart value for revenue/average calculations.

    Excludes:
      - Value_Flag == 'Outlier' (negative, > $1000, or > 20 items)
      - Total_Cart_Value missing (Value_Missing == 1)
      - Total_Cart_Value <= 0
    """
    return df[
        (df["Is_Cart_Session"] == 1)
        & (df["Is_Abandoned"] == 1)
        & (df["Value_Flag"] == "OK")
        & (df["Total_Cart_Value"].notna())
        & (df["Total_Cart_Value"] > 0)
    ].copy()


# ---------------------------------------------------------------------------
# KPI 1: Overall Conversion Rate
# ---------------------------------------------------------------------------
def compute_overall_conversion_rate(df: pd.DataFrame) -> dict:
    """Overall Conversion Rate = Success sessions / all sessions.

    Denominator: ALL sessions (including browsers with empty carts).
    Numerator: sessions with Drop_off_Stage == 'Success'.
    """
    d = _all_sessions(df)
    numerator = int((d["Drop_off_Stage"] == "Success").sum())
    denominator = int(len(d))
    value = numerator / denominator if denominator else 0.0
    return {
        "KPI": "Overall Conversion Rate",
        "value": value,
        "value_rounded": _pct(value),
        "numerator": numerator,
        "denominator": denominator,
        "definition": "Sessions ending at Success ÷ all sessions",
        "exclusions": "None — all sessions included.",
        "unit": "percent",
    }


# ---------------------------------------------------------------------------
# KPI 2: Cart Abandonment Rate
# ---------------------------------------------------------------------------
def compute_cart_abandonment_rate(df: pd.DataFrame) -> dict:
    """Cart Abandonment Rate = abandoned cart sessions / cart sessions.

    Denominator: CART sessions only (Items_in_Cart > 0).
    Numerator: cart sessions with Drop_off_Stage <> 'Success'.
    Excludes: browser sessions (Items_in_Cart == 0) — they never had a cart.
    """
    d = _cart_sessions(df)
    numerator = int(d["Is_Abandoned"].sum())
    denominator = int(len(d))
    value = numerator / denominator if denominator else 0.0
    return {
        "KPI": "Cart Abandonment Rate",
        "value": value,
        "value_rounded": _pct(value),
        "numerator": numerator,
        "denominator": denominator,
        "definition": "Abandoned cart sessions ÷ cart sessions (Items_in_Cart > 0)",
        "exclusions": "Browser sessions (Items_in_Cart == 0) excluded from denominator.",
        "unit": "percent",
    }


# ---------------------------------------------------------------------------
# KPI 3: Funnel Drop-off Rate per Stage (plus full funnel dataset)
# ---------------------------------------------------------------------------
def compute_funnel(df: pd.DataFrame) -> dict:
    """Build the ordered funnel dataset.

    Sessions_Reached(stage N) = sessions whose Drop_off_Stage is stage N or any
                                later stage in the funnel order.
    Sessions_Dropped(stage N) = sessions whose Drop_off_Stage == stage N.
    Stage_Dropoff_Rate = Sessions_Dropped / Sessions_Reached.
    Stage_Conversion_Rate = (Sessions_Reached - Sessions_Dropped) / Sessions_Reached.

    Validates that Sessions_Reached is non-increasing across stages.
    """
    stage_counts = (
        df.groupby("Drop_off_Stage").size().rename("sessions_ended")
    )
    rows = []
    total = len(df)

    for stage in FUNNEL_STAGES:
        stage_order = FUNNEL_ORDER[stage]
        # Sessions that reached this stage = ended at this stage or any later stage
        reached_mask = df["Stage_Order"] >= stage_order
        sessions_reached = int(reached_mask.sum())
        sessions_dropped = int(stage_counts.get(stage, 0))
        dropoff_rate = sessions_dropped / sessions_reached if sessions_reached else 0.0
        conversion_rate = (
            (sessions_reached - sessions_dropped) / sessions_reached
            if sessions_reached else 0.0
        )
        rows.append({
            "Stage_Order": stage_order,
            "Stage_Name": stage,
            "Sessions_Reached": sessions_reached,
            "Sessions_Dropped": sessions_dropped,
            "Stage_Dropoff_Rate": dropoff_rate,
            "Stage_Dropoff_Rate_rounded": _pct(dropoff_rate),
            "Stage_Conversion_Rate": conversion_rate,
            "Stage_Conversion_Rate_rounded": _pct(conversion_rate),
        })

    funnel_df = pd.DataFrame(rows)

    # Validation: reached-session counts must be non-increasing
    reached = funnel_df["Sessions_Reached"].tolist()
    non_increasing = all(
        reached[i] >= reached[i + 1] for i in range(len(reached) - 1)
    )

    # Per-stage drop-off KPI dict (first stage = overall funnel entry)
    return {
        "KPI": "Funnel Drop-off Rate per Stage",
        "funnel": funnel_df,
        "non_increasing": non_increasing,
        "definition": (
            "Sessions ending at each stage ÷ sessions that reached that stage "
            "(ordered funnel logic, not alphabetical)."
        ),
        "exclusions": "None — every session is counted at the stage it reached.",
        "unit": "percent",
    }


# ---------------------------------------------------------------------------
# KPI 4: Checkout and Payment Abandonment
# ---------------------------------------------------------------------------
def compute_checkout_payment_abandonment(df: pd.DataFrame) -> dict:
    """Checkout & Payment Abandonment = sessions ending at Checkout or Payment
    ÷ sessions reaching Checkout.

    Denominator: sessions with Stage_Order >= 4 (reached Checkout or later).
    Numerator: sessions with Drop_off_Stage in {Checkout, Payment}.
    """
    reached_checkout = df["Stage_Order"] >= FUNNEL_ORDER["Checkout"]
    denominator = int(reached_checkout.sum())
    numerator = int(
        df[reached_checkout]["Drop_off_Stage"].isin(["Checkout", "Payment"]).sum()
    )
    value = numerator / denominator if denominator else 0.0
    return {
        "KPI": "Checkout & Payment Abandonment",
        "value": value,
        "value_rounded": _pct(value),
        "numerator": numerator,
        "denominator": denominator,
        "definition": (
            "Sessions ending at Checkout or Payment ÷ sessions reaching Checkout"
        ),
        "exclusions": "Sessions that dropped before Checkout are excluded.",
        "unit": "percent",
    }


# ---------------------------------------------------------------------------
# KPI 5: Average Abandoned Cart Value
# ---------------------------------------------------------------------------
def compute_average_abandoned_cart_value(df: pd.DataFrame) -> dict:
    """Average Abandoned Cart Value = mean Total_Cart_Value for abandoned carts.

    Denominator: abandoned cart sessions with valid cart value
                 (Value_Flag == 'OK', value > 0, not missing).
    Outliers and missing values are excluded (flagged, not deleted).
    """
    d = _valid_value_abandoned(df)
    denominator = int(len(d))
    numerator = float(d["Total_Cart_Value"].sum()) if denominator else 0.0
    value = numerator / denominator if denominator else 0.0
    return {
        "KPI": "Average Abandoned Cart Value",
        "value": value,
        "value_rounded": _usd(value),
        "numerator": numerator,
        "denominator": denominator,
        "definition": (
            "Average Total_Cart_Value for abandoned cart sessions with valid values"
        ),
        "exclusions": (
            "Value_Flag == 'Outlier' (negative, > $1000, > 20 items), "
            "missing cart values (Value_Missing == 1), and value <= 0 excluded."
        ),
        "unit": "USD",
    }


# ---------------------------------------------------------------------------
# KPI 6: Revenue at Risk
# ---------------------------------------------------------------------------
def compute_revenue_at_risk(df: pd.DataFrame) -> dict:
    """Revenue at Risk = sum of Total_Cart_Value for abandoned carts.

    Denominator/filter: abandoned cart sessions with valid cart value
                        (Value_Flag == 'OK', value > 0, not missing).
    """
    d = _valid_value_abandoned(df)
    denominator = int(len(d))
    value = float(d["Total_Cart_Value"].sum()) if denominator else 0.0
    return {
        "KPI": "Revenue at Risk",
        "value": value,
        "value_rounded": _usd(value),
        "numerator": value,
        "denominator": denominator,
        "definition": "Sum of Total_Cart_Value for abandoned cart sessions",
        "exclusions": (
            "Value_Flag == 'Outlier', missing cart values, and value <= 0 excluded."
        ),
        "unit": "USD",
    }


# ---------------------------------------------------------------------------
# KPI 7: Prime vs Non-Prime Abandonment Gap
# ---------------------------------------------------------------------------
def compute_prime_non_prime_gap(df: pd.DataFrame) -> dict:
    """Prime vs Non-Prime Abandonment Gap = Non-Prime rate − Prime rate.

    Each rate computed within its own Prime group, denominator = cart sessions
    in that group (Items_in_Cart > 0).
    """
    d = _cart_sessions(df)
    results = {}
    for status in ("Prime", "Non-Prime"):
        group = d[d["Prime_Member_Status"] == status]
        g_den = int(len(group))
        g_num = int(group["Is_Abandoned"].sum())
        g_rate = g_num / g_den if g_den else 0.0
        results[status] = {
            "rate": g_rate,
            "rate_rounded": _pct(g_rate),
            "numerator": g_num,
            "denominator": g_den,
        }

    prime_rate = results["Prime"]["rate"]
    non_prime_rate = results["Non-Prime"]["rate"]
    gap = non_prime_rate - prime_rate

    return {
        "KPI": "Prime vs Non-Prime Abandonment Gap",
        "value": gap,
        "value_rounded": _pct(gap),
        "numerator": None,
        "denominator": None,
        "definition": "Non-Prime abandonment rate − Prime abandonment rate",
        "exclusions": "Browser sessions excluded from each group's denominator.",
        "unit": "percentage points",
        "detail": results,
    }


# ---------------------------------------------------------------------------
# KPI 8: Average Session Duration by Outcome
# ---------------------------------------------------------------------------
def compute_average_session_duration_by_outcome(df: pd.DataFrame) -> dict:
    """Average Session Duration by Outcome: Success vs abandoned.

    Excludes sessions with missing Session_Duration_Mins (preserved as NaN).
    Duration outliers are flagged but NOT excluded here per PRD rule
    (Excel rule says exclude flagged rows from duration averages; we report
    both raw and outlier-excluded for transparency).
    """
    def avg_duration(mask) -> Tuple[float, int]:
        sub = df[mask]
        valid = sub["Session_Duration_Mins"].dropna()
        n = int(len(valid))
        return (float(valid.mean()) if n else 0.0, n)

    # Success sessions
    success_mask = df["Drop_off_Stage"] == "Success"
    success_avg, success_n = avg_duration(success_mask)

    # Abandoned sessions (cart sessions that didn't convert)
    abandoned_mask = df["Is_Abandoned"] == 1
    abandoned_avg, abandoned_n = avg_duration(abandoned_mask)

    # Outlier-excluded averages (Duration_Flag == 'OK')
    success_ok_mask = success_mask & (df["Duration_Flag"] == "OK")
    abandoned_ok_mask = abandoned_mask & (df["Duration_Flag"] == "OK")
    success_avg_ok, success_n_ok = avg_duration(success_ok_mask)
    abandoned_avg_ok, abandoned_n_ok = avg_duration(abandoned_ok_mask)

    return {
        "KPI": "Average Session Duration by Outcome",
        "value": success_avg,  # primary: success-session duration
        "value_rounded": round(success_avg, 2),
        "numerator": success_avg,
        "denominator": success_n,
        "definition": (
            "Average Session_Duration_Mins for Success sessions vs abandoned sessions"
        ),
        "exclusions": "Sessions with missing duration excluded from averages.",
        "unit": "minutes",
        "detail": {
            "Success": {
                "avg_minutes": success_avg,
                "avg_minutes_rounded": round(success_avg, 2),
                "count": success_n,
                "avg_minutes_excl_outliers": success_avg_ok,
                "count_excl_outliers": success_n_ok,
            },
            "Abandoned": {
                "avg_minutes": abandoned_avg,
                "avg_minutes_rounded": round(abandoned_avg, 2),
                "count": abandoned_n,
                "avg_minutes_excl_outliers": abandoned_avg_ok,
                "count_excl_outliers": abandoned_n_ok,
            },
        },
    }


# ---------------------------------------------------------------------------
# All KPIs at once (for reporting / reconciliation)
# ---------------------------------------------------------------------------
def compute_all_kpis(df: pd.DataFrame) -> Dict[str, dict]:
    """Compute all eight KPIs and return them keyed by KPI name.

    KPI 3 (Funnel) is included as a special entry whose 'funnel' field holds
    the full funnel DataFrame.
    """
    return {
        "Overall Conversion Rate": compute_overall_conversion_rate(df),
        "Cart Abandonment Rate": compute_cart_abandonment_rate(df),
        "Funnel Drop-off Rate per Stage": compute_funnel(df),
        "Checkout & Payment Abandonment": compute_checkout_payment_abandonment(df),
        "Average Abandoned Cart Value": compute_average_abandoned_cart_value(df),
        "Revenue at Risk": compute_revenue_at_risk(df),
        "Prime vs Non-Prime Abandonment Gap": compute_prime_non_prime_gap(df),
        "Average Session Duration by Outcome": compute_average_session_duration_by_outcome(df),
    }


def compute_funnel_kpi(df: pd.DataFrame) -> dict:
    """Convenience: funnel KPI (KPI 3) as a standalone call."""
    return compute_funnel(df)


def print_kpi_report(kpis: Dict[str, dict]) -> None:
    """Print a human-readable KPI report (full precision + presentation)."""
    print("=" * 70)
    print("KPI CALCULATION RESULTS (full precision + presentation rounding)")
    print("=" * 70)
    for name, k in kpis.items():
        print(f"\n{name}")
        print(f"  Definition: {k['definition']}")
        print(f"  Unit:       {k['unit']}")
        if name == "Funnel Drop-off Rate per Stage":
            print(f"  Funnel stages: {len(k['funnel'])}")
            print(f"  Non-increasing reached counts: {k['non_increasing']}")
            print(f"  Exclusions:  {k['exclusions']}")
            continue
        print(f"  Value (full precision): {k['value']}")
        print(f"  Value (presentation):   {k['value_rounded']}")
        if k["numerator"] is not None:
            print(f"  Numerator:   {k['numerator']}")
            print(f"  Denominator: {k['denominator']}")
        print(f"  Exclusions:  {k['exclusions']}")
        if "detail" in k:
            print(f"  Detail:      {k['detail']}")
    print("\n" + "=" * 70)


def main() -> None:
    """CLI entry point: load cleaned data, compute all KPIs, print report."""
    from src.cleaning.clean import clean_data, PROCESSED_DATA_FILE  # noqa: E402

    # Ensure cleaned data exists
    if not os.path.isfile(PROCESSED_DATA_FILE):
        clean_data()

    df = pd.read_csv(PROCESSED_DATA_FILE)

    # Funnel (KPI 3)
    funnel_result = compute_funnel(df)
    print("\n--- FUNNEL DATASET ---")
    print(funnel_result["funnel"].to_string(index=False))
    print(f"Funnel reached counts non-increasing: {funnel_result['non_increasing']}")

    # All KPIs
    kpis = compute_all_kpis(df)
    print_kpi_report(kpis)


if __name__ == "__main__":
    main()
