# User Guide — Amazon Prime CartSense Analytics

## Overview

This guide explains how to run the Amazon Prime CartSense analytics pipeline, generate reports, and use the interactive dashboard. The project analyzes shopping-session data from October 1–31, 2025 to understand cart abandonment and customer segmentation.

## Prerequisites

- Python 3.8 or later
- pip (Python package installer)

## Installation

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

## Running the Pipeline

Execute the phases in order. Each phase produces outputs used by later phases.

### Phase 1 — Data Ingestion & EDA

```bash
# Load and validate raw data
python -m src.ingestion.load_data

# Generate exploratory data analysis report
python -m src.ingestion.explore
```

Output: `outputs/logs/eda_report.txt`

### Phase 2 — Data Cleaning

```bash
python -m src.cleaning.clean
```

Outputs:
- `data/processed/cleaned_sessions.csv` (985 rows, 17 columns)
- `outputs/logs/cleaning_log.csv` (every transformation with row count)

The original `data/raw/prime_cart_sessions.csv` is never modified.

### Phase 3 — KPI Calculation

```bash
python -m src.analytics.kpis
```

Output: Printed KPI report with all 8 KPIs (full precision + presentation rounding).

### Phase 4 — Segmentation

```bash
python -m src.analytics.segmentation
```

Output: Printed segment report with 5 PRD segments + Unknown-Value Abandoners audit bucket.

### Phase 5 — SQLite & SQL

```bash
# Load cleaned data into SQLite
python -m src.database.load_to_sqlite

# Run all SQL queries and validation checks
python -m src.database.run_queries
```

Outputs:
- `data/database/cartsense.db` (SQLite database)
- `outputs/logs/validation_results.txt` (15 validation checks, all PASS)

### Phase 6 — Excel Workbook

```bash
python -m src.reporting.excel_report
```

Output: `outputs/excel/CartSense_Analytics_Report.xlsx` with 8 worksheets and 3 charts.

### Phase 7 — Interactive Dashboard

```bash
streamlit run dashboard/app.py
```

Then open the URL shown in the terminal (typically `http://localhost:8501`).

The dashboard has 8 sections with interactive sidebar filters for Prime status, Device type, and Traffic source.

### Phase 8 — Recommendations & PDF Report

```bash
# Generate recommendations markdown
python -m src.analytics.recommendations

# Generate executive summary PDF
python -m src.reporting.executive_summary
```

Outputs:
- `outputs/reports/recommendations.md`
- `outputs/reports/executive_summary.pdf`

## Running Tests

```bash
# Run all tests
pytest -q

# Run with verbose output
pytest -v

# Run a specific test module
pytest tests/test_kpis.py -v
```

All 98 tests should pass. If any test fails, check that:
1. The cleaned data file exists (`data/processed/cleaned_sessions.csv`)
2. The database file exists (`data/database/cartsense.db`)
3. The Excel report exists (`outputs/excel/CartSense_Analytics_Report.xlsx`)

Run phases 2-6 to regenerate missing outputs.

## Key Figures Reference

| Metric | Value |
|--------|-------|
| Raw sessions | 1,000 |
| Cleaned sessions | 985 |
| Duplicates removed | 15 |
| Overall Conversion Rate | 33.71% |
| Cart Abandonment Rate | 50.30% |
| Revenue at Risk | $22,743.88 |
| Average Abandoned Cart Value | $71.07 |
| Prime vs Non-Prime Gap | 18.23 pp |
| Cart sessions | 668 |
| Abandoned carts | 336 |

## File Locations

| File | Purpose |
|------|---------|
| `data/raw/prime_cart_sessions.csv` | Original source data (never modified) |
| `data/processed/cleaned_sessions.csv` | Cleaned dataset |
| `data/database/cartsense.db` | SQLite database |
| `outputs/excel/CartSense_Analytics_Report.xlsx` | Excel workbook |
| `outputs/reports/recommendations.md` | Three business recommendations |
| `outputs/reports/executive_summary.pdf` | Executive summary PDF |
| `outputs/logs/cleaning_log.csv` | Cleaning log |
| `outputs/logs/validation_results.txt` | Validation results |
| `outputs/logs/eda_report.txt` | EDA report |
| `dashboard/app.py` | Streamlit dashboard |
| `tests/` | pytest test suite |
| `docs/` | Project documentation |

## Troubleshooting

**Streamlit import errors:** Ensure all dependencies are installed: `pip install -r requirements.txt`

**Missing cleaned data:** Run `python -m src.cleaning.clean` first

**Missing database:** Run `python -m src.database.load_to_sqlite` after cleaning

**Missing Excel report:** Run `python -m src.reporting.excel_report` after cleaning

**Tests fail on missing files:** Run the full pipeline in order (phases 2-6) before testing

**Schema validation errors:** Ensure `data/raw/prime_cart_sessions.csv` has not been modified

## Disclaimer

This project is a training case study modeled on an Amazon-style analytics initiative. It is not an official Amazon document and is not affiliated with Amazon.com, Inc. All findings describe observed associations; no causation is claimed.
