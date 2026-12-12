# AntiGem — Amazon Prime CartSense Analytics
# Project configuration and constants.
# Edit here if you move folders or change thresholds.

import os

# ---------------------------------------------------------------------------
# Paths (resolve relative to this file so the project works from any machine)
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RAW_DATA_FILE = os.path.join(PROJECT_ROOT, "data", "raw", "prime_cart_sessions.csv")
PROCESSED_DATA_FILE = os.path.join(PROJECT_ROOT, "data", "processed", "cleaned_sessions.csv")
DB_FILE = os.path.join(PROJECT_ROOT, "data", "database", "cartsense.db")
EXCEL_REPORT = os.path.join(PROJECT_ROOT, "outputs", "excel", "CartSense_Analytics_Report.xlsx")
EXECUTIVE_SUMMARY = os.path.join(PROJECT_ROOT, "outputs", "reports", "executive_summary.md")
CLEANING_LOG = os.path.join(PROJECT_ROOT, "outputs", "logs", "cleaning_log.csv")
VALIDATION_REPORT = os.path.join(PROJECT_ROOT, "outputs", "reports", "validation_report.md")

# ---------------------------------------------------------------------------
# Funnel definition (exact PRD order — do not change)
# ---------------------------------------------------------------------------
FUNNEL_STAGES = [
    "Homepage",
    "Product Page",
    "Cart",
    "Checkout",
    "Payment",
    "Success",
]
FUNNEL_ORDER = {stage: idx + 1 for idx, stage in enumerate(FUNNEL_STAGES)}

# ---------------------------------------------------------------------------
# Cleaning thresholds (PRD Section 4 / Excel helper-column rules)
# ---------------------------------------------------------------------------
DURATION_OUTLIER_MINS = 180          # Duration_Flag = Outlier if duration > 180
VALUE_MAX = 1000.0                   # Value_Flag = Outlier if value > 1000
VALUE_MIN = 0.0                      # Value_Flag = Outlier if value < 0
ITEMS_MAX = 20                       # Value_Flag = Outlier if items > 20
ITEMS_MIN = 0

# Segmentation thresholds (PRD Section 2.4)
SEGMENT_LOW_MAX = 50.0               # Low-Value: value < 50
SEGMENT_MID_MAX = 150.0              # Mid-Value: 50 <= value < 150
# High-Value: value >= 150

# ---------------------------------------------------------------------------
# Expected input schema (column name -> expected pandas dtype)
# ---------------------------------------------------------------------------
EXPECTED_SCHEMA = {
    "Session_ID": "object",
    "User_ID": "object",
    "Session_Date": "object",
    "Prime_Member_Status": "object",
    "Device_Type": "object",
    "Traffic_Source": "object",
    "Session_Duration_Mins": "float64",
    "Items_in_Cart": "int64",
    "Total_Cart_Value": "float64",
    "Drop_off_Stage": "object",
}

EXPECTED_COLUMNS = list(EXPECTED_SCHEMA.keys())

# ---------------------------------------------------------------------------
# Categorical standard values (after cleaning)
# ---------------------------------------------------------------------------
VALID_PRIME_STATUS = ["Prime", "Non-Prime", "Unknown"]
VALID_DEVICE_TYPES = ["Mobile App", "Mobile Web", "Desktop", "Tablet", "Unknown"]
VALID_TRAFFIC_SOURCES = [
    "Direct",
    "Organic Search",
    "Paid Search",
    "Email",
    "Social Media",
    "Affiliate",
    "Unknown",
]
VALID_STAGES = FUNNEL_STAGES + ["Unknown"]

# Missing-value placeholder for categorical columns
MISSING_CATEGORY = "Unknown"
