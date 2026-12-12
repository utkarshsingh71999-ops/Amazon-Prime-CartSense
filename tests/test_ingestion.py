"""AntiGem — Amazon Prime CartSense Analytics
tests/test_ingestion.py

Phase 1 tests: data ingestion.
Validates file existence, input schema, and row counts.
"""

import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ingestion.load_data import (  # noqa: E402
    IngestionError,
    EXPECTED_COLUMNS,
    load_raw_data,
)

RAW_FILE = "data/raw/prime_cart_sessions.csv"


def test_raw_file_exists():
    """The raw source file must exist."""
    assert os.path.isfile(RAW_FILE), f"Raw source file missing: {RAW_FILE}"


def test_load_returns_dataframe():
    """load_raw_data should return a pandas DataFrame."""
    df = load_raw_data()
    assert isinstance(df, pd.DataFrame)


def test_row_count():
    """Raw file must contain 1,000 rows."""
    df = load_raw_data()
    assert len(df) == 1000


def test_column_schema():
    """Columns must match the PRD schema exactly."""
    df = load_raw_data()
    assert list(df.columns) == EXPECTED_COLUMNS


def test_no_extra_or_missing_columns():
    """No columns may be added or removed from the source."""
    df = load_raw_data()
    assert set(df.columns) == set(EXPECTED_COLUMNS)


def test_missing_file_raises_clear_error():
    """A missing source file must raise IngestionError with a clear message."""
    with pytest.raises(IngestionError):
        load_raw_data("data/raw/does_not_exist.csv")
