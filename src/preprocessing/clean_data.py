"""Reusable data cleaning and standardization functions for IEEE-CIS.

Produces:
1. Normalised `proxy_accounts` table
2. Cleaned `transactions` table (core + behavioural C/D/M columns)
3. Cleaned `transaction_identity` table
4. Parquet files in `data/processed/` for fast downstream analytics & ML
"""

from __future__ import annotations

import logging
from pathlib import Path
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

RAW_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")

CORE_TX_COLS = [
    "TransactionID", "isFraud", "TransactionDT", "TransactionAmt", "ProductCD",
    "card1", "card2", "card3", "card4", "card5", "card6",
    "addr1", "addr2", "dist1", "dist2", "P_emaildomain", "R_emaildomain",
    "C1", "C2", "C4", "C5", "C6", "C8", "C11", "C13", "C14",
    "D1", "D2", "D4", "D10", "D15",
    "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9",
]

CORE_ID_COLS = [
    "TransactionID", "DeviceType", "DeviceInfo",
    "id_12", "id_15", "id_16", "id_28", "id_29",
    "id_30", "id_31", "id_33", "id_34",
    "id_35", "id_36", "id_37", "id_38",
]


def build_proxy_account_id(df: pd.DataFrame) -> pd.Series:
    """Create a deterministic proxy account identifier from card1, addr1, and P_emaildomain."""
    card1_str = df["card1"].fillna(-1).astype(int).astype(str)
    addr1_str = (
        df["addr1"]
        .apply(lambda x: str(int(x)) if pd.notna(x) else "UNK")
    )
    email_str = (
        df["P_emaildomain"]
        .fillna("unknown")
        .astype(str)
        .str.strip()
        .str.lower()
    )
    proxy_id = card1_str + "_" + addr1_str + "_" + email_str
    return proxy_id.str.slice(0, 128)


def derive_temporal_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Derive integer day and hour-of-day from relative TransactionDT seconds."""
    out = df.copy()
    out["tx_day"] = (out["TransactionDT"] // 86400).astype("int32")
    out["tx_hour"] = ((out["TransactionDT"] // 3600) % 24).astype("int16")
    return out


def clean_transactions(tx_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Validate and clean raw transaction DataFrame into (proxy_accounts_df, transactions_df)."""
    missing_cols = [c for c in CORE_TX_COLS if c not in tx_df.columns]
    if missing_cols:
        raise ValueError(f"Missing expected transaction columns: {missing_cols}")

    df = tx_df[CORE_TX_COLS].copy()

    # Drop invalid/duplicate primary keys or non-positive amounts if any
    df = df.dropna(subset=["TransactionID", "TransactionDT", "TransactionAmt", "isFraud", "card1"])
    df = df[df["TransactionAmt"] > 0].copy()
    df = df.drop_duplicates(subset=["TransactionID"], keep="first")

    # Standardise string columns (use nullable string dtype so all-NaN columns never fail .str)
    str_cols = ["ProductCD", "card4", "card6", "P_emaildomain", "R_emaildomain"] + [
        f"M{i}" for i in range(1, 10)
    ]
    for col in str_cols:
        s = df[col].astype("string").str.strip()
        df[col] = s

    df["P_emaildomain"] = df["P_emaildomain"].str.lower()
    df["R_emaildomain"] = df["R_emaildomain"].str.lower()

    df["proxy_account_id"] = build_proxy_account_id(df)
    df = derive_temporal_columns(df)

    # Build proxy_accounts dimension table
    proxy_accounts = (
        df.sort_values("TransactionDT")
        .groupby("proxy_account_id", as_index=False)
        .agg(
            card1=("card1", "first"),
            card2=("card2", "first"),
            card3=("card3", "first"),
            card4=("card4", "first"),
            card5=("card5", "first"),
            card6=("card6", "first"),
            addr1=("addr1", "first"),
            addr2=("addr2", "first"),
            p_emaildomain=("P_emaildomain", "first"),
            first_seen_dt=("TransactionDT", "min"),
            last_seen_dt=("TransactionDT", "max"),
        )
    )
    proxy_accounts["card1"] = proxy_accounts["card1"].astype("int32")

    # Build transactions fact table with lowercase SQL-ready column names
    tx_clean = pd.DataFrame({
        "transaction_id": df["TransactionID"].astype("int64"),
        "proxy_account_id": df["proxy_account_id"],
        "is_fraud": df["isFraud"].astype("int16"),
        "transaction_dt": df["TransactionDT"].astype("int32"),
        "tx_day": df["tx_day"],
        "tx_hour": df["tx_hour"],
        "transaction_amt": df["TransactionAmt"].round(3),
        "product_cd": df["ProductCD"],
        "p_emaildomain": df["P_emaildomain"],
        "r_emaildomain": df["R_emaildomain"],
        "dist1": df["dist1"],
        "dist2": df["dist2"],
        "c1": df["C1"],
        "c2": df["C2"],
        "c4": df["C4"],
        "c5": df["C5"],
        "c6": df["C6"],
        "c8": df["C8"],
        "c11": df["C11"],
        "c13": df["C13"],
        "c14": df["C14"],
        "d1": df["D1"],
        "d2": df["D2"],
        "d4": df["D4"],
        "d10": df["D10"],
        "d15": df["D15"],
        "m1": df["M1"],
        "m2": df["M2"],
        "m3": df["M3"],
        "m4": df["M4"],
        "m5": df["M5"],
        "m6": df["M6"],
        "m7": df["M7"],
        "m8": df["M8"],
        "m9": df["M9"],
    })

    return proxy_accounts, tx_clean


def clean_identity(id_df: pd.DataFrame, valid_transaction_ids: set[int] | pd.Series) -> pd.DataFrame:
    """Validate and clean raw identity DataFrame, enforcing referential integrity."""
    missing_cols = [c for c in CORE_ID_COLS if c not in id_df.columns]
    if missing_cols:
        raise ValueError(f"Missing expected identity columns: {missing_cols}")

    df = id_df[CORE_ID_COLS].copy()
    df = df.dropna(subset=["TransactionID"])
    df["TransactionID"] = df["TransactionID"].astype("int64")
    df = df.drop_duplicates(subset=["TransactionID"], keep="first")

    # Enforce FK integrity against cleaned transactions
    df = df[df["TransactionID"].isin(valid_transaction_ids)].copy()

    # Standardise string fields and enforce column lengths
    str_limits = {
        "DeviceType": 32,
        "DeviceInfo": 255,
        "id_12": 32,
        "id_15": 32,
        "id_16": 32,
        "id_28": 32,
        "id_29": 32,
        "id_30": 128,
        "id_31": 128,
        "id_33": 64,
        "id_34": 32,
        "id_35": 10,
        "id_36": 10,
        "id_37": 10,
        "id_38": 10,
    }
    for col, max_len in str_limits.items():
        df[col] = df[col].astype("string").str.strip().str.slice(0, max_len)

    df["DeviceType"] = df["DeviceType"].str.lower()

    rename_map = {
        "TransactionID": "transaction_id",
        "DeviceType": "device_type",
        "DeviceInfo": "device_info",
    }
    return df.rename(columns=rename_map)


def run_cleaning_pipeline(
    raw_dir: Path = RAW_DIR,
    processed_dir: Path = PROCESSED_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load raw CSVs, clean them, and save processed Parquet files."""
    processed_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Reading raw train_transaction.csv...")
    raw_tx = pd.read_csv(raw_dir / "train_transaction.csv", usecols=CORE_TX_COLS, low_memory=False)
    logger.info("Reading raw train_identity.csv...")
    raw_id = pd.read_csv(raw_dir / "train_identity.csv", usecols=CORE_ID_COLS, low_memory=False)

    logger.info("Cleaning transactions and deriving proxy_accounts...")
    proxy_accounts, tx_clean = clean_transactions(raw_tx)

    logger.info("Cleaning transaction_identity...")
    id_clean = clean_identity(raw_id, set(tx_clean["transaction_id"]))

    proxy_accounts.to_parquet(processed_dir / "proxy_accounts.parquet", index=False)
    tx_clean.to_parquet(processed_dir / "transactions_clean.parquet", index=False)
    id_clean.to_parquet(processed_dir / "identity_clean.parquet", index=False)

    logger.info(
        "Saved Parquet files: proxy_accounts=%d, transactions=%d, identity=%d",
        len(proxy_accounts),
        len(tx_clean),
        len(id_clean),
    )
    return proxy_accounts, tx_clean, id_clean


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    run_cleaning_pipeline()
