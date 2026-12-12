# Data Dictionary — Amazon Prime CartSense Analytics

## Source File

**File:** `data/raw/prime_cart_sessions.csv` (original source, never modified)

- **Rows:** 1,000
- **Columns:** 10
- **Grain:** one row per shopping session
- **Period:** October 1–31, 2025

## Column Definitions

| Column | Type | Description | Expected Values / Notes |
|--------|------|-------------|------------------------|
| Session_ID | Text | Unique ID for each session | Format S + 6 digits. Should be unique. 15 duplicates found and removed during cleaning. |
| User_ID | Text | Identifier of the shopper | One user can have several sessions (540 unique users across 1,000 sessions). |
| Session_Date | Date | Date of the session | 1 to 31 Oct 2025. Mixed formats in raw file: YYYY-MM-DD (980 rows) and MM/DD/YYYY (20 rows). Standardized to YYYY-MM-DD during cleaning. |
| Prime_Member_Status | Text | Whether the user is a Prime member | Prime, Non-Prime. Raw file contains casing variants (`prime`, `non-prime`) and blanks (11). Standardized during cleaning; blanks become `Unknown`. |
| Device_Type | Text | Device used for the session | Mobile App, Mobile Web, Desktop, Tablet. Raw file contains casing variants (`desktop`, `mobile app`), extra spaces, and blanks (20). Standardized during cleaning; blanks become `Unknown`. |
| Traffic_Source | Text | How the user arrived | Direct, Organic Search, Paid Search, Email, Social Media, Affiliate. Raw file contains uppercase variants, extra spaces, and blanks (41). Standardized during cleaning; blanks become `Unknown`. |
| Session_Duration_Mins | Number | Length of the session in minutes | Realistic range ~0.2 to 60. Raw range 0.4–683. Six sessions exceed 180 minutes and are flagged as duration outliers. Missing values (31) preserved as blank. |
| Items_in_Cart | Integer | Items in the cart at session end | 0 means nothing was added. Realistic range 0–12. Three sessions have 55, 80, 120 items and are flagged as value outliers. |
| Total_Cart_Value | Number (USD) | Value of items in the cart | 0 if no items. Never negative after cleaning. Raw range −$59.97 to $25,000. Three negative values and five values >$1,000 flagged as outliers. Eighteen cart sessions with items>0 have blank values, tracked via `Value_Missing`. |
| Drop_off_Stage | Text | Last funnel stage reached | Homepage, Product Page, Cart, Checkout, Payment, Success. Raw file contains lowercase variants. Standardized during cleaning. |

## Derived Columns (Added During Cleaning)

| Column | Type | Description |
|--------|------|-------------|
| Duration_Flag | Text | `Outlier` if Session_Duration_Mins > 180, otherwise `OK`. Missing durations are `OK`. |
| Value_Flag | Text | `Outlier` if Total_Cart_Value < 0, > $1,000, or Items_in_Cart > 20, otherwise `OK`. Missing values depend only on items>20. |
| Value_Missing | Integer | 1 if Items_in_Cart > 0 and Total_Cart_Value is blank, otherwise 0. |
| Stage_Order | Integer | 1–6 per funnel order: Homepage=1, Product Page=2, Cart=3, Checkout=4, Payment=5, Success=6. |
| Is_Cart_Session | Integer | 1 if Items_in_Cart > 0, otherwise 0. |
| Is_Abandoned | Integer | 1 if cart session (Items_in_Cart > 0) and Drop_off_Stage <> Success, otherwise 0. |
| Segment | Text | One of: Browsers, Purchasers, Low-Value Abandoners, Mid-Value Abandoners, High-Value Abandoners, Unknown-Value Abandoners. |

## Funnel Order

| Stage Order | Stage Name | Meaning |
|-------------|------------|---------|
| 1 | Homepage | Left after landing |
| 2 | Product Page | Viewed a product, then left |
| 3 | Cart | Added items, then left |
| 4 | Checkout | Started checkout, then left |
| 5 | Payment | Reached payment, then left |
| 6 | Success | Purchase completed |

## Data Quality Issues Found in Raw File

| Issue | Count | Column(s) | Handling |
|-------|-------|-----------|----------|
| Duplicate Session_ID | 15 records | Session_ID | Removed exact duplicates (kept first occurrence) |
| Missing categorical | 10 | Prime_Member_Status | Replaced with `Unknown` |
| Missing categorical | 20 | Device_Type | Replaced with `Unknown` |
| Missing categorical | 41 | Traffic_Source | Replaced with `Unknown` |
| Missing numerical | 31 | Session_Duration_Mins | Preserved as blank (NaN) |
| Missing numerical | 18 | Total_Cart_Value | Preserved as blank (NaN); flagged via Value_Missing if items>0 |
| Mixed date formats | 20 | Session_Date | MM/DD/YYYY converted to YYYY-MM-DD |
| Inconsistent casing/spacing | 64 | Prime, Device, Source, Stage | Standardized to canonical PRD values |
| Extreme duration | 6 | Session_Duration_Mins | >180 min; flagged as `Duration_Flag=Outlier` |
| Negative cart value | 3 | Total_Cart_Value | Flagged as `Value_Flag=Outlier` |
| Extreme cart value | 5 | Total_Cart_Value | >$1,000; flagged as `Value_Flag=Outlier` |
| Unrealistic item count | 3 | Items_in_Cart | >20 items; flagged as `Value_Flag=Outlier` |

## Cleaned Output

**File:** `data/processed/cleaned_sessions.csv`

- **Rows:** 985 (1,000 − 15 duplicates)
- **Columns:** 17 (10 original + 7 derived)
- Missing numerical values preserved as blank; outliers flagged but not deleted.
