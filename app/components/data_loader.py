"""Cached data loaders for the Streamlit Investigation Application.

Loads exact full-dataset daily KPIs and a 25,000-row stratified investigation
sample from `data/demo/` so the app runs fast both locally and on Streamlit Cloud.
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import streamlit as st

DEMO_DIR = Path("data/demo")
MODELS_DIR = Path("models")


@st.cache_data(show_spinner=False)
def load_daily_kpis() -> pd.DataFrame:
    return pd.read_parquet(DEMO_DIR / "daily_kpis.parquet")


@st.cache_data(show_spinner=False)
def load_transactions() -> pd.DataFrame:
    return pd.read_parquet(DEMO_DIR / "streamlit_transactions.parquet")


@st.cache_data(show_spinner=False)
def load_graph_data() -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    summary = json.loads((DEMO_DIR / "graph_summary.json").read_text(encoding="utf-8"))
    hubs = pd.read_parquet(DEMO_DIR / "graph_device_hubs.parquet")
    edges = pd.read_parquet(DEMO_DIR / "graph_edges_sample.parquet")
    return summary, hubs, edges


@st.cache_data(show_spinner=False)
def load_model_metrics() -> dict:
    return json.loads((MODELS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
