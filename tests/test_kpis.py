"""AntiGem — Amazon Prime CartSense Analytics
tests/test_kpis.py

Phase 3 tests: KPI calculation engine.
Validates all eight KPIs, funnel ordering, and denominator consistency.
"""

import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.analytics.kpis import (  # noqa: E402
    compute_overall_conversion_rate,
    compute_cart_abandonment_rate,
    compute_funnel,
    compute_checkout_payment_abandonment,
    compute_average_abandoned_cart_value,
    compute_revenue_at_risk,
    compute_prime_non_prime_gap,
    compute_average_session_duration_by_outcome,
    compute_all_kpis,
)
from config.settings import PROCESSED_DATA_FILE  # noqa: E402


@pytest.fixture(scope="module")
def df():
    """Load cleaned data."""
    return pd.read_csv(PROCESSED_DATA_FILE)


# ---------------------------------------------------------------------------
# KPI 1: Overall Conversion Rate
# ---------------------------------------------------------------------------
def test_overall_conversion_rate(df):
    """Success sessions / all sessions."""
    k = compute_overall_conversion_rate(df)
    assert k["denominator"] == len(df)
    assert k["numerator"] == int((df["Drop_off_Stage"] == "Success").sum())
    expected = k["numerator"] / k["denominator"]
    assert abs(k["value"] - expected) < 1e-12
    assert k["unit"] == "percent"


# ---------------------------------------------------------------------------
# KPI 2: Cart Abandonment Rate
# ---------------------------------------------------------------------------
def test_cart_abandonment_rate_denominator_is_cart_sessions(df):
    """Denominator = cart sessions only (Items_in_Cart > 0), not all sessions."""
    k = compute_cart_abandonment_rate(df)
    cart_sessions = int((df["Is_Cart_Session"] == 1).sum())
    assert k["denominator"] == cart_sessions
    assert k["denominator"] < len(df)  # browsers excluded


def test_cart_abandonment_rate_value(df):
    """Abandoned cart sessions ÷ cart sessions."""
    k = compute_cart_abandonment_rate(df)
    cart = df[df["Is_Cart_Session"] == 1]
    num = int(cart["Is_Abandoned"].sum())
    den = int(len(cart))
    assert k["numerator"] == num
    assert k["denominator"] == den
    assert abs(k["value"] - num / den) < 1e-12


# ---------------------------------------------------------------------------
# KPI 3: Funnel
# ---------------------------------------------------------------------------
def test_funnel_has_six_stages_in_order(df):
    """Funnel must have all 6 stages in the correct order."""
    f = compute_funnel(df)
    funnel = f["funnel"]
    assert list(funnel["Stage_Order"]) == [1, 2, 3, 4, 5, 6]
    assert list(funnel["Stage_Name"]) == [
        "Homepage", "Product Page", "Cart", "Checkout", "Payment", "Success",
    ]


def test_funnel_reached_non_increasing(df):
    """Sessions_Reached must be non-increasing across stages."""
    f = compute_funnel(df)
    assert f["non_increasing"] is True
    reached = f["funnel"]["Sessions_Reached"].tolist()
    for i in range(len(reached) - 1):
        assert reached[i] >= reached[i + 1]


def test_funnel_dropped_equals_ended_at_stage(df):
    """Sessions_Dropped at each stage = sessions whose Drop_off_Stage = that stage."""
    f = compute_funnel(df)["funnel"]
    ended = df.groupby("Drop_off_Stage").size()
    for _, row in f.iterrows():
        stage = row["Stage_Name"]
        expected = int(ended.get(stage, 0))
        assert row["Sessions_Dropped"] == expected


def test_funnel_dropoff_rate_formula(df):
    """Stage_Dropoff_Rate = Sessions_Dropped / Sessions_Reached."""
    f = compute_funnel(df)["funnel"]
    for _, row in f.iterrows():
        reached = row["Sessions_Reached"]
        dropped = row["Sessions_Dropped"]
        expected = dropped / reached if reached else 0.0
        assert abs(row["Stage_Dropoff_Rate"] - expected) < 1e-12


# ---------------------------------------------------------------------------
# KPI 4: Checkout & Payment Abandonment
# ---------------------------------------------------------------------------
def test_checkout_payment_abandonment(df):
    """Ended at Checkout or Payment ÷ reached Checkout."""
    k = compute_checkout_payment_abandonment(df)
    reached = df["Stage_Order"] >= 4  # Checkout is stage 4
    den = int(reached.sum())
    num = int(df[reached]["Drop_off_Stage"].isin(["Checkout", "Payment"]).sum())
    assert k["denominator"] == den
    assert k["numerator"] == num
    assert abs(k["value"] - num / den) < 1e-12


# ---------------------------------------------------------------------------
# KPI 5: Average Abandoned Cart Value
# ---------------------------------------------------------------------------
def test_avg_abandoned_cart_value_excludes_outliers(df):
    """Outliers (Value_Flag='Outlier'), missing, and <=0 excluded."""
    k = compute_average_abandoned_cart_value(df)
    valid = df[
        (df["Is_Cart_Session"] == 1)
        & (df["Is_Abandoned"] == 1)
        & (df["Value_Flag"] == "OK")
        & (df["Total_Cart_Value"].notna())
        & (df["Total_Cart_Value"] > 0)
    ]
    den = int(len(valid))
    num = float(valid["Total_Cart_Value"].sum())
    assert k["denominator"] == den
    assert abs(k["numerator"] - num) < 1e-6
    assert abs(k["value"] - num / den) < 1e-9


# ---------------------------------------------------------------------------
# KPI 6: Revenue at Risk
# ---------------------------------------------------------------------------
def test_revenue_at_risk(df):
    """Sum of Total_Cart_Value for abandoned carts with valid values."""
    k = compute_revenue_at_risk(df)
    valid = df[
        (df["Is_Cart_Session"] == 1)
        & (df["Is_Abandoned"] == 1)
        & (df["Value_Flag"] == "OK")
        & (df["Total_Cart_Value"].notna())
        & (df["Total_Cart_Value"] > 0)
    ]
    expected = float(valid["Total_Cart_Value"].sum())
    assert abs(k["value"] - expected) < 1e-6


# ---------------------------------------------------------------------------
# KPI 7: Prime vs Non-Prime Gap
# ---------------------------------------------------------------------------
def test_prime_non_prime_gap(df):
    """Gap = Non-Prime rate − Prime rate, each within its own cart-session group."""
    k = compute_prime_non_prime_gap(df)
    cart = df[df["Is_Cart_Session"] == 1]
    for status in ("Prime", "Non-Prime"):
        group = cart[cart["Prime_Member_Status"] == status]
        den = int(len(group))
        num = int(group["Is_Abandoned"].sum())
        assert k["detail"][status]["denominator"] == den
        assert k["detail"][status]["numerator"] == num
        expected_rate = num / den if den else 0.0
        assert abs(k["detail"][status]["rate"] - expected_rate) < 1e-12
    expected_gap = (
        k["detail"]["Non-Prime"]["rate"] - k["detail"]["Prime"]["rate"]
    )
    assert abs(k["value"] - expected_gap) < 1e-12
    assert k["unit"] == "percentage points"


# ---------------------------------------------------------------------------
# KPI 8: Average Session Duration by Outcome
# ---------------------------------------------------------------------------
def test_avg_session_duration_by_outcome(df):
    """Average duration for Success vs abandoned, missing excluded."""
    k = compute_average_session_duration_by_outcome(df)
    success = df[df["Drop_off_Stage"] == "Success"]["Session_Duration_Mins"].dropna()
    abandoned = df[df["Is_Abandoned"] == 1]["Session_Duration_Mins"].dropna()
    assert abs(k["detail"]["Success"]["avg_minutes"] - float(success.mean())) < 1e-9
    assert abs(k["detail"]["Abandoned"]["avg_minutes"] - float(abandoned.mean())) < 1e-9
    assert k["detail"]["Success"]["count"] == int(success.notna().sum())
    assert k["detail"]["Abandoned"]["count"] == int(abandoned.notna().sum())


# ---------------------------------------------------------------------------
# All KPIs together
# ---------------------------------------------------------------------------
def test_all_kpis_return_eight(df):
    """compute_all_kpis returns exactly the eight KPIs."""
    kpis = compute_all_kpis(df)
    expected = {
        "Overall Conversion Rate",
        "Cart Abandonment Rate",
        "Checkout & Payment Abandonment",
        "Average Abandoned Cart Value",
        "Revenue at Risk",
        "Prime vs Non-Prime Abandonment Gap",
        "Average Session Duration by Outcome",
        "Funnel Drop-off Rate per Stage",
    }
    assert set(kpis.keys()) == expected


def test_presentation_rounding_only(df):
    """Presentation values are rounded versions of full-precision values."""
    kpis = compute_all_kpis(df)
    for name, k in kpis.items():
        if name == "Funnel Drop-off Rate per Stage":
            continue
        unit = k["unit"]
        if unit in ("percent", "percentage points"):
            # full precision is a fraction; presentation is ×100 rounded
            expected = round(k["value"] * 100, 2)
        else:
            # USD / minutes: presentation is round(full, 2)
            expected = round(k["value"], 2)
        assert abs(k["value_rounded"] - expected) < 1e-9, (
            f"{name}: value_rounded={k['value_rounded']} != expected={expected}"
        )
