"""AntiGem — Amazon Prime CartSense Analytics
tests/test_recommendations.py

Phase 8 tests: Business recommendations.
Validates:
    - Exactly three recommendations are produced
    - Every finding number is computed from the data (not hardcoded)
    - No causation is claimed (disclaimer language present)
    - Each recommendation has all 5 required parts
"""

import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import PROCESSED_DATA_FILE  # noqa: E402
from src.analytics.recommendations import generate_recommendations  # noqa: E402


@pytest.fixture(scope="module")
def df():
    return pd.read_csv(PROCESSED_DATA_FILE)


@pytest.fixture(scope="module")
def recs(df):
    return generate_recommendations(df)


# ---------------------------------------------------------------------------
# Exactly three recommendations
# ---------------------------------------------------------------------------
def test_exactly_three_recommendations(recs):
    assert len(recs) == 3, f"Expected 3 recommendations, got {len(recs)}"


# ---------------------------------------------------------------------------
# Required parts
# ---------------------------------------------------------------------------
REQUIRED_KEYS = {"title", "finding", "impact", "reason", "action", "group"}


def test_all_required_keys_present(recs):
    for i, rec in enumerate(recs):
        missing = REQUIRED_KEYS - set(rec.keys())
        assert not missing, f"Recommendation {i+1} missing keys: {missing}"


def test_no_empty_fields(recs):
    for i, rec in enumerate(recs):
        for key in REQUIRED_KEYS:
            assert rec[key].strip(), f"Recommendation {i+1} has empty '{key}'"


# ---------------------------------------------------------------------------
# Numbers match the data (computed, not hardcoded)
# ---------------------------------------------------------------------------
def test_prime_non_prime_numbers_match_data(recs, df):
    """Recommendation 1 gap matches compute_prime_non_prime_gap."""
    from src.analytics.kpis import compute_prime_non_prime_gap

    gap = compute_prime_non_prime_gap(df)
    expected_pp = gap["value"] * 100
    rec_text = recs[0]["finding"] + recs[0]["impact"]
    # The gap value should appear somewhere in the text (rounded)
    assert f"{expected_pp:.2f}" in rec_text or f"{expected_pp:.1f}" in rec_text


def test_cart_stage_numbers_match_data(recs, df):
    """Recommendation 2 cart drop-off matches funnel."""
    from src.analytics.kpis import compute_funnel

    funnel = compute_funnel(df)["funnel"]
    # Exclude Success
    leak = funnel[funnel["Stage_Name"] != "Success"]
    worst = leak.loc[leak["Stage_Dropoff_Rate"].idxmax()]
    assert worst["Stage_Name"] in recs[1]["finding"]
    assert str(int(worst["Sessions_Dropped"])) in recs[1]["finding"]


def test_revenue_at_risk_matches_data(recs, df):
    """Recommendation 3 revenue at risk matches KPI engine."""
    from src.analytics.kpis import compute_revenue_at_risk

    rev = compute_revenue_at_risk(df)["value"]
    all_text = " ".join(r["finding"] + r["impact"] + r["group"] for r in recs)
    # Revenue at risk formatted should appear
    assert f"${rev:,.2f}" in all_text or f"${rev:.2f}" in all_text


# ---------------------------------------------------------------------------
# No causation claimed
# ---------------------------------------------------------------------------
def test_no_causation_claims(recs):
    """Reason sections must not claim causation from observational data."""
    for i, rec in enumerate(recs):
        reason = rec["reason"].lower()
        # Must contain a disclaimer/association hedge
        hedges = ["association", "observed", "does not", "not a proven", "not guarantee",
                  "pattern", "associative"]
        assert any(h in reason for h in hedges), (
            f"Recommendation {i+1} reason lacks a causation hedge: {rec['reason']}"
        )


def test_findings_contain_numbers(recs):
    """Every finding must contain at least one numeric figure."""
    import re
    for i, rec in enumerate(recs):
        assert re.search(r"\d", rec["finding"]), (
            f"Recommendation {i+1} finding has no number"
        )


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
def test_recommendations_file_exists():
    """Recommendations markdown report must exist."""
    assert os.path.isfile("outputs/reports/recommendations.md")


def test_executive_summary_pdf_exists():
    """Executive summary PDF must exist."""
    assert os.path.isfile("outputs/reports/executive_summary.pdf")
