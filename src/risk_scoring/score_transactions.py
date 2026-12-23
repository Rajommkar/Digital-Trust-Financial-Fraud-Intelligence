"""Explainable Analytical Risk Scoring Engine.

Combines:
1. Supervised ML risk signal (LightGBM probability, 55% weight)
2. Unsupervised anomaly signal (Isolation Forest percentile-clipped score, 20% weight)
3. Interpretable behavioural & channel indicators (25% weight)

Outputs a 0-100 Analytical Prioritisation Score (NOT a calibrated probability),
Low/Medium/High risk categories, and human-readable reason codes backed by
actual feature values. Persists results to Parquet and PostgreSQL.
"""

from __future__ import annotations

import io
import logging
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

from src.features.build_features import FEATURE_COLUMNS, PROCESSED_DIR
from src.ingestion.db_utils import get_psycopg_connection
from src.models.train_models import MODELS_DIR

logger = logging.getLogger(__name__)

MODEL_VERSION = "lgbm_iso_v1.0"


def compute_behavioural_points(df: pd.DataFrame) -> np.ndarray:
    """Compute transparent 0-25 behavioural risk points from engineered indicators."""
    pts = (
        7.0 * df["is_rapid_repeat_5m"].to_numpy(dtype=np.float64)
        + 7.0 * df["is_amt_spike_3x"].to_numpy(dtype=np.float64)
        + 5.0 * df["is_addr1_missing"].to_numpy(dtype=np.float64)
        + 3.0 * np.maximum(df["is_mobile"].to_numpy(dtype=np.float64), df["prod_C"].to_numpy(dtype=np.float64))
        + 3.0 * df["has_r_email"].to_numpy(dtype=np.float64)
    )
    return np.clip(pts, 0.0, 25.0)


def assign_risk_category(scores: np.ndarray) -> np.ndarray:
    """Map 0-100 composite risk scores to Low / Medium / High tiers."""
    return np.where(scores >= 65.0, "High", np.where(scores >= 35.0, "Medium", "Low"))


def build_reason_codes(
    fraud_prob: np.ndarray,
    is_anomaly: np.ndarray,
    df: pd.DataFrame,
) -> list[str]:
    """Generate human-readable investigation reason codes for each transaction."""
    rapid = df["is_rapid_repeat_5m"].to_numpy()
    spike = df["is_amt_spike_3x"].to_numpy()
    addr_miss = df["is_addr1_missing"].to_numpy()
    mobile = df["is_mobile"].to_numpy()
    prod_c = df["prod_C"].to_numpy()
    r_email = df["has_r_email"].to_numpy()

    reasons_list: list[str] = []
    for i in range(len(df)):
        r: list[str] = []
        p = fraud_prob[i]
        if p >= 0.70:
            r.append(f"High ML fraud signal (p={p:.2f})")
        elif p >= 0.40:
            r.append(f"Moderate ML fraud signal (p={p:.2f})")
        if is_anomaly[i]:
            r.append("Unusual statistical profile (Isolation Forest anomaly)")
        if rapid[i] == 1:
            r.append("Rapid repeat transaction (<=5 min)")
        if spike[i] == 1:
            r.append("Amount spike (>=3x account past avg)")
        if addr_miss[i] == 1:
            r.append("Missing billing address (addr1)")
        if prod_c[i] == 1 or mobile[i] == 1:
            r.append("Elevated-risk digital/mobile channel")
        if r_email[i] == 1:
            r.append("Recipient email domain present")
        if not r:
            r.append("No elevated risk signals")
        reasons_list.append("; ".join(r))
    return reasons_list


def score_all_transactions(
    processed_dir: Path = PROCESSED_DIR,
    models_dir: Path = MODELS_DIR,
    load_to_db: bool = True,
) -> pd.DataFrame:
    """Score all transactions, validate risk tiers on Test, and save to Parquet & PostgreSQL."""
    logger.info("Loading features_matrix.parquet and trained models...")
    df = pd.read_parquet(processed_dir / "features_matrix.parquet")
    lgbm = joblib.load(models_dir / "lgbm_model.joblib")
    iso = joblib.load(models_dir / "iso_forest_pipeline.joblib")

    X = df[FEATURE_COLUMNS]
    fraud_prob = np.clip(lgbm.predict_proba(X)[:, 1], 0.0, 1.0)

    # Fit anomaly min/max scaling strictly on train split (1st-99th percentile)
    train_mask = (df["split"] == "train").to_numpy()
    raw_anom = -iso.decision_function(X)
    p01, p99 = np.percentile(raw_anom[train_mask], [1, 99])
    anom_norm = np.clip((raw_anom - p01) / max(p99 - p01, 1e-9), 0.0, 1.0)
    is_anomaly = iso.predict(X) == -1

    behav_pts = compute_behavioural_points(df)
    composite_score = np.round(
        np.clip(55.0 * fraud_prob + 20.0 * anom_norm + behav_pts, 0.0, 100.0),
        2,
    )
    risk_category = assign_risk_category(composite_score)
    reason_codes = build_reason_codes(fraud_prob, is_anomaly, df)

    scored = pd.DataFrame({
        "transaction_id": df["transaction_id"].astype("int64"),
        "model_version": MODEL_VERSION,
        "fraud_probability": np.round(fraud_prob, 5),
        "anomaly_score": np.round(raw_anom, 6),
        "is_anomaly": is_anomaly,
        "composite_risk_score": composite_score,
        "risk_category": risk_category,
        "reason_codes": reason_codes,
    })

    # Validate risk tier monotonicity on unseen Test split
    test_eval = df.loc[df["split"] == "test", ["is_fraud"]].copy()
    test_eval["risk_category"] = risk_category[df["split"] == "test"]
    tier_summary = (
        test_eval.groupby("risk_category")
        .agg(tx_count=("is_fraud", "count"), fraud_rate_pct=("is_fraud", lambda s: round(s.mean() * 100, 2)))
    )
    logger.info("Unseen Test Risk Tier Validation:\n%s", tier_summary)

    out_path = processed_dir / "risk_assessments.parquet"
    scored.to_parquet(out_path, index=False)
    logger.info("Saved %s (%d rows)", out_path, len(scored))

    if load_to_db:
        logger.info("Loading risk_assessments into PostgreSQL...")
        buf = io.StringIO()
        scored.to_csv(buf, index=False, header=False, na_rep="\\N")
        buf.seek(0)
        cols = ", ".join(scored.columns)
        with get_psycopg_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE TABLE risk_assessments RESTART IDENTITY;")
                with cur.copy(f"COPY risk_assessments ({cols}) FROM STDIN WITH (FORMAT CSV, NULL '\\N')") as copy:
                    while chunk := buf.read(65536):
                        copy.write(chunk)
            conn.commit()
        logger.info("Successfully loaded %d risk_assessments into PostgreSQL.", len(scored))

    return scored


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    score_all_transactions(load_to_db=True)
