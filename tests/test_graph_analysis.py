"""Unit tests for Phase 5 NetworkX entity graph analysis."""

from __future__ import annotations

import pandas as pd

from src.graph_analysis.build_entity_graph import (
    build_account_device_graph,
    summarize_connected_components,
    summarize_device_hubs,
)


def test_build_account_device_graph_and_hubs():
    df = pd.DataFrame({
        "transaction_id": [1, 2, 3, 4],
        "proxy_account_id": ["A1", "A2", "A3", "A4"],
        "transaction_amt": [100.0, 200.0, 50.0, 80.0],
        "is_fraud": [1, 1, 0, 0],
        "device_info": ["SM-A300H", "SM-A300H", "Windows", None],
        "composite_risk_score": [82.0, 76.0, 15.0, 10.0],
    })
    G = build_account_device_graph(df)
    # Row 4 has None device_info -> excluded from device graph
    assert G.number_of_nodes() == 5  # 3 accounts + 2 devices
    assert G.number_of_edges() == 3

    hubs = summarize_device_hubs(G)
    sm_row = hubs[hubs["device_info"] == "SM-A300H"].iloc[0]
    assert sm_row["distinct_accounts"] == 2
    assert sm_row["fraud_tx"] == 2
    assert sm_row["fraud_rate_pct"] == 100.0
    assert sm_row["is_generic_os"] == False

    win_row = hubs[hubs["device_info"] == "Windows"].iloc[0]
    assert win_row["is_generic_os"] == True

    comp_df, acct_df = summarize_connected_components(G)
    assert len(comp_df) == 2
    assert len(acct_df) == 3
