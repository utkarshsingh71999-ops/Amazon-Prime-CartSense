# Project Charter — Amazon Prime CartSense Analytics

## Project Overview

| Attribute | Value |
|-----------|-------|
| Project Name | Amazon Prime CartSense — Cart Abandonment & Customer Segmentation Analytics |
| Initiative ID | INIT-PRIME-CART-007 |
| Level | Beginner |
| Team | Amazon, Prime E-commerce Analytics |
| Audience | E-commerce Growth team and Prime Checkout Product Managers |
| Period Analyzed | October 1–31, 2025 |
| Data Source | `prime_cart_sessions.csv` (1,000 rows, 10 columns) |

## Business Problem

Millions of shoppers add items to their cart and leave without buying. Each abandoned cart is revenue one step away from being captured. The Prime E-commerce team lacked a simple, shared view of where shoppers drop off in the funnel, who abandons most, and how much money is left behind.

## Business Objectives

1. Measure the current purchase funnel and identify the biggest drop-off stage
2. Compare cart abandonment rates across Prime status, device type, and traffic source
3. Group sessions into actionable customer segments (e.g., high-value abandoners)
4. Estimate revenue at risk from abandoned carts
5. Deliver a dashboard with 3 charts and 3 data-backed recommendations

## Scope

### In Scope

- Data exploration, cleaning, and data-quality validation
- Purchase funnel analysis
- Cart abandonment analysis (Prime vs Non-Prime, device, traffic source)
- Rule-based customer/session segmentation
- Revenue-at-risk analysis
- Excel workbook with 3 charts
- SQLite database with SQL queries
- Interactive Streamlit dashboard
- Three business recommendations
- Technical and business documentation
- Automated testing (pytest)

### Out of Scope

- Machine learning and clustering models
- Individual product or category analysis
- Pricing, promotions, or shipping cost analysis
- Real-time analytics
- Production automation or integration with Amazon systems

## Roles and Responsibilities

| Role | Responsibility |
|------|----------------|
| Senior Data Product Manager | Project owner, requirements, business sign-off |
| Senior Data Analytics Project Manager | Project planning, phase oversight, quality assurance |
| Senior Python Developer | Source code implementation, module architecture |
| SQL Developer | Database schema, queries, validation |
| Data Quality Engineer | Cleaning rules, outlier flagging, validation |
| Business Intelligence Developer | Excel workbook, dashboard, reporting |
| QA Engineer | Automated testing, reconciliation, defect prevention |
| Technical Documentation Specialist | README, docs, user guides |
| Junior Data Analyst Intern | Executes instructions, verifies results |

## Success Criteria

- All 8 KPIs calculated and reconciled between Excel, SQL, and Python
- Cleaning log records every change with affected row count
- Dashboard has 3 charts with titles, axis labels, and interpretations
- Write-up contains 3 specific, data-backed recommendations
- All 98 automated tests pass
- Raw source file remains unchanged
- Fresh full-project execution succeeds from a clean environment

## Disclaimer

This project is a training case study modeled on an Amazon-style analytics initiative. It is not an official Amazon document and is not affiliated with Amazon.com, Inc.
