# Methodology — Amazon Prime CartSense Analytics

## Analytical Approach

This project analyzes shopping-session data from October 1–31, 2025 using a deterministic, rule-based approach. No machine learning, clustering, or predictive modeling is used, consistent with the PRD scope.

## Pipeline Phases

The project is built in 10 phases, executed in order:

| Phase | Description | Module |
|-------|-------------|--------|
| 0 | Source inspection & project initialization | `config/`, `requirements.txt`, README |
| 1 | Exploratory data analysis | `src/ingestion/load_data.py`, `src/ingestion/explore.py` |
| 2 | Data cleaning & cleaning log | `src/cleaning/clean.py` |
| 3 | KPI calculation engine | `src/analytics/kpis.py` |
| 4 | Segmentation | `src/analytics/segmentation.py` |
| 5 | SQLite & SQL analysis | `src/database/connect.py`, `load_to_sqlite.py`, `run_queries.py` |
| 6 | Excel workbook | `src/reporting/excel_report.py` |
| 7 | Interactive dashboard | `dashboard/app.py` |
| 8 | Business recommendations & PDF reports | `src/analytics/recommendations.py`, `src/reporting/executive_summary.py` |
| 9 | Automated testing & QA | `tests/` (98 tests) |
| 10 | GitHub-ready submission | Repository structure, `.gitignore`, documentation |

## Data Cleaning Pipeline

The cleaning module (`src/cleaning/clean.py`) applies 9 steps:

1. **Load raw data** — Read-only load of `data/raw/prime_cart_sessions.csv` with schema validation. Fails clearly if file is missing or schema changes.
2. **Remove duplicates** — 15 exact-duplicate Session_ID records removed (0 conflicting). First occurrence kept.
3. **Standardize categorical text** — Trim whitespace, standardize capitalization for Prime_Member_Status, Device_Type, Traffic_Source, Drop_off_Stage.
4. **Missing categorical → Unknown** — Blank Prime (10), Device (20), Source (40) replaced with `Unknown`.
5. **Standardize dates** — 20 MM/DD/YYYY dates converted to YYYY-MM-DD.
6. **Convert numerics** — Duration, value, items converted to numeric; missing preserved as NaN.
7. **Flag outliers** — Duration >180 min (6), value <0/>$1,000/items>20 (11); never deleted.
8. **Helper columns** — `Stage_Order`, `Is_Cart_Session`, `Is_Abandoned` added.
9. **Segmentation** — Five PRD segments + Unknown-Value Abandoners audit bucket.

**Before cleaning:** 1,000 rows | **After cleaning:** 985 rows | **Removed:** 15 exact duplicates

Every transformation is recorded in `outputs/logs/cleaning_log.csv` with the number of rows affected.

## KPI Calculation

All KPIs are computed in `src/analytics/kpis.py` using consistent filters:

- **Conversion rate:** Denominator = all sessions. Numerator = Success sessions.
- **Abandonment rate:** Denominator = cart sessions only (`Items_in_Cart > 0`). Numerator = abandoned cart sessions.
- **Funnel drop-off:** Ordered funnel logic. Sessions_Reached(stage N) = sessions at stage N or later. Sessions_Dropped(stage N) = sessions ending at stage N.
- **Checkout/Payment abandonment:** Denominator = sessions reaching Checkout. Numerator = sessions ending at Checkout or Payment.
- **Average abandoned cart value:** Mean of valid abandoned cart values (excludes outliers, missing, ≤0).
- **Revenue at risk:** Sum of valid abandoned cart values.
- **Prime vs Non-Prime gap:** Non-Prime rate − Prime rate, each within its own cart-session group.
- **Average session duration by outcome:** Mean duration for Success vs abandoned sessions (missing excluded).

Percentages rounded to 2 decimals for presentation only; full precision preserved internally.

## Segmentation

Segmentation is implemented in `src/analytics/segmentation.py` using the cleaning module's `Segment` column:

- **Browsers:** `Items_in_Cart = 0`
- **Purchasers:** `Drop_off_Stage = 'Success'`
- **Low-Value Abandoners:** Abandoned cart, value < $50
- **Mid-Value Abandoners:** Abandoned cart, $50 ≤ value < $150
- **High-Value Abandoners:** Abandoned cart, value ≥ $150
- **Unknown-Value Abandoners:** Abandoned cart with missing value (audit bucket)

Customer-level summary aggregates sessions by `User_ID` (540 unique users), distinct from session-level segmentation.

## SQL Analysis

SQLite database at `data/database/cartsense.db` with table `cart_sessions`. All queries in `sql/queries.sql` and `sql/validation_queries.sql` are SQLite-compatible (SELECT, WHERE, GROUP BY, COUNT, AVG, SUM, CASE WHEN). KPI results reconcile between Python, SQL, and Excel.

## Excel Workbook

`outputs/excel/CartSense_Analytics_Report.xlsx` with 8 worksheets: Raw_Data, Cleaned_Data, Cleaning_Log, KPI_Summary, Funnel_Analysis, Abandonment_Analysis, Customer_Segments, Dashboard. Contains 3 native Excel charts with titles, axis labels, number formats, and business interpretations.

## Interactive Dashboard

Streamlit application at `dashboard/app.py` with 8 sections and 3 Plotly charts. Uses the same validated dataset as Excel and SQL. Interactive filters for Prime status, Device type, and Traffic source.

## Recommendations

Three evidence-based recommendations in `outputs/reports/recommendations.md`, each with finding (actual number), business impact, reason, suggested action, and relevant group. No causation claimed from observational data.

## PDF Report

One-page executive summary at `outputs/reports/executive_summary.pdf` with KPI table, funnel findings, three recommendations, methodology, and limitations. All values calculated dynamically from the validated analytics modules.

## Testing

98 pytest tests across 9 test modules covering: file existence, input schema, duplicate removal, missing-value handling, date conversion, outlier flagging, funnel ordering, KPI calculations, segmentation boundary values, revenue calculations, SQL outputs, Excel workbook sheets, dashboard data consistency, and reconciliation.

## Disclaimer

All findings describe observed associations. No causation is claimed. This is a training case study, not an official Amazon system.
