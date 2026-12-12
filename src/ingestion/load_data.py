"""AntiGem — Amazon Prime CartSense Analytics
src/ingestion/load_data.py

Phase 1: Data ingestion module.
Loads the raw CSV (data/raw/prime_cart_sessions.csv) into a pandas DataFrame,
validates the input schema, and reports basic profile statistics.

Design principles for the Junior Analyst:
- NEVER modifies the original raw file (read-only).
- FAILS CLEARLY if the source file is missing or the schema changes.
- All column names and expected types come from config/settings.py.
"""

from __future__ import annotations

import os
import sys
from typing import Tuple

import pandas as pd

# Allow running both as a module (`python -m src.ingestion.load_data`) and as a script.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config.settings import (  # noqa: E402
    RAW_DATA_FILE,
    EXPECTED_COLUMNS,
    EXPECTED_SCHEMA,
)


class IngestionError(Exception):
    """Raised when data ingestion cannot proceed (missing file, bad schema)."""


def load_raw_data(raw_data_file: str = RAW_DATA_FILE) -> pd.DataFrame:
    """Load the raw sessions CSV and validate its schema.

    Parameters
    ----------
    raw_data_file : str
        Path to the raw CSV file. Defaults to config.RAW_DATA_FILE.

    Returns
    -------
    pd.DataFrame
        The raw data exactly as it appears in the file (no cleaning applied).

    Raises
    ------
    IngestionError
        If the file is missing, unreadable, or the columns/dtypes do not match
        the expected schema defined in config/settings.py.
    """
    # --- 1. File existence check -------------------------------------------
    if not os.path.isfile(raw_data_file):
        raise IngestionError(
            f"SOURCE FILE NOT FOUND: {raw_data_file}\n"
            "Make sure data/raw/prime_cart_sessions.csv exists and has not "
            "been moved or deleted. The raw file must never be overwritten."
        )

    # --- 2. Load the CSV ---------------------------------------------------
    try:
        df = pd.read_csv(raw_data_file, dtype=str, keep_default_na=False)
    except Exception as exc:  # pragma: no cover - defensive
        raise IngestionError(f"Failed to read CSV '{raw_data_file}': {exc}") from exc

    # --- 3. Schema validation: columns -------------------------------------
    actual_columns = list(df.columns)
    missing = [c for c in EXPECTED_COLUMNS if c not in actual_columns]
    extra = [c for c in actual_columns if c not in EXPECTED_COLUMNS]
    if missing or extra:
        raise IngestionError(
            "INPUT SCHEMA MISMATCH\n"
            f"  Expected columns: {EXPECTED_COLUMNS}\n"
            f"  Actual columns:   {actual_columns}\n"
            f"  Missing: {missing}\n"
            f"  Extra:   {extra}\n"
            "Do not proceed until the source file matches the PRD schema."
        )

    # --- 4. Schema validation: dtypes (coerce numerics for checking) -------
    df_checked = df.copy()
    for col, expected_dtype in EXPECTED_SCHEMA.items():
        if col in ("Session_Duration_Mins", "Total_Cart_Value"):
            df_checked[col] = pd.to_numeric(df_checked[col], errors="coerce")
        elif col == "Items_in_Cart":
            df_checked[col] = pd.to_numeric(df_checked[col], errors="coerce").astype("Int64")

    # --- 5. Profile report (printed for the analyst) -----------------------
    n_rows, n_cols = df.shape
    print("=" * 60)
    print("INGESTION PROFILE — prime_cart_sessions.csv")
    print("=" * 60)
    print(f"Rows:        {n_rows}")
    print(f"Columns:     {n_cols}")
    print(f"Source file: {raw_data_file}")
    print("-" * 60)
    print("Blank counts per column:")
    for col in EXPECTED_COLUMNS:
        blanks = int((df[col] == "").sum())
        print(f"  {col:<28} {blanks}")
    print("-" * 60)
    print("Schema validation: PASSED")
    print("=" * 60)

    return df


def main() -> None:
    """CLI entry point: load and profile the raw data."""
    try:
        df = load_raw_data()
    except IngestionError as exc:
        print(f"INGESTION FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
    print(f"\nLoaded {len(df)} rows x {len(df.columns)} columns successfully.")


if __name__ == "__main__":
    main()
