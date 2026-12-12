# Business Recommendations — Amazon Prime CartSense Analytics

All findings are calculated from the cleaned October 2025 dataset (data/processed/cleaned_sessions.csv). No figures are invented. No causation is claimed from descriptive observational data.

**Total revenue at risk:** $22,743.88

---

## 1. Close the Prime–Non-Prime abandonment gap

**Finding:** Non-Prime members abandon 61.5% of cart sessions versus 43.2% for Prime members — a 18.23 percentage-point gap on 262 Non-Prime cart sessions (161 abandoned).

**Business impact:** If Non-Prime cart sessions converted at the Prime rate, roughly 48 fewer carts would be abandoned. At the average abandoned cart value ($71.07), that is approximately $3,395.51 in recoverable revenue per month (associative estimate only).

**Reason:** Non-Prime cart sessions abandon measurably more often than Prime cart sessions. This is an observed association in the October 2025 data; it does not by itself prove Prime membership causes lower abandonment.

**Suggested action:** Test a Prime trial or free-shipping incentive banner at checkout specifically for high-intent Non-Prime cart sessions (Items_in_Cart > 0), then measure whether the abandonment gap narrows in a controlled A/B test.

**Relevant group:** Non-Prime cart sessions (262 sessions; 161 abandoned)

---

## 2. Reduce drop-off at the Cart stage (largest funnel leak)

**Finding:** The Cart stage has the highest drop-off rate in the funnel at 26.6% — 178 of 668 sessions that reached Cart left without proceeding to Checkout.

**Business impact:** Cart is a high-intent stage (items already added). Reducing the Cart-stage drop-off rate by even 5 percentage points would retain roughly 33 additional sessions reaching Checkout per month, directly increasing completed purchases and revenue.

**Reason:** Sessions that reach Cart have already demonstrated purchase intent by adding items, yet over a quarter leave before Checkout. This points to friction at the cart-to-checkout transition (e.g., unexpected costs, forced login, or a clunky cart UI). This is an observational association, not a proven cause.

**Suggested action:** Run a checkout-friction audit on the Cart page: surface shipping costs early, offer guest checkout, and simplify the cart-to-checkout button flow. Measure Cart-stage drop-off before and after the change.

**Relevant group:** Cart-stage abandoners (178 sessions dropped at Cart; 668 reached Cart)

---

## 3. Prioritize High-Value Abandoners for revenue recovery

**Finding:** High-Value Abandoners are only 2.7% of all sessions (27 sessions) but represent approximately $5,222.99 of valid cart value at risk — about 23% of the $22,743.88 total revenue at risk from abandoned carts.

**Business impact:** A small number of high-value sessions carry a disproportionate share of the revenue at risk ($22,743.88 total). Recovering even a fraction of these carts yields outsized returns compared with broad, low-value campaigns.

**Reason:** High-value carts ($150+) are abandoned less often in count but contribute the most dollars left behind. Targeting them is efficient because the revenue-per-recovered-cart is much higher than for Low-Value abandoners. This is an observed pattern, not a guarantee that outreach will convert them.

**Suggested action:** Launch a targeted save campaign for High-Value Abandoners: automated cart-reminder email/SMS within 24 hours with a limited-time incentive, plus a sales outreach flag for carts above $500. Track recovered revenue as the success metric.

**Relevant group:** High-Value Abandoners (27 sessions; $5,222.99 valid cart value at risk)

---
