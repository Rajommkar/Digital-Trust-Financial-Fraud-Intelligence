"""Unit and integration checks for Phase 2 & Phase 3 code."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from src.ingestion.run_sql_analytics import parse_named_queries
from src.preprocessing.clean_data import (
    CORE_ID_COLS,
    CORE_TX_COLS,
    build_proxy_account_id,
    clean_identity,
    clean_transactions,
    derive_temporal_columns,
)


def _sample_raw_tx() -> pd.DataFrame:
    """Build a minimal valid raw transaction DataFrame with all CORE_TX_COLS."""
    base = {col: [np.nan, np.nan, np.nan] for col in CORE_TX_COLS}
    base.update({
        "TransactionID": [101, 102, 102],  # includes duplicate ID 102
        "isFraud": [0, 1, 1],
        "TransactionDT": [86400, 90000, 90000],  # day 1 hour 0, day 1 hour 1
        "TransactionAmt": [50.0, 120.5, 120.5],
        "ProductCD": ["W", " C ", "C"],
        "card1": [1000, 2000, 2000],
        "addr1": [325.0, np.nan, np.nan],
        "P_emaildomain": [np.nan, np.nan, np.nan],  # all-NaN edge case
        "R_emaildomain": [np.nan, np.nan, np.nan],  # all-NaN edge case
    })
    return pd.DataFrame(base)


def _sample_raw_id() -> pd.DataFrame:
    """Build a minimal valid raw identity DataFrame with all CORE_ID_COLS."""
    base = {col: [np.nan, np.nan] for col in CORE_ID_COLS}
    base.update({
        "TransactionID": [101, 999],  # 999 is an orphan
        "DeviceType": [np.nan, np.nan],  # all-NaN edge case
        "DeviceInfo": ["Windows", "OrphanDevice"],
    })
    return pd.DataFrame(base)


def test_build_proxy_account_id_handles_nulls_and_truncation():
    df = pd.DataFrame({
        "card1": [1234, 5678],
        "addr1": [325.0, np.nan],
        "P_emaildomain": [" Gmail.COM ", "x" * 200],
    })
    res = build_proxy_account_id(df)
    assert res.iloc[0] == "1234_325_gmail.com"
    assert res.iloc[1].startswith("5678_UNK_")
    assert len(res.iloc[1]) == 128


def test_derive_temporal_columns():
    df = pd.DataFrame({"TransactionDT": [86400, 86400 + 3600 * 15]})
    res = derive_temporal_columns(df)
    assert list(res["tx_day"]) == [1, 1]
    assert list(res["tx_hour"]) == [0, 15]


def test_clean_transactions_dedup_invalid_and_all_nan_strings():
    raw = _sample_raw_tx()
    # Add an invalid non-positive amount row
    invalid_row = raw.iloc[[0]].copy()
    invalid_row["TransactionID"] = 103
    invalid_row["TransactionAmt"] = -10.0
    raw = pd.concat([raw, invalid_row], ignore_index=True)

    proxy_df, tx_df = clean_transactions(raw)
    assert len(tx_df) == 2
    assert set(tx_df["transaction_id"]) == {101, 102}
    assert len(proxy_df) == 2
    assert tx_df.loc[tx_df["transaction_id"] == 102, "product_cd"].iloc[0] == "C"


def test_clean_identity_filters_orphans_and_handles_all_nan():
    raw_id = _sample_raw_id()
    cleaned = clean_identity(raw_id, valid_transaction_ids={101, 102})
    assert len(cleaned) == 1
    assert cleaned["transaction_id"].iloc[0] == 101


def test_parse_named_sql_queries_finds_all_8():
    sql_text = Path("sql/analytical_queries.sql").read_text(encoding="utf-8")
    queries = parse_named_queries(sql_text)
    assert len(queries) == 8
    assert queries[0][0].startswith("Q1:")
    assert queries[-1][0].startswith("Q8:")
