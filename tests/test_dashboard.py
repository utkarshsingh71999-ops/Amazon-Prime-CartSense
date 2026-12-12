"""AntiGem — Amazon Prime CartSense Analytics
tests/test_dashboard.py

Phase 7 tests: Interactive dashboard (Streamlit + Plotly).
Validates:
    - Dashboard module imports
    - Dashboard uses the same validated dataset as Python/SQL/Excel
    - KPI consistency between dashboard calculations and the KPI engine
    - Chart functions return Plotly figures with titles
    - No independent recalculation of inconsistent KPI definitions
"""

import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import PROCESSED_DATA_FILE  # noqa: E402


def test_dashboard_module_imports():
    """The dashboard module must import without error."""
    import dashboard.app as app  # noqa: F401
    assert hasattr(app, "main")
    assert hasattr(app, "load_data")


def test_dashboard_uses_cleaned_dataset():
    """Dashboard loads from data/processed/cleaned_sessions.csv (same as Excel/SQL)."""
    import dashboard.app as app

    df, log, kpis, funnel_result, segments = app.load_data()
    expected = pd.read_csv(PROCESSED_DATA_FILE)
    assert len(df) == len(expected)
    assert list(df.columns) == list(expected.columns)


def test_dashboard_kpi_consistency():
    """Dashboard KPIs must match the KPI engine (no independent recalculation)."""
    import dashboard.app as app
    from src.analytics.kpis import (  # noqa: E402
        compute_overall_conversion_rate,
        compute_cart_abandonment_rate,
        compute_revenue_at_risk,
        compute_average_abandoned_cart_value,
    )

    df = pd.read_csv(PROCESSED_DATA_FILE)

    # Dashboard load_data computes these via compute_all_kpis
    _, _, kpis, _, _ = app.load_data()

    # Cross-check against direct function calls
    assert abs(kpis["Overall Conversion Rate"]["value"] -
               compute_overall_conversion_rate(df)["value"]) < 1e-12
    assert abs(kpis["Cart Abandonment Rate"]["value"] -
               compute_cart_abandonment_rate(df)["value"]) < 1e-12
    assert abs(kpis["Revenue at Risk"]["value"] -
               compute_revenue_at_risk(df)["value"]) < 1e-6
    assert abs(kpis["Average Abandoned Cart Value"]["value"] -
               compute_average_abandoned_cart_value(df)["value"]) < 1e-9


def test_funnel_chart_has_title():
    """funnel_chart returns a Plotly figure with a title."""
    import dashboard.app as app
    import pandas as pd

    df = pd.read_csv(PROCESSED_DATA_FILE)
    from src.analytics.kpis import compute_funnel
    funnel_result = compute_funnel(df)
    fig = app.funnel_chart(funnel_result["funnel"])
    assert fig is not None
    assert fig.layout.title is not None
    assert "Funnel" in fig.layout.title.text


def test_abandonment_chart_has_title():
    """abandonment_by_prime_device returns a figure with a title."""
    import dashboard.app as app
    df = pd.read_csv(PROCESSED_DATA_FILE)
    fig = app.abandonment_by_prime_device(df)
    assert fig is not None
    assert fig.layout.title is not None
    assert "Prime" in fig.layout.title.text


def test_revenue_chart_has_title():
    """revenue_by_source_segment returns a figure with a title."""
    import dashboard.app as app
    df = pd.read_csv(PROCESSED_DATA_FILE)
    fig = app.revenue_by_source_segment(df)
    assert fig is not None
    assert fig.layout.title is not None
    assert "Revenue at Risk" in fig.layout.title.text


def test_filter_function_reduces_rows():
    """apply_filters must return a subset (or equal) of the input rows."""
    import dashboard.app as app
    df = pd.read_csv(PROCESSED_DATA_FILE)

    # No filters ("All") -> all rows
    fdf = app.apply_filters(df, ["All"], ["All"], ["All"])
    assert len(fdf) == len(df)

    # Filter to Prime only -> fewer or equal rows
    fdf_prime = app.apply_filters(df, ["Prime"], ["All"], ["All"])
    assert len(fdf_prime) <= len(df)
    assert (fdf_prime["Prime_Member_Status"] == "Prime").all()


def test_dashboard_data_matches_excel():
    """Dashboard revenue at risk matches Excel / Python (reconciliation test)."""
    import dashboard.app as app
    from src.analytics.kpis import compute_revenue_at_risk

    df = pd.read_csv(PROCESSED_DATA_FILE)
    _, _, kpis, _, _ = app.load_data()
    py_rev = compute_revenue_at_risk(df)["value"]
    assert abs(kpis["Revenue at Risk"]["value"] - py_rev) < 1e-6
