"""Unit tests for explainable risk scoring rules and reason codes."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.risk_scoring.score_transactions import (
    assign_risk_category,
    build_reason_codes,
    compute_behavioural_points,
)


def test_compute_behavioural_points_caps_at_25():
    df = pd.DataFrame({
        "is_rapid_repeat_5m": [1, 0],
        "is_amt_spike_3x": [1, 0],
        "is_addr1_missing": [1, 0],
        "is_mobile": [1, 0],
        "prod_C": [1, 0],
        "has_r_email": [1, 0],
    })
    pts = compute_behavioural_points(df)
    assert pts[0] == 25.0
    assert pts[1] == 0.0


def test_assign_risk_category_boundaries():
    scores = np.array([0.0, 34.99, 35.0, 64.99, 65.0, 100.0])
    cats = list(assign_risk_category(scores))
    assert cats == ["Low", "Low", "Medium", "Medium", "High", "High"]


def test_build_reason_codes_generates_accurate_explanations():
    df = pd.DataFrame({
        "is_rapid_repeat_5m": [1, 0],
        "is_amt_spike_3x": [1, 0],
        "is_addr1_missing": [0, 0],
        "is_mobile": [0, 0],
        "prod_C": [0, 0],
        "has_r_email": [0, 0],
    })
    reasons = build_reason_codes(
        fraud_prob=np.array([0.85, 0.05]),
        is_anomaly=np.array([True, False]),
        df=df,
    )
    assert "High ML fraud signal (p=0.85)" in reasons[0]
    assert "Isolation Forest anomaly" in reasons[0]
    assert "Rapid repeat transaction" in reasons[0]
    assert "Amount spike" in reasons[0]
    assert reasons[1] == "No elevated risk signals"
