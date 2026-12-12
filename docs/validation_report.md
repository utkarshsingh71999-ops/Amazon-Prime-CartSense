# Validation Report — Amazon Prime CartSense Analytics

## Test Suite Summary

| Metric | Value |
|--------|-------|
| Total tests | 98 |
| Passed | 98 |
| Failed | 0 |
| Test modules | 9 |
| Test runner | pytest 9.2.0 |

## Test Modules

| Module | Tests | Description |
|--------|-------|-------------|
| `tests/test_ingestion.py` | 6 | File existence, input schema, row counts, clear errors on missing file |
| `tests/test_cleaning.py` | 18 | Duplicate removal, missing-value handling, date conversion, outlier flagging, cleaning log, raw file unchanged |
| `tests/test_kpis.py` | 14 | All 8 KPIs, funnel ordering, denominator consistency, presentation rounding |
| `tests/test_segmentation.py` | 14 | Five PRD segments, segment metrics, unknown-value handling, customer-level distinctness |
| `tests/test_database.py` | 9 | Database file, row count, schema columns, no duplicates, validation queries, SQL/Python reconciliation |
| `tests/test_excel.py` | 13 | All 8 sheets, 3 charts, chart types/titles/axis labels, headline KPIs, funnel non-increasing, KPI reconciliation |
| `tests/test_dashboard.py` | 8 | Module imports, dataset consistency, KPI consistency, chart titles, filter behavior, Excel reconciliation |
| `tests/test_recommendations.py` | 10 | Exactly 3 recommendations, required keys, no empty fields, numbers match data, no causation claims, report files exist |
| `tests/test_reconciliation.py` | 6 | Excel/SQL/Python KPI reconciliation, full pipeline run, pipeline outputs exist, missing file failure, SQL execution, dashboard consistency |

## Data Quality Validation (SQL)

All 15 validation queries in `sql/validation_queries.sql` return PASS:

| # | Check | Result |
|---|-------|--------|
| V1 | No duplicate Session_ID values | PASS |
| V2 | Session_ID not null | PASS |
| V3 | Valid Drop_off_Stage values | PASS |
| V4 | Valid Prime_Member_Status values | PASS |
| V5 | Valid Device_Type values | PASS |
| V6 | Valid Traffic_Source values | PASS |
| V7 | No unflagged negative cart values | PASS |
| V8 | No unflagged outlier cart values | PASS |
| V9 | Duration outliers flagged | PASS |
| V10 | Stage_Order matches funnel order | PASS |
| V11 | Is_Cart_Session consistent | PASS |
| V12 | Is_Abandoned consistent | PASS |
| V13 | Funnel reached-session counts non-increasing | PASS |
| V14 | No unclassified segments | PASS |
| V15 | Row count reconciliation | PASS |

## Reconciliation Results

All KPIs reconcile between Python, SQL, and Excel:

| KPI | Python | SQL | Excel | Match |
|-----|--------|-----|-------|-------|
| Overall Conversion Rate | 33.71% | 33.71% | 33.71% | Yes |
| Cart Abandonment Rate | 50.30% | 50.30% | 50.30% | Yes |
| Revenue at Risk | $22,743.88 | $22,743.88 | $22,743.88 | Yes |
| Average Abandoned Cart Value | $71.07 | $71.07 | $71.07 | Yes |
| Prime vs Non-Prime Gap | 18.23 pp | 18.23 pp | 18.23 pp | Yes |

## Data Quality Summary

| Metric | Value |
|--------|-------|
| Raw records | 1,000 |
| Cleaned records | 985 |
| Duplicates removed | 15 exact duplicates (0 conflicting) |
| Cart sessions | 668 |
| Abandoned cart sessions | 336 |
| Duration outliers flagged | 6 |
| Value outliers flagged | 11 |
| Missing cart values (Value_Missing) | 18 |
| Missing duration values | 30 |
| Unknown-value abandoners (audit bucket) | 9 |

## Segment Summary

| Segment | Sessions | % of Total |
|---------|----------|------------|
| Browsers | 317 | 32.18% |
| Purchasers | 332 | 33.71% |
| Low-Value Abandoners | 135 | 13.71% |
| Mid-Value Abandoners | 165 | 16.75% |
| High-Value Abandoners | 27 | 2.74% |
| Unknown-Value Abandoners | 9 | 0.91% |

## Limitations

- No causation claimed from descriptive observational data
- Outliers flagged but not deleted (data transparency)
- Missing numerical values preserved as blank, never filled with 0
- Training case study; not an official Amazon system
