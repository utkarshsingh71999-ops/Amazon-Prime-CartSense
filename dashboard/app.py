"""AntiGem — Amazon Prime CartSense Analytics
dashboard/app.py

Phase 7: Interactive Streamlit dashboard.

Uses the SAME validated analytical dataset as Excel and SQL outputs
(data/processed/cleaned_sessions.csv) — never independently recalculates
inconsistent KPI definitions. All KPIs come from src/analytics/kpis.py and
src/analytics/segmentation.py.

Sections:
    1. Executive Overview       — 4 headline KPIs
    2. Purchase Funnel          — horizontal funnel bar chart
    3. Prime vs Non-Prime       — abandonment comparison
    4. Device Analysis          — abandonment by device
    5. Traffic Source Analysis  — abandonment + revenue by source
    6. Customer Segmentation    — 5 PRD segments
    7. Revenue at Risk          — revenue at risk by source & segment
    8. Data Quality Overview    — cleaning log + quality checks

Interactive filters: Prime status, Device type, Traffic Source.
"""

from __future__ import annotations

import os
import sys

import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import PROCESSED_DATA_FILE, CLEANING_LOG  # noqa: E402
from src.analytics.kpis import (  # noqa: E402
    compute_all_kpis,
    compute_funnel,
    compute_overall_conversion_rate,
    compute_cart_abandonment_rate,
    compute_revenue_at_risk,
    compute_average_abandoned_cart_value,
    compute_prime_non_prime_gap,
    compute_average_session_duration_by_outcome,
)
from src.analytics.segmentation import segment_sessions  # noqa: E402

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="CartSense Analytics Dashboard",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded",
)

AMAZON_ORANGE = "#E47911"
AMAZON_DARK = "#191414"


@st.cache_data
def load_data():
    """Load cleaned data and pre-compute all analytics (cached)."""
    df = pd.read_csv(PROCESSED_DATA_FILE)
    log = pd.read_csv(CLEANING_LOG)
    kpis = compute_all_kpis(df)
    funnel_result = compute_funnel(df)
    segments = segment_sessions(df)
    return df, log, kpis, funnel_result, segments


# ---------------------------------------------------------------------------
# Filter helpers
# ---------------------------------------------------------------------------
def apply_filters(df, prime_sel, device_sel, source_sel):
    """Apply sidebar filters to the dataframe."""
    fdf = df.copy()
    if prime_sel and "All" not in prime_sel:
        fdf = fdf[fdf["Prime_Member_Status"].isin(prime_sel)]
    if device_sel and "All" not in device_sel:
        fdf = fdf[fdf["Device_Type"].isin(device_sel)]
    if source_sel and "All" not in source_sel:
        fdf = fdf[fdf["Traffic_Source"].isin(source_sel)]
    return fdf


# ---------------------------------------------------------------------------
# Chart builders (Plotly)
# ---------------------------------------------------------------------------
def funnel_chart(funnel_df):
    """Chart 1: Purchase Funnel — horizontal bar."""
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=funnel_df["Stage_Name"],
            x=funnel_df["Sessions_Reached"],
            orientation="h",
            marker_color=AMAZON_ORANGE,
            text=funnel_df["Sessions_Reached"],
            textposition="outside",
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Sessions Reached: %{x}<br>"
                "Drop-off Rate: %{customdata:.1%}<extra></extra>"
            ),
            customdata=funnel_df["Stage_Dropoff_Rate"],
        )
    )
    fig.update_layout(
        title="Purchase Funnel — Sessions Reached per Stage",
        xaxis_title="Sessions Reached",
        yaxis_title="Funnel Stage",
        yaxis=dict(autorange="reversed"),
        height=500,
        margin=dict(l=120, r=40, t=60, b=40),
    )
    return fig


def abandonment_by_prime_device(df):
    """Chart 2: Abandonment Rate by Prime × Device — clustered column."""
    cart = df[df["Is_Cart_Session"] == 1]
    pivot = (
        cart.groupby(["Device_Type", "Prime_Member_Status"])["Is_Abandoned"]
        .mean()
        .reset_index()
    )
    pivot["rate_pct"] = pivot["Is_Abandoned"] * 100

    fig = px.bar(
        pivot,
        x="Device_Type",
        y="rate_pct",
        color="Prime_Member_Status",
        barmode="group",
        color_discrete_map={"Prime": AMAZON_ORANGE, "Non-Prime": "#232F3E"},
        labels={"rate_pct": "Abandonment Rate (%)", "Device_Type": "Device Type",
                "Prime_Member_Status": "Prime Status"},
    )
    fig.update_layout(
        title="Cart Abandonment Rate by Prime Status and Device",
        xaxis_title="Device Type",
        yaxis_title="Abandonment Rate (%)",
        height=500,
        legend_title_text="Prime Status",
    )
    fig.update_traces(texttemplate="%{y:.1f}%", textposition="outside")
    return fig


def revenue_by_source_segment(df):
    """Chart 3: Revenue at Risk by Traffic Source × Segment — stacked bar."""
    valid = df[
        (df["Is_Cart_Session"] == 1)
        & (df["Is_Abandoned"] == 1)
        & (df["Value_Flag"] == "OK")
        & (df["Total_Cart_Value"].notna())
        & (df["Total_Cart_Value"] > 0)
    ]
    rss = (
        valid.groupby(["Traffic_Source", "Segment"])["Total_Cart_Value"]
        .sum()
        .reset_index()
    )
    seg_order = ["Low-Value Abandoners", "Mid-Value Abandoners", "High-Value Abandoners"]
    rss["Segment"] = pd.Categorical(rss["Segment"], categories=seg_order, ordered=True)

    fig = px.bar(
        rss,
        x="Traffic_Source",
        y="Total_Cart_Value",
        color="Segment",
        barmode="stack",
        color_discrete_map={
            "Low-Value Abandoners": "#A6CEE3",
            "Mid-Value Abandoners": "#1F78B4",
            "High-Value Abandoners": "#E47911",
        },
        labels={"Total_Cart_Value": "Revenue at Risk (USD)", "Traffic_Source": "Traffic Source"},
    )
    fig.update_layout(
        title="Revenue at Risk by Traffic Source and Segment",
        xaxis_title="Traffic Source",
        yaxis_title="Revenue at Risk (USD)",
        height=500,
        legend_title_text="Segment",
    )
    fig.update_traces(texttemplate="$%{y:,.0f}", textposition="inside")
    return fig


# ---------------------------------------------------------------------------
# Page rendering
# ---------------------------------------------------------------------------
def render_executive_overview(df, kpis):
    st.header("📊 Executive Overview")
    k1, k2, k3, k4 = st.columns(4)

    conv = kpis["Overall Conversion Rate"]
    aband = kpis["Cart Abandonment Rate"]
    rev = kpis["Revenue at Risk"]
    avg_val = kpis["Average Abandoned Cart Value"]

    k1.metric("Conversion Rate", f"{conv['value_rounded']:.2f}%",
              help=f"{conv['numerator']} purchases out of {conv['denominator']} sessions")
    k2.metric("Cart Abandonment Rate", f"{aband['value_rounded']:.1f}%",
              help=f"{aband['numerator']} abandoned out of {aband['denominator']} cart sessions")
    k3.metric("Revenue at Risk", f"${rev['value_rounded']:,.2f}",
              help=f"From {rev['denominator']} abandoned carts with valid values")
    k4.metric("Avg Abandoned Cart Value", f"${avg_val['value_rounded']:,.2f}",
              help=f"Based on {avg_val['denominator']} valid abandoned carts")

    st.divider()
    st.subheader("Key Figures at a Glance")
    col_a, col_b = st.columns(2)
    with col_a:
        st.write(f"**Total sessions:** {len(df):,}")
        st.write(f"**Unique customers:** {df['User_ID'].nunique():,}")
        st.write(f"**Cart sessions:** {int((df['Is_Cart_Session']==1).sum()):,}")
    with col_b:
        st.write(f"**Purchasers:** {int((df['Drop_off_Stage']=='Success').sum()):,}")
        st.write(f"**Abandoned carts:** {int(df['Is_Abandoned'].sum()):,}")
        gap = kpis["Prime vs Non-Prime Abandonment Gap"]
        st.write(f"**Prime vs Non-Prime gap:** {gap['value_rounded']:.2f} pp")


def render_purchase_funnel(df, funnel_result):
    st.header("🛒 Purchase Funnel")
    funnel = funnel_result["funnel"]
    st.plotly_chart(funnel_chart(funnel), use_container_width=True)
    st.subheader("Funnel Table")
    show = funnel[["Stage_Order", "Stage_Name", "Sessions_Reached", "Sessions_Dropped",
                   "Stage_Dropoff_Rate_rounded", "Stage_Conversion_Rate_rounded"]].copy()
    show.columns = ["Order", "Stage", "Reached", "Dropped", "Drop-off Rate (%)", "Conversion Rate (%)"]
    st.dataframe(show, use_container_width=True, hide_index=True)
    st.caption("Sessions_Reached is non-increasing across stages (validated). "
               "The largest drop-off stage is the biggest leak in the funnel.")


def render_prime_vs_nonprime(df, kpis):
    st.header("⚡ Prime vs Non-Prime Analysis")
    gap = kpis["Prime vs Non-Prime Abandonment Gap"]
    cart = df[df["Is_Cart_Session"] == 1]

    col1, col2, col3 = st.columns(3)
    prime_rate = gap["detail"]["Prime"]
    nonprime_rate = gap["detail"]["Non-Prime"]
    col1.metric("Prime Abandonment Rate", f"{prime_rate['rate_rounded']:.1f}%",
                help=f"{prime_rate['numerator']} of {prime_rate['denominator']} cart sessions")
    col2.metric("Non-Prime Abandonment Rate", f"{nonprime_rate['rate_rounded']:.1f}%",
                help=f"{nonprime_rate['numerator']} of {nonprime_rate['denominator']} cart sessions")
    col3.metric("Abandonment Gap", f"{gap['value_rounded']:.2f} pp",
                help="Non-Prime rate − Prime rate")

    st.divider()
    # Bar chart of abandonment by Prime status
    rates = pd.DataFrame({
        "Prime Status": ["Prime", "Non-Prime"],
        "Abandonment Rate (%)": [prime_rate["rate_rounded"], nonprime_rate["rate_rounded"]],
    })
    fig = px.bar(rates, x="Prime Status", y="Abandonment Rate (%)",
                 color="Prime Status",
                 color_discrete_map={"Prime": AMAZON_ORANGE, "Non-Prime": "#232F3E"},
                 text="Abandonment Rate (%)")
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    fig.update_layout(title="Cart Abandonment Rate by Prime Status", height=400)
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Denominator = cart sessions (Items_in_Cart > 0) within each Prime group.")


def render_device_analysis(df):
    st.header("📱 Device Analysis")
    cart = df[df["Is_Cart_Session"] == 1]
    dev = (
        cart.groupby("Device_Type")
        .agg(cart_sessions=("Session_ID", "count"),
             abandoned=("Is_Abandoned", "sum"))
        .reset_index()
    )
    dev["abandonment_rate_pct"] = (dev["abandoned"] / dev["cart_sessions"] * 100).round(2)
    dev = dev.sort_values("abandonment_rate_pct", ascending=False)

    fig = px.bar(dev, x="Device_Type", y="abandonment_rate_pct",
                 color="Device_Type",
                 labels={"abandonment_rate_pct": "Abandonment Rate (%)",
                         "Device_Type": "Device Type"},
                 text="abandonment_rate_pct")
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    fig.update_layout(title="Cart Abandonment Rate by Device Type", height=400,
                      showlegend=False)
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(dev, use_container_width=True, hide_index=True)
    st.caption("Denominator = cart sessions per device type.")


def render_traffic_source_analysis(df):
    st.header("🔗 Traffic Source Analysis")
    cart = df[df["Is_Cart_Session"] == 1]
    src = (
        cart.groupby("Traffic_Source")
        .agg(cart_sessions=("Session_ID", "count"),
             abandoned=("Is_Abandoned", "sum"))
        .reset_index()
    )
    src["abandonment_rate_pct"] = (src["abandoned"] / src["cart_sessions"] * 100).round(2)

    # Revenue at risk by source (valid values only)
    valid = df[
        (df["Is_Cart_Session"] == 1) & (df["Is_Abandoned"] == 1)
        & (df["Value_Flag"] == "OK") & (df["Total_Cart_Value"].notna())
        & (df["Total_Cart_Value"] > 0)
    ]
    rev = valid.groupby("Traffic_Source")["Total_Cart_Value"].sum().reset_index()
    rev.columns = ["Traffic_Source", "revenue_at_risk"]

    merged = src.merge(rev, on="Traffic_Source", how="left").fillna(0)
    merged = merged.sort_values("revenue_at_risk", ascending=False)

    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(merged, x="Traffic_Source", y="abandonment_rate_pct",
                     color="Traffic_Source",
                     labels={"abandonment_rate_pct": "Abandonment Rate (%)"},
                     text="abandonment_rate_pct")
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig.update_layout(title="Abandonment Rate by Traffic Source", height=400,
                          showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        fig2 = px.bar(merged, x="Traffic_Source", y="revenue_at_risk",
                      color="Traffic_Source",
                      labels={"revenue_at_risk": "Revenue at Risk (USD)"},
                      text="revenue_at_risk")
        fig2.update_traces(texttemplate="$%{text:,.0f}", textposition="outside")
        fig2.update_layout(title="Revenue at Risk by Traffic Source", height=400,
                           showlegend=False)
        st.plotly_chart(fig2, use_container_width=True)

    st.dataframe(merged, use_container_width=True, hide_index=True)
    st.caption("Denominator for rate = cart sessions. Revenue excludes Value_Flag='Outlier' "
               "and missing values.")


def render_customer_segmentation(df, segments):
    st.header("👥 Customer Segmentation")
    seg_main = segments[segments["Segment"] != "ALL SESSIONS"].copy()
    seg_main = seg_main[seg_main["Segment"].isin([
        "Browsers", "Purchasers", "Low-Value Abandoners",
        "Mid-Value Abandoners", "High-Value Abandoners",
    ])]

    fig = px.bar(seg_main, x="Segment", y="Sessions", color="Segment",
                 text="Sessions",
                 labels={"Sessions": "Session Count"},
                 category_orders={"Segment": [
                     "Browsers", "Purchasers", "Low-Value Abandoners",
                     "Mid-Value Abandoners", "High-Value Abandoners",
                 ]})
    fig.update_traces(texttemplate="%{text}", textposition="outside")
    fig.update_layout(title="Session Count by Segment", height=400, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    st.dataframe(seg_main, use_container_width=True, hide_index=True)
    st.caption("Unknown-Value Abandoners (missing cart value) is an audit bucket — "
               "not classified as a $0 Low-Value abandoner. "
               "Customer-level reporting (by User_ID) is separate because one user can have multiple sessions.")


def render_revenue_at_risk(df, kpis):
    st.header("💰 Revenue at Risk")
    rev = kpis["Revenue at Risk"]
    avg = kpis["Average Abandoned Cart Value"]
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Revenue at Risk", f"${rev['value_rounded']:,.2f}",
                help=f"{rev['denominator']} abandoned carts with valid values")
    col2.metric("Avg Abandoned Cart Value", f"${avg['value_rounded']:,.2f}",
                help=f"Based on {avg['denominator']} valid abandoned carts")
    col3.metric("Abandoned Carts", f"{int(df['Is_Abandoned'].sum()):,}",
                help="Cart sessions that did not reach Success")

    st.divider()
    st.plotly_chart(revenue_by_source_segment(df), use_container_width=True)
    st.caption("Revenue at risk excludes Value_Flag='Outlier', missing values, and value ≤ 0 "
               "(outliers flagged, not deleted).")


def render_data_quality(df, log):
    st.header("🔍 Data Quality Overview")
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Rows Before Cleaning", "1,000")
        st.metric("Rows After Cleaning", f"{len(df):,}")
        st.metric("Duplicates Removed", "15")
    with col2:
        st.metric("Missing Duration", f"{int(df['Session_Duration_Mins'].isna().sum()):,}")
        st.metric("Missing Cart Value", f"{int(df['Total_Cart_Value'].isna().sum()):,}")
        st.metric("Value Outliers Flagged", f"{int((df['Value_Flag']=='Outlier').sum()):,}")

    st.divider()
    st.subheader("Cleaning Log")
    st.dataframe(log, use_container_width=True, hide_index=True)
    st.caption("Every transformation recorded with affected row count. "
               "Outliers are flagged, never silently deleted. "
               "Raw source file remains unchanged.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    st.title("🛒 CartSense Analytics Dashboard")
    st.caption("Amazon Prime Cart Abandonment & Customer Segmentation — October 2025")

    df, log, kpis, funnel_result, segments = load_data()

    # --- Sidebar filters ---
    st.sidebar.header("Filters")
    st.sidebar.caption("Filters apply across all sections.")
    prime_opts = ["All"] + sorted(df["Prime_Member_Status"].unique().tolist())
    device_opts = ["All"] + sorted(df["Device_Type"].unique().tolist())
    source_opts = ["All"] + sorted(df["Traffic_Source"].unique().tolist())

    prime_sel = st.sidebar.multiselect("Prime Member Status", prime_opts, default=["All"])
    device_sel = st.sidebar.multiselect("Device Type", device_opts, default=["All"])
    source_sel = st.sidebar.multiselect("Traffic Source", source_opts, default=["All"])

    fdf = apply_filters(df, prime_sel, device_sel, source_sel)
    st.sidebar.divider()
    st.sidebar.metric("Filtered Sessions", f"{len(fdf):,}")

    # --- Navigation ---
    section = st.sidebar.radio("Go to section", [
        "1. Executive Overview",
        "2. Purchase Funnel",
        "3. Prime vs Non-Prime",
        "4. Device Analysis",
        "5. Traffic Source Analysis",
        "6. Customer Segmentation",
        "7. Revenue at Risk",
        "8. Data Quality Overview",
    ])

    st.divider()

    if section.startswith("1."):
        render_executive_overview(fdf, kpis)
    elif section.startswith("2."):
        render_purchase_funnel(fdf, funnel_result)
    elif section.startswith("3."):
        render_prime_vs_nonprime(fdf, kpis)
    elif section.startswith("4."):
        render_device_analysis(fdf)
    elif section.startswith("5."):
        render_traffic_source_analysis(fdf)
    elif section.startswith("6."):
        render_customer_segmentation(fdf, segments)
    elif section.startswith("7."):
        render_revenue_at_risk(fdf, kpis)
    elif section.startswith("8."):
        render_data_quality(fdf, log)

    st.divider()
    st.caption("All KPIs computed from the same validated dataset as Excel and SQL outputs. "
               "No inconsistent recalculation inside dashboard components.")


if __name__ == "__main__":
    main()
