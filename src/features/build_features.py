"""Leakage-free behavioural, temporal, and entity feature engineering.

Strict guarantees:
1. All sequence/velocity features are strictly causal (computed using only
   transactions at `transaction_dt` <= current and earlier index).
2. Train / Validation / Test splits are strictly chronological by `tx_day`:
   - Train: tx_day <= 120
   - Val:   121 <= tx_day <= 150
   - Test:  tx_day >= 151
3. Frequency encodings are fit ONLY on the training split.
"""

from __future__ import annotations

import logging
from pathlib import Path
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

PROCESSED_DIR = Path("data/processed")

TRAIN_MAX_DAY = 120
VAL_MAX_DAY = 150


def _compute_past_window_counts(dts: np.ndarray, window_secs: int) -> np.ndarray:
    """Count prior transactions in [t - window_secs, t] for a sorted 1D timestamp array."""
    n = len(dts)
    counts = np.zeros(n, dtype=np.int32)
    left = 0
    for right in range(n):
        cutoff = dts[right] - window_secs
        while dts[left] < cutoff:
            left += 1
        counts[right] = right - left  # excludes current transaction itself
    return counts


def add_causal_account_features(df: pd.DataFrame) -> pd.DataFrame:
    """Compute strictly past-only behavioural features per proxy_account_id."""
    out = df.sort_values(["transaction_dt", "transaction_id"]).reset_index(drop=True)

    # Previous transaction timestamp per account (shifted by 1 -> strictly past)
    prev_dt = out.groupby("proxy_account_id")["transaction_dt"].shift(1)
    secs_since_prev = (out["transaction_dt"] - prev_dt).fillna(-1).astype("float32")
    out["is_first_account_tx"] = prev_dt.isna().astype("int8")
    out["secs_since_prev_tx"] = secs_since_prev
    out["is_rapid_repeat_5m"] = (
        (out["secs_since_prev_tx"] >= 0) & (out["secs_since_prev_tx"] <= 300)
    ).astype("int8")

    # Cumulative prior count & prior average amount (strictly shifted by 1)
    out["acct_past_tx_count"] = out.groupby("proxy_account_id").cumcount().astype("int32")
    cum_amt = out.groupby("proxy_account_id")["transaction_amt"].cumsum() - out["transaction_amt"]
    past_avg = np.where(
        out["acct_past_tx_count"] > 0,
        cum_amt / np.maximum(out["acct_past_tx_count"], 1),
        out["transaction_amt"],
    )
    out["acct_past_avg_amt"] = past_avg.astype("float32")
    out["amt_to_acct_past_avg"] = (
        out["transaction_amt"] / np.maximum(out["acct_past_avg_amt"], 0.01)
    ).astype("float32")
    out["is_amt_spike_3x"] = (
        (out["acct_past_tx_count"] >= 1) & (out["amt_to_acct_past_avg"] >= 3.0)
    ).astype("int8")

    # Fast 1h and 24h prior velocity per proxy_account_id
    tx_1h = np.zeros(len(out), dtype=np.int32)
    tx_24h = np.zeros(len(out), dtype=np.int32)
    for _, idx in out.groupby("proxy_account_id", sort=False).groups.items():
        pos = np.asarray(idx, dtype=np.int64)
        if len(pos) <= 1:
            continue
        dts = out["transaction_dt"].to_numpy()[pos]
        tx_1h[pos] = _compute_past_window_counts(dts, 3600)
        tx_24h[pos] = _compute_past_window_counts(dts, 86400)

    out["acct_tx_1h_count"] = tx_1h
    out["acct_tx_24h_count"] = tx_24h
    return out


def add_domain_and_missingness_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add interpretable domain, channel, and informative-missingness features."""
    out = df.copy()
    out["log_tx_amt"] = np.log1p(out["transaction_amt"]).astype("float32")
    out["is_addr1_missing"] = out["addr1"].isna().astype("int8")
    out["has_r_email"] = out["r_emaildomain"].notna().astype("int8")
    out["is_email_match"] = (
        out["p_emaildomain"].notna()
        & out["r_emaildomain"].notna()
        & (out["p_emaildomain"] == out["r_emaildomain"])
    ).astype("int8")
    out["has_identity"] = (
        out["device_type"].notna() | out["device_info"].notna()
    ).astype("int8")
    out["is_mobile"] = (out["device_type"] == "mobile").astype("int8")
    out["is_desktop"] = (out["device_type"] == "desktop").astype("int8")
    out["is_night_or_early"] = out["tx_hour"].between(0, 11).astype("int8")

    # One-hot encode ProductCD (5 fixed categories: W, C, H, R, S)
    for code in ["W", "C", "H", "R", "S"]:
        out[f"prod_{code}"] = (out["product_cd"] == code).astype("int8")

    # Encode card4 & card6 common categories
    out["is_visa"] = (out["card4"] == "visa").astype("int8")
    out["is_mastercard"] = (out["card4"] == "mastercard").astype("int8")
    out["is_credit"] = (out["card6"] == "credit").astype("int8")
    out["is_debit"] = (out["card6"] == "debit").astype("int8")
    return out


def add_train_only_frequency_encodings(
    df: pd.DataFrame,
    train_mask: pd.Series,
) -> pd.DataFrame:
    """Compute entity frequency encodings fit strictly on the training split."""
    out = df.copy()
    for col, new_col in [
        ("p_emaildomain", "p_email_freq"),
        ("card1", "card1_freq"),
        ("device_info", "device_info_freq"),
    ]:
        freq_map = out.loc[train_mask, col].value_counts(dropna=True).to_dict()
        out[new_col] = out[col].map(freq_map).fillna(0).astype("int32")
    return out


def assign_chronological_split(df: pd.DataFrame) -> pd.Series:
    """Assign train / val / test labels strictly by tx_day."""
    return pd.Series(
        np.where(
            df["tx_day"] <= TRAIN_MAX_DAY,
            "train",
            np.where(df["tx_day"] <= VAL_MAX_DAY, "val", "test"),
        ),
        index=df.index,
    )


FEATURE_COLUMNS = [
    "transaction_amt",
    "log_tx_amt",
    "tx_hour",
    "is_night_or_early",
    "secs_since_prev_tx",
    "is_first_account_tx",
    "is_rapid_repeat_5m",
    "acct_past_tx_count",
    "acct_past_avg_amt",
    "amt_to_acct_past_avg",
    "is_amt_spike_3x",
    "acct_tx_1h_count",
    "acct_tx_24h_count",
    "is_addr1_missing",
    "has_r_email",
    "is_email_match",
    "has_identity",
    "is_mobile",
    "is_desktop",
    "prod_W",
    "prod_C",
    "prod_H",
    "prod_R",
    "prod_S",
    "is_visa",
    "is_mastercard",
    "is_credit",
    "is_debit",
    "p_email_freq",
    "card1_freq",
    "device_info_freq",
    "c1",
    "c2",
    "c4",
    "c5",
    "c6",
    "c8",
    "c11",
    "c13",
    "c14",
    "d1",
    "d2",
    "d4",
    "d10",
    "d15",
    "dist1",
]


def build_feature_matrix(processed_dir: Path = PROCESSED_DIR) -> pd.DataFrame:
    """Load cleaned Parquet tables, engineer leakage-free features, and save feature matrix."""
    logger.info("Loading cleaned Parquet tables...")
    tx = pd.read_parquet(processed_dir / "transactions_clean.parquet")
    proxy = pd.read_parquet(
        processed_dir / "proxy_accounts.parquet",
        columns=["proxy_account_id", "card1", "card4", "card6", "addr1"],
    )
    ident = pd.read_parquet(
        processed_dir / "identity_clean.parquet",
        columns=["transaction_id", "device_type", "device_info"],
    )

    df = tx.merge(proxy, on="proxy_account_id", how="left")
    df = df.merge(ident, on="transaction_id", how="left")

    logger.info("Computing causal account behavioural & velocity features...")
    df = add_causal_account_features(df)

    logger.info("Computing domain, channel, and missingness features...")
    df = add_domain_and_missingness_features(df)

    df["split"] = assign_chronological_split(df)
    train_mask = df["split"] == "train"

    logger.info("Fitting frequency encodings strictly on training split...")
    df = add_train_only_frequency_encodings(df, train_mask)

    keep_cols = [
        "transaction_id",
        "proxy_account_id",
        "transaction_dt",
        "tx_day",
        "is_fraud",
        "split",
        "product_cd",
        "p_emaildomain",
        "device_type",
        "device_info",
        *FEATURE_COLUMNS,
    ]
    feature_df = df[keep_cols].copy()
    out_path = processed_dir / "features_matrix.parquet"
    feature_df.to_parquet(out_path, index=False)

    split_counts = feature_df["split"].value_counts().to_dict()
    logger.info("Saved %s (%d rows, %d features). Splits: %s", out_path, len(feature_df), len(FEATURE_COLUMNS), split_counts)
    return feature_df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    build_feature_matrix()
