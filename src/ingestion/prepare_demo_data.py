"""Prepare compact, deployment-ready Parquet files in data/demo/ for Streamlit Cloud."""

from __future__ import annotations

import logging
from pathlib import Path
import shutil
import pandas as pd

from src.features.build_features import PROCESSED_DIR
from src.graph_analysis.build_entity_graph import build_account_device_graph

logger = logging.getLogger(__name__)

DEMO_DIR = Path("data/demo")


def prepare_demo_artifacts(
    processed_dir: Path = PROCESSED_DIR,
    demo_dir: Path = DEMO_DIR,
    sample_size: int = 25000,
) -> None:
    """Create lightweight, exact-KPI + stratified sample artifacts for Streamlit."""
    demo_dir.mkdir(parents=True, exist_ok=True)

    feat = pd.read_parquet(processed_dir / "features_matrix.parquet")
    risk = pd.read_parquet(processed_dir / "risk_assessments.parquet")
    df = feat.merge(risk, on="transaction_id", how="inner")

    # 1. Exact daily KPIs across all 590,540 transactions (tiny ~182-row table)
    daily_kpis = (
        df.groupby("tx_day", as_index=False)
        .agg(
            total_tx=("transaction_id", "count"),
            fraud_tx=("is_fraud", "sum"),
            total_amt=("transaction_amt", "sum"),
            fraud_amt=("transaction_amt", lambda s: s[df.loc[s.index, "is_fraud"] == 1].sum()),
            high_risk_tx=("risk_category", lambda s: (s == "High").sum()),
            medium_risk_tx=("risk_category", lambda s: (s == "Medium").sum()),
            low_risk_tx=("risk_category", lambda s: (s == "Low").sum()),
            avg_risk_score=("composite_risk_score", "mean"),
        )
        .sort_values("tx_day")
    )
    daily_kpis.to_parquet(demo_dir / "daily_kpis.parquet", index=False)

    # 2. Stratified sample by risk_category (prioritizing High-risk queue for investigators)
    high_df = df[df["risk_category"] == "High"].sort_values("composite_risk_score", ascending=False).head(8000)
    med_df = df[df["risk_category"] == "Medium"].sample(n=min(8000, (df["risk_category"] == "Medium").sum()), random_state=42)
    low_df = df[df["risk_category"] == "Low"].sample(n=min(sample_size - len(high_df) - len(med_df), (df["risk_category"] == "Low").sum()), random_state=42)

    cols_keep = [
        "transaction_id", "proxy_account_id", "transaction_dt", "tx_day", "tx_hour",
        "is_fraud", "split", "product_cd", "p_emaildomain", "device_type", "device_info",
        "transaction_amt", "acct_past_tx_count", "acct_past_avg_amt", "amt_to_acct_past_avg",
        "secs_since_prev_tx", "acct_tx_1h_count", "acct_tx_24h_count",
        "is_rapid_repeat_5m", "is_amt_spike_3x", "is_addr1_missing", "has_r_email",
        "fraud_probability", "anomaly_score", "is_anomaly", "composite_risk_score",
        "risk_category", "reason_codes",
    ]
    sample_df = pd.concat([high_df, med_df, low_df], ignore_index=True)[cols_keep]
    sample_df.to_parquet(demo_dir / "streamlit_transactions.parquet", index=False)

    # 3. Copy graph hubs & summary + precompute top-40 non-generic device cluster edges
    hubs = pd.read_parquet(processed_dir / "graph_device_hubs.parquet")
    hubs.to_parquet(demo_dir / "graph_device_hubs.parquet", index=False)
    shutil.copy2(processed_dir / "graph_summary.json", demo_dir / "graph_summary.json")

    top_devs = set(
        hubs[(~hubs["is_generic_os"]) & (hubs["distinct_accounts"] >= 5)]
        .head(40)["device_info"]
    )
    sub_df = df[df["device_info"].isin(top_devs)]
    G = build_account_device_graph(sub_df)
    edge_rows = [
        {
            "account": G.nodes[u]["label"] if G.nodes[u]["node_type"] == "account" else G.nodes[v]["label"],
            "device": G.nodes[v]["label"] if G.nodes[v]["node_type"] == "device" else G.nodes[u]["label"],
            "tx_count": d["tx_count"],
            "fraud_tx": d["fraud_tx"],
            "total_amt": d["total_amt"],
            "avg_risk_score": d["avg_risk_score"],
        }
        for u, v, d in G.edges(data=True)
    ]
    pd.DataFrame(edge_rows).to_parquet(demo_dir / "graph_edges_sample.parquet", index=False)

    logger.info("Prepared demo artifacts in %s (sample=%d rows)", demo_dir, len(sample_df))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    prepare_demo_artifacts()
