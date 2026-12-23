"""Unit tests verifying causal feature engineering and zero future data leakage."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.features.build_features import (
    add_causal_account_features,
    add_train_only_frequency_encodings,
    assign_chronological_split,
)


def test_causal_features_no_future_leakage():
    # Two transactions for acct A: t=1000 ($10), t=1100 ($50)
    # Plus a future transaction at t=9000 ($9999) that must NOT affect t=1000 or t=1100
    df = pd.DataFrame({
        "transaction_id": [1, 2, 3],
        "proxy_account_id": ["A", "A", "A"],
        "transaction_dt": [1000, 1100, 9000],
        "transaction_amt": [10.0, 50.0, 9999.0],
    })
    res = add_causal_account_features(df)

    # Row 0 (first tx): must not know about $50 or $9999
    assert res.loc[0, "is_first_account_tx"] == 1
    assert res.loc[0, "acct_past_tx_count"] == 0
    assert res.loc[0, "acct_tx_1h_count"] == 0
    assert res.loc[0, "is_amt_spike_3x"] == 0

    # Row 1 (t=1100, $50): past avg is $10 -> 5x spike, 100s since prev -> rapid repeat
    assert res.loc[1, "is_first_account_tx"] == 0
    assert res.loc[1, "secs_since_prev_tx"] == 100.0
    assert res.loc[1, "is_rapid_repeat_5m"] == 1
    assert np.isclose(res.loc[1, "acct_past_avg_amt"], 10.0)
    assert np.isclose(res.loc[1, "amt_to_acct_past_avg"], 5.0)
    assert res.loc[1, "is_amt_spike_3x"] == 1
    assert res.loc[1, "acct_tx_1h_count"] == 1
    assert res.loc[1, "acct_tx_24h_count"] == 1

    # Row 2 (t=9000): 7900s after t=1100 -> outside 1h window, inside 24h window
    assert res.loc[2, "acct_tx_1h_count"] == 0
    assert res.loc[2, "acct_tx_24h_count"] == 2


def test_train_only_frequency_encoding_ignores_test_rows():
    df = pd.DataFrame({
        "tx_day": [10, 20, 160],
        "p_emaildomain": ["gmail.com", "gmail.com", "brandnew.com"],
        "card1": [100, 100, 999],
        "device_info": ["dev1", "dev1", "dev_unseen"],
    })
    split = assign_chronological_split(df)
    res = add_train_only_frequency_encodings(df, split == "train")
    assert res.loc[0, "p_email_freq"] == 2
    assert res.loc[2, "p_email_freq"] == 0  # unseen in train -> 0, no leakage
    assert res.loc[2, "card1_freq"] == 0
    assert res.loc[2, "device_info_freq"] == 0
