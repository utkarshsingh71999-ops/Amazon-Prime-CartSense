# Amazon Prime CartSense — Cart Abandonment & Customer Segmentation Analytics

## Business Problem

Every day, millions of shoppers add items to their cart and then leave without buying. Each abandoned cart is revenue that was one step away from being captured. The Prime E-commerce team needed a simple, shared view of where in the shopping journey customers drop off, who is dropping off, and how much money is left behind.

This project analyzes shopping-session data from October 1–31, 2025 to answer:

1. Where do shoppers leave the purchase funnel?
2. Which groups abandon carts most frequently?
3. How does abandonment differ between Prime and Non-Prime members?
4. How does device type influence cart abandonment?
5. Which traffic sources generate the greatest abandoned-cart value?
6. Which customer/session segments should the business prioritize?
7. What is the total valid cart value at risk?

## Project Objectives

- Perform data exploration, cleaning, and data-quality validation on raw session logs
- Build a purchase funnel analysis using ordered funnel logic (Homepage → Product Page → Cart → Checkout → Payment → Success)
- Calculate cart abandonment rates by Prime status, device type, and traffic source
- Implement rule-based customer/session segmentation (five PRD segments)
- Estimate revenue at risk from abandoned carts
- Deliver an Excel workbook, a SQLite database with SQL queries, an interactive Streamlit dashboard, and three data-backed recommendations
- Ensure all analytical results reconcile across Python, SQL, and Excel

## Original Dataset

**File:** `data/raw/prime_cart_sessions.csv` (never modified)

- **Rows:** 1,000 shopping sessions
- **Columns:** 10
- **Grain:** one row per shopping session
- **Period:** October 1–31, 2025

| Column | Type | Description |
|--------|------|-------------|
| Session_ID | Text | Unique session ID (format S + 6 digits) |
| User_ID | Text | Shopper identifier (one user can have multiple sessions) |
| Session_Date | Date | Date of the session (mixed YYYY-MM-DD and MM/DD/YYYY formats) |
| Prime_Member_Status | Text | Prime or Non-Prime (with casing variants and blanks) |
| Device_Type | Text | Mobile App, Mobile Web, Desktop, Tablet (with casing/spacing variants) |
| Traffic_Source | Text | Direct, Organic Search, Paid Search, Email, Social Media, Affiliate |
| Session_Duration_Mins | Number | Session length in minutes (0.4–683, with outliers >180 min) |
| Items_in_Cart | Integer | Items in cart at session end (0–120, with outliers >20) |
| Total_Cart_Value | Number (USD) | Cart value (never negative after cleaning; outliers >$1,000 flagged) |
| Drop_off_Stage | Text | Last funnel stage reached (Homepage, Product Page, Cart, Checkout, Payment, Success) |

Data quality issues in the raw file include: 15 duplicate Session_IDs, blank categorical and numerical values, inconsistent capitalization/spacing, mixed date formats, extreme durations, extreme cart values, negative cart values, and unrealistic item counts.

## Technology Stack

- Python 3
- pandas (data manipulation)
- NumPy (numerical computing)
- SQLite (database)
- SQL (queries and validation)
- openpyxl (Excel workbook generation)
- Streamlit (interactive dashboard)
- Plotly (charting)
- pytest (automated testing)
- reportlab + Pillow (PDF report generation)

See `requirements.txt` for pinned versions.

## Project Architecture

```
Amazon_Prime_CartSense/
├── config/                  # Project settings and constants
├── data/raw/                # Original source data (untouched)
├── data/processed/          # Cleaned dataset
├── data/database/           # SQLite database
├── src/ingestion/           # Data loading and EDA
├── src/cleaning/            # Data cleaning logic and cleaning log
├── src/analytics/           # KPI engine, segmentation, recommendations
├── src/database/            # SQLite connection, loader, query runner
├── src/reporting/           # Excel workbook and PDF report generation
├── sql/                     # schema.sql, queries.sql, validation_queries.sql
├── dashboard/               # Streamlit application
├── notebooks/               # Exploration notebooks
├── outputs/excel/           # CartSense_Analytics_Report.xlsx
├── outputs/charts/          # Chart outputs
├── outputs/reports/         # Executive summary PDF, recommendations
├── outputs/logs/            # Cleaning log, EDA report, validation results
├── tests/                   # pytest suite (98 tests)
├── docs/                    # Project documentation
├── README.md
├── requirements.txt
├── .gitignore
└── .env.example
```

## Data Cleaning Methodology

All cleaning rules follow the PRD. The original raw CSV is never modified; all changes are applied to a copy.

1. **Duplicate removal:** 15 exact-duplicate Session_ID records removed (0 conflicting duplicates)
2. **Text standardization:** Whitespace trimmed, capitalization standardized to canonical PRD values (e.g., `prime` → `Prime`, ` Direct ` → `Direct`)
3. **Missing categorical values:** Replaced with `Unknown` (Prime: 10, Device: 20, Traffic Source: 40)
4. **Date standardization:** Mixed formats (MM/DD/YYYY) converted to YYYY-MM-DD (20 dates converted)
5. **Missing numerical values:** Preserved as NaN/blank — never filled with 0 (Duration: 31 missing, Cart Value: 18 missing)
6. **Outlier flagging (never deleted):**
   - `Duration_Flag` = `Outlier` if duration > 180 minutes (6 sessions)
   - `Value_Flag` = `Outlier` if value < 0, value > $1,000, or items > 20 (11 sessions)
   - `Value_Missing` = 1 if items > 0 but cart value is blank (18 sessions)
7. **Helper columns:** `Stage_Order` (1–6), `Is_Cart_Session`, `Is_Abandoned`, `Segment`

**Before cleaning:** 1,000 rows | **After cleaning:** 985 rows | **Removed:** 15 exact duplicates

Every transformation is recorded in `outputs/logs/cleaning_log.csv` with the number of rows affected.

## Eight KPIs

| # | KPI | Definition | Denominator | Result |
|---|-----|------------|-------------|--------|
| 1 | Overall Conversion Rate | Success sessions ÷ all sessions | All sessions (985) | 33.71% |
| 2 | Cart Abandonment Rate | Abandoned cart sessions ÷ cart sessions | Cart sessions only (668) | 50.30% |
| 3 | Funnel Drop-off Rate per Stage | Sessions ending at stage ÷ sessions reaching stage | Sessions reached per stage | See Funnel sheet |
| 4 | Checkout & Payment Abandonment | Sessions ending at Checkout/Payment ÷ sessions reaching Checkout | Sessions reaching Checkout (490) | 32.24% |
| 5 | Average Abandoned Cart Value | Mean cart value for abandoned carts | Valid abandoned carts (320) | $71.07 |
| 6 | Revenue at Risk | Sum of cart value for abandoned carts | Valid abandoned carts (320) | $22,743.88 |
| 7 | Prime vs Non-Prime Abandonment Gap | Non-Prime rate − Prime rate | Cart sessions per Prime group | 18.23 pp |
| 8 | Average Session Duration by Outcome | Mean duration for Success vs abandoned sessions | Non-missing durations | 22.55 min / 11.98 min |

Percentages are rounded to 2 decimals for presentation only; full precision is preserved in underlying calculations. Denominators are consistent across Python, SQL, and Excel.

## Five Segmentation Rules

| Segment | Rule |
|---------|------|
| Browsers | Items_in_Cart = 0 |
| Purchasers | Drop_off_Stage = Success |
| Low-Value Abandoners | Abandoned cart, Total_Cart_Value < $50 |
| Mid-Value Abandoners | Abandoned cart, $50 ≤ Total_Cart_Value < $150 |
| High-Value Abandoners | Abandoned cart, Total_Cart_Value ≥ $150 |

Sessions with missing cart value that are abandoned are placed in an `Unknown-Value Abandoners` audit bucket and are NOT classified as zero-value Low-Value abandoners. Session-level segmentation is distinct from unique customer-level reporting (540 unique users across 985 sessions).

## Dashboard Features

The interactive Streamlit dashboard (`dashboard/app.py`) includes 8 sections:

1. **Executive Overview** — 4 headline KPIs (Conversion Rate, Cart Abandonment Rate, Revenue at Risk, Average Abandoned Cart Value) plus key figures
2. **Purchase Funnel** — Horizontal funnel bar chart with sessions reached per stage
3. **Prime vs Non-Prime** — Abandonment rate comparison with bar chart
4. **Device Analysis** — Abandonment rate by device type
5. **Traffic Source Analysis** — Abandonment rate and revenue at risk by traffic source
6. **Customer Segmentation** — Session count by segment with bar chart
7. **Revenue at Risk** — Stacked bar chart by traffic source × segment
8. **Data Quality Overview** — Cleaning log and quality metrics

**Interactive filters:** Prime Member Status, Device Type, Traffic Source (sidebar).

## Three Business Recommendations

1. **Close the Prime–Non-Prime abandonment gap** — Non-Prime members abandon 61.5% of cart sessions versus 43.2% for Prime members (18.23 pp gap on 262 Non-Prime cart sessions). Test a Prime trial or free-shipping incentive banner at checkout for high-intent Non-Prime cart sessions.

2. **Reduce drop-off at the Cart stage (largest funnel leak)** — The Cart stage has the highest drop-off rate at 26.6% (178 of 668 sessions that reached Cart left). Run a checkout-friction audit: surface shipping costs early, offer guest checkout, simplify cart-to-checkout flow.

3. **Prioritize High-Value Abandoners for revenue recovery** — High-Value Abandoners are only 2.7% of all sessions (27 sessions) but represent ~23% of valid cart value at risk ($5,223 of $22,743.88). Launch a targeted cart-reminder campaign within 24 hours with a limited-time incentive.

All figures are calculated from the cleaned dataset. No causation is claimed from observational data; recommendations should be validated with controlled A/B tests.

## Installation Instructions

### Prerequisites

- Python 3.8 or later
- pip (Python package installer)

### Windows PowerShell

```powershell
# Clone the repository
git clone <repository-url>
cd Amazon_Prime_CartSense

# Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Copy environment example
Copy-Item .env.example .env
```

### macOS / Linux

```bash
# Clone the repository
git clone <repository-url>
cd Amazon_Prime_CartSense

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy environment example
cp .env.example .env
```

## Execution Commands

### Run the full pipeline (cleaning → SQLite → Excel → recommendations → PDF)

```bash
python -m src.cleaning.clean
python -m src.database.load_to_sqlite
python -m src.reporting.excel_report
python -m src.analytics.recommendations
python -m src.reporting.executive_summary
```

### Run the interactive dashboard

```bash
streamlit run dashboard/app.py
```

### Run the test suite

```bash
pytest -q
```

### Run individual pipeline phases

| Phase | Command |
|-------|---------|
| 1. Data ingestion & EDA | `python -m src.ingestion.load_data` / `python -m src.ingestion.explore` |
| 2. Data cleaning | `python -m src.cleaning.clean` |
| 3. KPI calculation | `python -m src.analytics.kpis` |
| 4. Segmentation | `python -m src.analytics.segmentation` |
| 5. SQLite load & queries | `python -m src.database.load_to_sqlite` / `python -m src.database.run_queries` |
| 6. Excel report | `python -m src.reporting.excel_report` |
| 7. Dashboard | `streamlit run dashboard/app.py` |
| 8. Recommendations & PDF | `python -m src.analytics.recommendations` / `python -m src.reporting.executive_summary` |

## Testing

The project includes 98 automated tests across 9 test modules:

```bash
# Run all tests
pytest -q

# Run with verbose output
pytest -v

# Run a specific test module
pytest tests/test_kpis.py -v
```

Test coverage: data ingestion, cleaning, KPI calculations, segmentation, SQLite database, Excel workbook, dashboard, recommendations, and Excel/SQL/Python reconciliation.

## Documentation

| Document | Location | Description |
|----------|----------|-------------|
| Project Charter | `docs/project_charter.md` | Project scope, roles, success criteria |
| Data Dictionary | `docs/data_dictionary.md` | Column definitions, expected values, data quality issues |
| Business Rules | `docs/business_rules.md` | KPI formulas, segmentation rules, cleaning rules |
| Methodology | `docs/methodology.md` | Analytical approach, denominators, exclusions |
| Validation Report | `docs/validation_report.md` | Test results, reconciliation, data quality checks |
| User Guide | `docs/user_guide.md` | How to run the pipeline, dashboard, and reports |

## Limitations

- This is a training case study modeled on an Amazon-style analytics initiative. It is not an official Amazon system.
- No machine learning or clustering models are used (out of scope per PRD).
- No individual product or category analysis is performed.
- No pricing, promotional, or shipping-cost analysis is included.
- All findings describe observed associations; no causation is claimed.
- Outliers are flagged but not deleted, preserving data transparency.
- Missing numerical values are preserved as blank, never filled with 0.

## Disclaimer

This project is a beginner-level training case study. It is not affiliated with, endorsed by, or connected to Amazon.com, Inc. or any Amazon corporate entity. All data is synthetic/sample data for educational purposes.
