# Business Rules — Amazon Prime CartSense Analytics

All business rules are derived from the Product Requirements Document (PRD) `Amazon_Prime_Cart_Abandonment_PRD.docx`, Sections 2.3, 2.4, and 4. Rules are implemented in `src/analytics/kpis.py`, `src/analytics/segmentation.py`, `src/cleaning/clean.py`, and `sql/queries.sql`.

## KPI Definitions (PRD Section 2.3)

### KPI 1 — Overall Conversion Rate

- **Formula:** Success sessions ÷ all sessions
- **Denominator:** ALL sessions (985), including browsers with empty carts
- **Numerator:** Sessions with `Drop_off_Stage = 'Success'` (332)
- **Result:** 33.71%
- **Exclusions:** None

### KPI 2 — Cart Abandonment Rate

- **Formula:** Abandoned cart sessions ÷ cart sessions
- **Denominator:** CART sessions only — `Items_in_Cart > 0` (668). Browser sessions (`Items_in_Cart = 0`) are EXCLUDED from the denominator.
- **Numerator:** Cart sessions with `Drop_off_Stage <> 'Success'` (336)
- **Result:** 50.30%
- **Exclusions:** Browser sessions excluded from denominator

### KPI 3 — Funnel Drop-off Rate per Stage

- **Formula:** Sessions ending at a stage ÷ sessions that reached that stage
- **Denominator:** Sessions reached per stage (ordered funnel logic)
- **Numerator:** Sessions dropped at that stage
- **Funnel order:** Homepage → Product Page → Cart → Checkout → Payment → Success
- **Validation:** Sessions_Reached must be non-increasing across stages (validated: True)
- **Note:** Sessions reaching a stage also reached all earlier stages. Do not mistake sessions ending at a stage as the number reaching that stage.

### KPI 4 — Checkout & Payment Abandonment

- **Formula:** Sessions ending at Checkout or Payment ÷ sessions reaching Checkout
- **Denominator:** Sessions with `Stage_Order >= 4` (reached Checkout or later) (490)
- **Numerator:** Sessions with `Drop_off_Stage IN ('Checkout', 'Payment')` (158)
- **Result:** 32.24%
- **Exclusions:** Sessions that dropped before Checkout

### KPI 5 — Average Abandoned Cart Value

- **Formula:** Mean Total_Cart_Value for abandoned carts
- **Denominator:** Abandoned cart sessions with valid cart value (`Value_Flag = 'OK'`, `Total_Cart_Value` not missing, `Total_Cart_Value > 0`) (320)
- **Numerator:** Sum of Total_Cart_Value for valid abandoned carts ($22,743.88)
- **Result:** $71.07
- **Exclusions:** `Value_Flag = 'Outlier'` (negative, >$1,000, >20 items), missing cart values (`Value_Missing = 1`), value ≤ 0

### KPI 6 — Revenue at Risk

- **Formula:** Sum of Total_Cart_Value for abandoned carts
- **Denominator/filter:** Abandoned cart sessions with valid cart value (`Value_Flag = 'OK'`, value > 0, not missing) (320)
- **Result:** $22,743.88
- **Exclusions:** `Value_Flag = 'Outlier'`, missing cart values, value ≤ 0

### KPI 7 — Prime vs Non-Prime Abandonment Gap

- **Formula:** Non-Prime abandonment rate − Prime abandonment rate
- **Denominator:** Cart sessions within each Prime group (Prime: 398, Non-Prime: 262)
- **Numerator:** Abandoned cart sessions per group (Prime: 172, Non-Prime: 161)
- **Prime rate:** 43.22% | **Non-Prime rate:** 61.45%
- **Result:** 18.23 percentage points
- **Exclusions:** Browser sessions excluded from each group's denominator

### KPI 8 — Average Session Duration by Outcome

- **Formula:** Mean Session_Duration_Mins for Success vs abandoned sessions
- **Denominator:** Sessions with non-missing duration per outcome group
- **Success:** 22.55 min (320 sessions with valid duration)
- **Abandoned:** 11.98 min (325 sessions with valid duration)
- **Exclusions:** Sessions with missing duration excluded from averages
- **Outlier-excluded:** Success 16.88 min (317 sessions), Abandoned 10.89 min (324 sessions)

## Segmentation Rules (PRD Section 2.4)

| Segment | Rule | Priority |
|---------|------|----------|
| Browsers | `Items_in_Cart = 0` | 1 |
| Purchasers | `Drop_off_Stage = 'Success'` | 2 |
| Low-Value Abandoners | Abandoned cart, `Total_Cart_Value < $50` | 3 |
| Mid-Value Abandoners | Abandoned cart, `$50 ≤ Total_Cart_Value < $150` | 4 |
| High-Value Abandoners | Abandoned cart, `Total_Cart_Value ≥ $150` | 5 |

- Sessions with missing cart value that are abandoned → `Unknown-Value Abandoners` (audit bucket, NOT classified as $0 Low-Value)
- Segment order is evaluated sequentially; a session matches only the first applicable rule
- Session-level segmentation is distinct from unique customer-level reporting (one user can have multiple sessions)

## Cleaning Rules (PRD Section 4)

| Rule | Threshold | Action |
|------|-----------|--------|
| Duplicate removal | Exact Session_ID duplicates | Remove, keep first occurrence (15 removed, 0 conflicting) |
| Duration outlier | > 180 minutes | Flag `Duration_Flag = 'Outlier'` (6 sessions), never delete |
| Value outlier | Value < 0 or > $1,000 or items > 20 | Flag `Value_Flag = 'Outlier'` (11 sessions), never delete |
| Value missing | Items > 0 and cart value blank | Flag `Value_Missing = 1` (18 sessions), exclude from value calcs only |
| Missing categorical | Blank Prime/Device/Source/Stage | Replace with `Unknown` |
| Missing numerical | Blank duration/cart value | Preserve as blank (NaN), never fill with 0 |
| Date formats | MM/DD/YYYY in raw file | Convert to YYYY-MM-DD |
| Text standardization | Casing variants, extra spaces | Standardize to canonical PRD values |

## Rounding Policy

- Percentages rounded to 2 decimals for presentation only
- Full precision preserved in all underlying calculations
- Denominators consistent across Python, SQL, and Excel
- No calculated KPI results are hardcoded

## Disclaimer

All findings describe observed associations in the October 2025 data. No causation is claimed from descriptive observational data. This is a training case study, not an official Amazon system.
