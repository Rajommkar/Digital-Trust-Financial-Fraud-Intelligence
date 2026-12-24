"""Application-level checks for Streamlit demo artifacts and data integrity."""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd


def test_demo_artifacts_exist_and_valid():
    demo_dir = Path("data/demo")
    daily = pd.read_parquet(demo_dir / "daily_kpis.parquet")
    tx = pd.read_parquet(demo_dir / "streamlit_transactions.parquet")
    hubs = pd.read_parquet(demo_dir / "graph_device_hubs.parquet")
    edges = pd.read_parquet(demo_dir / "graph_edges_sample.parquet")
    g_summary = json.loads((demo_dir / "graph_summary.json").read_text(encoding="utf-8"))

    # Exact full-dataset KPI sum across 590,540 transactions
    assert int(daily["total_tx"].sum()) == 590540
    assert int(daily["fraud_tx"].sum()) == 20663
    assert len(tx) == 25000
    assert set(tx["risk_category"]).issubset({"High", "Medium", "Low"})
    assert not hubs.empty
    assert not edges.empty
    assert g_summary["account_nodes"] > 0
