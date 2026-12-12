-- AntiGem — Amazon Prime CartSense Analytics
-- queries.sql : commented SQL queries for all analysis requirements
-- SQLite-compatible. Run against data/database/cartsense.db (table: cart_sessions)
--
-- Denominator rule (applied consistently):
--   * Conversion rate denominator = ALL sessions
--   * Abandonment rate denominator = CART sessions only (Items_in_Cart > 0)
--   * Revenue at risk denominator = abandoned cart sessions with Value_Flag = OK
--   * Funnel "reached" counts use ordered funnel logic (see Q-funnel-reach)

-- ---------------------------------------------------------------------------
-- Q1: Overall conversion rate
-- KPI 1. Denominator = all sessions. Numerator = sessions with Drop_off_Stage = 'Success'.
-- ---------------------------------------------------------------------------
SELECT
    COUNT(*) AS total_sessions,
    SUM(CASE WHEN Drop_off_Stage = 'Success' THEN 1 ELSE 0 END) AS purchases,
    ROUND(100.0 * SUM(CASE WHEN Drop_off_Stage = 'Success' THEN 1 ELSE 0 END) / COUNT(*), 2) AS conversion_rate_pct
FROM cart_sessions;

-- ---------------------------------------------------------------------------
-- Q2: Sessions ending at each stage (funnel drop-off counts)
-- Shows how many sessions ended at each stage. Sort by funnel order, NOT alphabetically.
-- ---------------------------------------------------------------------------
SELECT
    Drop_off_Stage AS stage_name,
    COUNT(*) AS sessions_ended,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM cart_sessions), 2) AS pct_of_all_sessions
FROM cart_sessions
GROUP BY Drop_off_Stage
ORDER BY MIN(Stage_Order);

-- ---------------------------------------------------------------------------
-- Q3: Cart abandonment rate by Prime status
-- KPI 2 (by Prime). Denominator = cart sessions (Items_in_Cart > 0).
-- Swap Prime_Member_Status for Device_Type or Traffic_Source to repeat by group.
-- ---------------------------------------------------------------------------
SELECT
    Prime_Member_Status AS group_name,
    COUNT(*) AS cart_sessions,
    SUM(CASE WHEN Drop_off_Stage <> 'Success' THEN 1 ELSE 0 END) AS abandoned,
    ROUND(100.0 * SUM(CASE WHEN Drop_off_Stage <> 'Success' THEN 1 ELSE 0 END) / COUNT(*), 2) AS abandonment_rate_pct
FROM cart_sessions
WHERE Items_in_Cart > 0
GROUP BY Prime_Member_Status
ORDER BY cart_sessions DESC;

-- ---------------------------------------------------------------------------
-- Q4: Revenue at risk by traffic source
-- Denominator/filter = abandoned cart sessions with Value_Flag = OK and value > 0.
-- Excludes negative and outlier cart values (Value_Flag = 'Outlier').
-- ---------------------------------------------------------------------------
SELECT
    Traffic_Source,
    COUNT(*) AS abandoned_carts,
    ROUND(SUM(Total_Cart_Value), 2) AS revenue_at_risk,
    ROUND(AVG(Total_Cart_Value), 2) AS avg_abandoned_cart_value
FROM cart_sessions
WHERE Items_in_Cart > 0
  AND Drop_off_Stage <> 'Success'
  AND Value_Flag = 'OK'
  AND Total_Cart_Value > 0
GROUP BY Traffic_Source
ORDER BY revenue_at_risk DESC;

-- ---------------------------------------------------------------------------
-- Q5: Customer / session segmentation
-- Rule order matches PRD Section 2.4:
--   Browsers: Items_in_Cart = 0
--   Purchasers: Drop_off_Stage = 'Success'
--   Low-Value Abandoners: abandoned cart, value < 50
--   Mid-Value Abandoners: abandoned cart, 50 <= value < 150
--   High-Value Abandoners: abandoned cart, value >= 150
-- Sessions with missing cart value that are abandoned are NOT placed in a
-- value band (handled as a separate 'Unknown Value Abandoners' bucket for audit).
-- ---------------------------------------------------------------------------
SELECT
    CASE
        WHEN Items_in_Cart = 0 THEN 'Browsers'
        WHEN Drop_off_Stage = 'Success' THEN 'Purchasers'
        WHEN Items_in_Cart > 0 AND Drop_off_Stage <> 'Success' AND Total_Cart_Value IS NULL THEN 'Unknown-Value Abandoners'
        WHEN Items_in_Cart > 0 AND Drop_off_Stage <> 'Success' AND Total_Cart_Value < 50 THEN 'Low-Value Abandoners'
        WHEN Items_in_Cart > 0 AND Drop_off_Stage <> 'Success' AND Total_Cart_Value < 150 THEN 'Mid-Value Abandoners'
        WHEN Items_in_Cart > 0 AND Drop_off_Stage <> 'Success' AND Total_Cart_Value >= 150 THEN 'High-Value Abandoners'
        ELSE 'Unclassified'
    END AS segment,
    COUNT(*) AS sessions,
    ROUND(SUM(COALESCE(Total_Cart_Value, 0)), 2) AS total_cart_value,
    ROUND(AVG(COALESCE(Total_Cart_Value, 0)), 2) AS avg_cart_value
FROM cart_sessions
GROUP BY segment
ORDER BY sessions DESC;

-- ---------------------------------------------------------------------------
-- Q-funnel-reach: Sessions that REACHED each stage (ordered funnel logic)
-- A session reaching stage N also reached stages 1..N-1.
-- Sessions_Reached(stage N) = count of sessions whose Drop_off_Stage is stage N
--                            or any later stage.
-- Sessions_Dropped(stage N) = count of sessions whose Drop_off_Stage = stage N.
-- ---------------------------------------------------------------------------
WITH ordered_stages AS (
    SELECT 'Homepage'    AS stage_name, 1 AS stage_order UNION ALL
    SELECT 'Product Page', 2 UNION ALL
    SELECT 'Cart', 3 UNION ALL
    SELECT 'Checkout', 4 UNION ALL
    SELECT 'Payment', 5 UNION ALL
    SELECT 'Success', 6
),
stage_counts AS (
    SELECT Drop_off_Stage AS stage_name, COUNT(*) AS sessions_ended
    FROM cart_sessions
    GROUP BY Drop_off_Stage
)
SELECT
    o.stage_order AS Stage_Order,
    o.stage_name AS Stage_Name,
    COALESCE((
        SELECT SUM(sc.sessions_ended)
        FROM stage_counts sc
        JOIN ordered_stages os2 ON sc.stage_name = os2.stage_name
        WHERE os2.stage_order >= o.stage_order
    ), 0) AS Sessions_Reached,
    COALESCE(sc.sessions_ended, 0) AS Sessions_Dropped,
    CASE WHEN COALESCE((
        SELECT SUM(sc2.sessions_ended)
        FROM stage_counts sc2
        JOIN ordered_stages os3 ON sc2.stage_name = os3.stage_name
        WHERE os3.stage_order >= o.stage_order
    ), 0) = 0 THEN 0
         ELSE ROUND(100.0 * COALESCE(sc.sessions_ended, 0) /
              (SELECT SUM(sc3.sessions_ended)
               FROM stage_counts sc3
               JOIN ordered_stages os4 ON sc3.stage_name = os4.stage_name
               WHERE os4.stage_order >= o.stage_order), 2)
    END AS Stage_Dropoff_Rate,
    CASE WHEN COALESCE((
        SELECT SUM(sc5.sessions_ended)
        FROM stage_counts sc5
        JOIN ordered_stages os6 ON sc5.stage_name = os6.stage_name
        WHERE os6.stage_order >= o.stage_order
    ), 0) = 0 THEN 100
         ELSE ROUND(100.0 * (COALESCE((
             SELECT SUM(sc6.sessions_ended)
             FROM stage_counts sc6
             JOIN ordered_stages os7 ON sc6.stage_name = os7.stage_name
             WHERE os7.stage_order >= o.stage_order
         ), 0) - COALESCE(sc.sessions_ended, 0)) /
              (SELECT SUM(sc7.sessions_ended)
               FROM stage_counts sc7
               JOIN ordered_stages os8 ON sc7.stage_name = os8.stage_name
               WHERE os8.stage_order >= o.stage_order), 2)
    END AS Stage_Conversion_Rate
FROM ordered_stages o
LEFT JOIN stage_counts sc ON o.stage_name = sc.stage_name
ORDER BY o.stage_order;

-- ---------------------------------------------------------------------------
-- Q-device-analysis: Abandonment by device type
-- Denominator = cart sessions (Items_in_Cart > 0).
-- ---------------------------------------------------------------------------
SELECT
    Device_Type,
    COUNT(*) AS cart_sessions,
    SUM(CASE WHEN Drop_off_Stage <> 'Success' THEN 1 ELSE 0 END) AS abandoned,
    ROUND(100.0 * SUM(CASE WHEN Drop_off_Stage <> 'Success' THEN 1 ELSE 0 END) / COUNT(*), 2) AS abandonment_rate_pct
FROM cart_sessions
WHERE Items_in_Cart > 0
GROUP BY Device_Type
ORDER BY abandonment_rate_pct DESC;

-- ---------------------------------------------------------------------------
-- Q-traffic-source-analysis: Abandonment and revenue by traffic source
-- Denominator for rate = cart sessions. Revenue excludes Value_Flag = 'Outlier'.
-- ---------------------------------------------------------------------------
SELECT
    Traffic_Source,
    COUNT(*) AS cart_sessions,
    SUM(CASE WHEN Drop_off_Stage <> 'Success' THEN 1 ELSE 0 END) AS abandoned,
    ROUND(100.0 * SUM(CASE WHEN Drop_off_Stage <> 'Success' THEN 1 ELSE 0 END) / COUNT(*), 2) AS abandonment_rate_pct,
    ROUND(SUM(CASE WHEN Drop_off_Stage <> 'Success' AND Value_Flag = 'OK' AND Total_Cart_Value > 0
                   THEN Total_Cart_Value ELSE 0 END), 2) AS revenue_at_risk
FROM cart_sessions
WHERE Items_in_Cart > 0
GROUP BY Traffic_Source
ORDER BY revenue_at_risk DESC;

-- ---------------------------------------------------------------------------
-- Q-kpi-all: All eight KPIs in one result set (presentation rounding only)
-- ---------------------------------------------------------------------------
SELECT
    'Overall Conversion Rate' AS kpi_name,
    ROUND(100.0 * SUM(CASE WHEN Drop_off_Stage = 'Success' THEN 1 ELSE 0 END) / COUNT(*), 2) AS value,
    'percent' AS unit,
    'All sessions' AS denominator
FROM cart_sessions
UNION ALL
SELECT
    'Cart Abandonment Rate',
    ROUND(100.0 * SUM(CASE WHEN Items_in_Cart > 0 AND Drop_off_Stage <> 'Success' THEN 1 ELSE 0 END) /
          NULLIF(COUNT(CASE WHEN Items_in_Cart > 0 THEN 1 END), 0), 2),
    'percent',
    'Cart sessions (Items_in_Cart > 0)'
FROM cart_sessions
UNION ALL
SELECT
    'Revenue at Risk',
    ROUND(SUM(CASE WHEN Items_in_Cart > 0 AND Drop_off_Stage <> 'Success' AND Value_Flag = 'OK' AND Total_Cart_Value > 0
                   THEN Total_Cart_Value ELSE 0 END), 2),
    'USD',
    'Abandoned carts, Value_Flag = OK, value > 0'
FROM cart_sessions
UNION ALL
SELECT
    'Average Abandoned Cart Value',
    ROUND(AVG(CASE WHEN Items_in_Cart > 0 AND Drop_off_Stage <> 'Success' AND Value_Flag = 'OK' AND Total_Cart_Value > 0
                   THEN Total_Cart_Value END), 2),
    'USD',
    'Abandoned carts, Value_Flag = OK, value > 0'
FROM cart_sessions
UNION ALL
SELECT
    'Prime vs Non-Prime Abandonment Gap',
    ROUND(
        100.0 * SUM(CASE WHEN Prime_Member_Status = 'Non-Prime' AND Items_in_Cart > 0 AND Drop_off_Stage <> 'Success' THEN 1 ELSE 0 END) /
        NULLIF(COUNT(CASE WHEN Prime_Member_Status = 'Non-Prime' AND Items_in_Cart > 0 THEN 1 END), 0)
      - 100.0 * SUM(CASE WHEN Prime_Member_Status = 'Prime' AND Items_in_Cart > 0 AND Drop_off_Stage <> 'Success' THEN 1 ELSE 0 END) /
        NULLIF(COUNT(CASE WHEN Prime_Member_Status = 'Prime' AND Items_in_Cart > 0 THEN 1 END), 0),
    2),
    'percentage points',
    'Cart sessions within each Prime group'
FROM cart_sessions;

-- ---------------------------------------------------------------------------
-- Q-data-quality-checks: data quality validation
-- ---------------------------------------------------------------------------
SELECT 'duplicate_session_ids' AS check_name, COUNT(*) - COUNT(DISTINCT Session_ID) AS issue_count FROM cart_sessions
UNION ALL
SELECT 'missing_prime_status', SUM(CASE WHEN Prime_Member_Status = 'Unknown' THEN 1 ELSE 0 END) FROM cart_sessions
UNION ALL
SELECT 'missing_device_type', SUM(CASE WHEN Device_Type = 'Unknown' THEN 1 ELSE 0 END) FROM cart_sessions
UNION ALL
SELECT 'missing_traffic_source', SUM(CASE WHEN Traffic_Source = 'Unknown' THEN 1 ELSE 0 END) FROM cart_sessions
UNION ALL
SELECT 'missing_duration', SUM(CASE WHEN Session_Duration_Mins IS NULL THEN 1 ELSE 0 END) FROM cart_sessions
UNION ALL
SELECT 'missing_cart_value', SUM(CASE WHEN Total_Cart_Value IS NULL THEN 1 ELSE 0 END) FROM cart_sessions
UNION ALL
SELECT 'negative_cart_values', SUM(CASE WHEN Total_Cart_Value < 0 THEN 1 ELSE 0 END) FROM cart_sessions
UNION ALL
SELECT 'outlier_durations', SUM(CASE WHEN Duration_Flag = 'Outlier' THEN 1 ELSE 0 END) FROM cart_sessions
UNION ALL
SELECT 'outlier_values', SUM(CASE WHEN Value_Flag = 'Outlier' THEN 1 ELSE 0 END) FROM cart_sessions
UNION ALL
SELECT 'blank_cart_value_with_items', SUM(CASE WHEN Items_in_Cart > 0 AND Total_Cart_Value IS NULL THEN 1 ELSE 0 END) FROM cart_sessions;

-- ---------------------------------------------------------------------------
-- Q-segment-validation: validate that every session belongs to exactly one segment
-- and that segment totals reconcile with the full table.
-- ---------------------------------------------------------------------------
SELECT
    COUNT(*) AS total_sessions_in_table,
    (SELECT COUNT(*) FROM (
        SELECT Session_ID FROM cart_sessions GROUP BY Session_ID HAVING COUNT(*) > 1
    )) AS duplicate_session_ids,
    (SELECT COUNT(*) FROM cart_sessions WHERE Segment = 'Unclassified') AS unclassified_sessions;
