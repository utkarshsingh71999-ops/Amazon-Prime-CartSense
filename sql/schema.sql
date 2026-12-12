-- AntiGem — Amazon Prime CartSense Analytics
-- schema.sql : SQLite schema for the cleaned cart_sessions table
-- SQLite-compatible. Only uses standard types: TEXT, INTEGER, REAL.

-- Run once to create the database table before loading cleaned data.
-- Example: sqlite3 data/database/cartsense.db < sql/schema.sql

DROP TABLE IF EXISTS cart_sessions;

CREATE TABLE cart_sessions (
    Session_ID            TEXT    PRIMARY KEY,
    User_ID               TEXT    NOT NULL,
    Session_Date          TEXT    NOT NULL,        -- stored as YYYY-MM-DD
    Prime_Member_Status   TEXT    NOT NULL,        -- Prime / Non-Prime / Unknown
    Device_Type           TEXT    NOT NULL,        -- Mobile App / Mobile Web / Desktop / Tablet / Unknown
    Traffic_Source        TEXT    NOT NULL,        -- Direct / Organic Search / Paid Search / Email / Social Media / Affiliate / Unknown
    Session_Duration_Mins REAL,                    -- NULL if missing (preserved)
    Items_in_Cart         INTEGER NOT NULL,        -- 0..12 realistically
    Total_Cart_Value      REAL,                    -- NULL if missing (preserved); never negative after cleaning
    Drop_off_Stage        TEXT    NOT NULL,        -- Homepage / Product Page / Cart / Checkout / Payment / Success

    -- Cleaning flags
    Duration_Flag         TEXT    NOT NULL DEFAULT 'OK',   -- OK / Outlier
    Value_Flag            TEXT    NOT NULL DEFAULT 'OK',   -- OK / Outlier
    Value_Missing         INTEGER NOT NULL DEFAULT 0,      -- 1 if items>0 and cart value missing

    -- Funnel / segmentation helpers
    Stage_Order           INTEGER NOT NULL,                -- 1..6 per funnel order
    Is_Cart_Session       INTEGER NOT NULL,                -- 1 if Items_in_Cart > 0
    Is_Abandoned          INTEGER NOT NULL,                -- 1 if cart session and not Success
    Segment               TEXT    NOT NULL                 -- Browsers / Purchasers / Low-Value Abandoners / Mid-Value Abandoners / High-Value Abandoners
);

-- Indexes for common query patterns
CREATE INDEX idx_cart_sessions_stage ON cart_sessions(Drop_off_Stage);
CREATE INDEX idx_cart_sessions_prime ON cart_sessions(Prime_Member_Status);
CREATE INDEX idx_cart_sessions_device ON cart_sessions(Device_Type);
CREATE INDEX idx_cart_sessions_source ON cart_sessions(Traffic_Source);
CREATE INDEX idx_cart_sessions_segment ON cart_sessions(Segment);
CREATE INDEX idx_cart_sessions_date ON cart_sessions(Session_Date);
