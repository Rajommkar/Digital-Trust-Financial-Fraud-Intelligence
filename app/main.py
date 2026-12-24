"""Digital Trust & Financial Fraud Intelligence Platform — Streamlit App."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import networkx as nx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.components.data_loader import (
    load_daily_kpis,
    load_graph_data,
    load_model_metrics,
    load_transactions,
)

st.set_page_config(
    page_title="Digital Trust & Fraud Intelligence",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Sidebar navigation
st.sidebar.title("🛡️ Digital Trust Platform")
st.sidebar.caption("Decision-Support Fraud Intelligence (IEEE-CIS)")
page = st.sidebar.radio(
    "Navigation",
    [
        "1. Executive Dashboard",
        "2. Transaction Explorer",
        "3. Risk Explanation",
        "4. Entity Investigation (Graph)",
        "5. Model Insights",
    ],
)
st.sidebar.divider()
st.sidebar.info(
    "**Analyst Notice:** Risk scores and model probabilities are analytical "
    "prioritisation signals for human review—not proof of fraud."
)

daily_kpis = load_daily_kpis()
tx_df = load_transactions()


# ============================================================================
# PAGE 1: EXECUTIVE DASHBOARD
# ============================================================================
if page == "1. Executive Dashboard":
    st.title("Executive Fraud Intelligence Overview")
    st.caption("Full-dataset KPIs across 182 days of IEEE-CIS transactions.")

    total_tx = int(daily_kpis["total_tx"].sum())
    fraud_tx = int(daily_kpis["fraud_tx"].sum())
    fraud_rate = 100.0 * fraud_tx / max(total_tx, 1)
    total_val = float(daily_kpis["total_amt"].sum())
    high_risk_tx = int(daily_kpis["high_risk_tx"].sum())

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Transactions", f"{total_tx:,}")
    c2.metric("Fraud-Labelled Tx", f"{fraud_tx:,}")
    c3.metric("Overall Fraud Rate", f"{fraud_rate:.2f}%")
    c4.metric("High-Risk Queue", f"{high_risk_tx:,}")
    c5.metric("Total Value", f"${total_val:,.0f}")

    st.divider()
    col_left, col_right = st.columns([2, 1])

    with col_left:
        daily_plot = daily_kpis.copy()
        daily_plot["fraud_rate_pct"] = 100.0 * daily_plot["fraud_tx"] / daily_plot["total_tx"]
        daily_plot["rolling_7d_pct"] = daily_plot["fraud_rate_pct"].rolling(7, min_periods=1).mean()
        fig_trend = px.line(
            daily_plot,
            x="tx_day",
            y=["fraud_rate_pct", "rolling_7d_pct"],
            labels={"value": "Fraud Rate (%)", "tx_day": "Relative Day", "variable": "Metric"},
            title="Daily & 7-Day Rolling Fraud Rate Trend",
        )
        st.plotly_chart(fig_trend, use_container_width=True)

    with col_right:
        tier_totals = pd.DataFrame({
            "Risk Category": ["High", "Medium", "Low"],
            "Transactions": [
                int(daily_kpis["high_risk_tx"].sum()),
                int(daily_kpis["medium_risk_tx"].sum()),
                int(daily_kpis["low_risk_tx"].sum()),
            ],
        })
        fig_pie = px.pie(
            tier_totals,
            names="Risk Category",
            values="Transactions",
            color="Risk Category",
            color_discrete_map={"High": "#dc2626", "Medium": "#f59e0b", "Low": "#2563eb"},
            title="Risk Category Distribution (All Transactions)",
            hole=0.45,
        )
        st.plotly_chart(fig_pie, use_container_width=True)


# ============================================================================
# PAGE 2: TRANSACTION EXPLORER
# ============================================================================
elif page == "2. Transaction Explorer":
    st.title("Transaction Explorer")
    st.caption(
        f"Interactive investigation view over {len(tx_df):,} stratified transactions "
        "(prioritising High & Medium risk queues)."
    )

    f1, f2, f3, f4 = st.columns(4)
    with f1:
        search_id = st.text_input("Search TransactionID or Account", placeholder="e.g. 3450000 or 9633_UNK")
    with f2:
        selected_risks = st.multiselect(
            "Risk Category", ["High", "Medium", "Low"], default=["High", "Medium"]
        )
    with f3:
        selected_prods = st.multiselect(
            "ProductCD", sorted(tx_df["product_cd"].unique().tolist()),
            default=sorted(tx_df["product_cd"].unique().tolist()),
        )
    with f4:
        only_anomalies = st.checkbox("Only Isolation Forest Anomalies", value=False)

    amt_min, amt_max = float(tx_df["transaction_amt"].min()), float(tx_df["transaction_amt"].max())
    amt_range = st.slider("Transaction Amount Range ($)", amt_min, min(amt_max, 5000.0), (amt_min, 2000.0))

    filtered = tx_df.copy()
    if selected_risks:
        filtered = filtered[filtered["risk_category"].isin(selected_risks)]
    if selected_prods:
        filtered = filtered[filtered["product_cd"].isin(selected_prods)]
    if only_anomalies:
        filtered = filtered[filtered["is_anomaly"] == True]
    filtered = filtered[
        (filtered["transaction_amt"] >= amt_range[0])
        & (filtered["transaction_amt"] <= amt_range[1])
    ]
    if search_id.strip():
        q = search_id.strip().lower()
        filtered = filtered[
            filtered["transaction_id"].astype(str).str.contains(q, na=False)
            | filtered["proxy_account_id"].str.lower().str.contains(q, na=False)
        ]

    filtered = filtered.sort_values("composite_risk_score", ascending=False)
    st.write(f"**Matching Records:** {len(filtered):,}")

    if filtered.empty:
        st.warning("No transactions match the current filters. Try widening the amount range or risk tiers.")
    else:
        display_cols = [
            "transaction_id", "proxy_account_id", "tx_day", "transaction_amt",
            "product_cd", "composite_risk_score", "risk_category",
            "fraud_probability", "is_anomaly", "is_fraud", "reason_codes",
        ]
        st.dataframe(filtered[display_cols].head(500), use_container_width=True, hide_index=True)
        csv_bytes = filtered[display_cols].head(2000).to_csv(index=False).encode("utf-8")
        st.download_button("Download Filtered Queue (CSV)", csv_bytes, "investigation_queue.csv", "text/csv")


# ============================================================================
# PAGE 3: RISK EXPLANATION
# ============================================================================
elif page == "3. Risk Explanation":
    st.title("Explainable Transaction Risk Assessment")
    st.caption("Inspect why a specific transaction was prioritised and review its behavioural context.")

    top_ids = tx_df.sort_values("composite_risk_score", ascending=False)["transaction_id"].head(200).tolist()
    col_sel, col_manual = st.columns([2, 1])
    with col_sel:
        selected_tx_id = st.selectbox("Select a High-Priority TransactionID", top_ids)
    with col_manual:
        manual_tx_input = st.text_input("Or enter exact TransactionID", value="")

    target_id = selected_tx_id
    if manual_tx_input.strip():
        if manual_tx_input.strip().isdigit():
            target_id = int(manual_tx_input.strip())
        else:
            st.error("TransactionID must be a numeric integer.")

    row_df = tx_df[tx_df["transaction_id"] == target_id]
    if row_df.empty:
        st.warning(f"TransactionID `{target_id}` is not in the interactive sample.")
    else:
        r = row_df.iloc[0]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Composite Risk Score", f"{r['composite_risk_score']:.1f} / 100")
        m2.metric("Risk Category", r["risk_category"])
        m3.metric("ML Fraud Signal (LightGBM)", f"{r['fraud_probability']:.3f}")
        m4.metric("Anomaly Flag", "Yes (Unusual)" if r["is_anomaly"] else "No")

        st.progress(min(max(float(r["composite_risk_score"]) / 100.0, 0.0), 1.0))

        st.subheader("Why Was This Transaction Flagged?")
        for reason in str(r["reason_codes"]).split("; "):
            st.markdown(f"- **{reason}**")

        st.subheader("Transaction & Behavioural Context")
        c_left, c_right = st.columns(2)
        with c_left:
            st.json({
                "transaction_id": int(r["transaction_id"]),
                "proxy_account_id": r["proxy_account_id"],
                "product_cd": r["product_cd"],
                "transaction_amt": float(r["transaction_amt"]),
                "tx_day": int(r["tx_day"]),
                "tx_hour": int(r["tx_hour"]),
                "p_emaildomain": str(r["p_emaildomain"]),
                "device_type": str(r["device_type"]),
                "device_info": str(r["device_info"]),
                "ground_truth_is_fraud": int(r["is_fraud"]),
            })
        with c_right:
            st.json({
                "acct_past_tx_count": int(r["acct_past_tx_count"]),
                "acct_past_avg_amt": round(float(r["acct_past_avg_amt"]), 2),
                "amt_to_acct_past_avg": round(float(r["amt_to_acct_past_avg"]), 2),
                "secs_since_prev_tx": float(r["secs_since_prev_tx"]),
                "acct_tx_1h_count": int(r["acct_tx_1h_count"]),
                "acct_tx_24h_count": int(r["acct_tx_24h_count"]),
                "is_rapid_repeat_5m": int(r["is_rapid_repeat_5m"]),
                "is_amt_spike_3x": int(r["is_amt_spike_3x"]),
                "is_addr1_missing": int(r["is_addr1_missing"]),
            })


# ============================================================================
# PAGE 4: ENTITY INVESTIGATION (GRAPH)
# ============================================================================
elif page == "4. Entity Investigation (Graph)":
    st.title("Entity Relationship & Device-Sharing Intelligence")
    st.caption("NetworkX bipartite graph analysis linking proxy accounts to shared devices.")

    g_summary, hubs_df, edges_df = load_graph_data()

    g1, g2, g3, g4 = st.columns(4)
    g1.metric("Account Nodes", f"{g_summary['account_nodes']:,}")
    g2.metric("Device Nodes", f"{g_summary['device_nodes']:,}")
    g3.metric("Account-Device Edges", f"{g_summary['total_edges']:,}")
    g4.metric("Connected Components", f"{g_summary['num_connected_components']:,}")

    exclude_generic = st.checkbox("Exclude generic OS labels (Windows, iOS Device, MacOS)", value=True)
    view_hubs = hubs_df[~hubs_df["is_generic_os"]] if exclude_generic else hubs_df
    view_hubs = view_hubs[view_hubs["distinct_accounts"] >= 5].head(50)

    st.subheader("Top Shared-Device Hubs (>= 5 Distinct Proxy Accounts)")
    st.dataframe(view_hubs, use_container_width=True, hide_index=True)

    available_devs = sorted(edges_df["device"].unique().tolist())
    if available_devs:
        st.subheader("Interactive Shared-Device Cluster Explorer")
        selected_dev = st.selectbox("Select Suspicious Device Hub", available_devs)
        sub_edges = edges_df[edges_df["device"] == selected_dev].head(30)

        G = nx.Graph()
        G.add_node(selected_dev, kind="device")
        for row in sub_edges.itertuples(index=False):
            G.add_node(row.account, kind="account", fraud_tx=row.fraud_tx, risk=row.avg_risk_score)
            G.add_edge(selected_dev, row.account, tx_count=row.tx_count)

        pos = nx.spring_layout(G, seed=42)
        edge_x, edge_y = [], []
        for u, v in G.edges():
            x0, y0 = pos[u]
            x1, y1 = pos[v]
            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])

        node_x, node_y, node_text, node_color, node_size = [], [], [], [], []
        for n, data in G.nodes(data=True):
            x, y = pos[n]
            node_x.append(x)
            node_y.append(y)
            if data["kind"] == "device":
                node_text.append(f"Device: {n}")
                node_color.append("#7c3aed")
                node_size.append(24)
            else:
                node_text.append(f"Account: {n} | Fraud Tx: {data['fraud_tx']} | Avg Risk: {data['risk']:.1f}")
                node_color.append("#dc2626" if data["fraud_tx"] > 0 else "#2563eb")
                node_size.append(14)

        fig_net = go.Figure(
            data=[
                go.Scatter(x=edge_x, y=edge_y, mode="lines", line=dict(width=1, color="#94a3b8"), hoverinfo="none"),
                go.Scatter(
                    x=node_x, y=node_y, mode="markers+text", text=[n[:12] for n in G.nodes()],
                    textposition="top center", hovertext=node_text, hoverinfo="text",
                    marker=dict(color=node_color, size=node_size, line=dict(width=1, color="#ffffff")),
                ),
            ],
            layout=go.Layout(
                title=f"Ego Network for {selected_dev} (Purple=Device, Red=Account w/ Fraud, Blue=Clean)",
                showlegend=False,
                height=520,
                xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            ),
        )
        st.plotly_chart(fig_net, use_container_width=True)


# ============================================================================
# PAGE 5: MODEL INSIGHTS
# ============================================================================
elif page == "5. Model Insights":
    st.title("Model Performance & Limitations")
    st.caption("Evaluated strictly on the unseen chronological Test split (tx_day >= 151, n = 92,427).")

    metrics = load_model_metrics()
    rows = []
    for key, label in [
        ("logistic_regression", "Logistic Regression (Baseline)"),
        ("random_forest", "Random Forest"),
        ("lightgbm", "LightGBM"),
    ]:
        t = metrics["models"][key]["test_tuned"]
        rows.append({
            "Model": label,
            "ROC-AUC": t["roc_auc"],
            "PR-AUC": t["pr_auc"],
            "Precision": t["precision"],
            "Recall": t["recall"],
            "F1-Score": t["f1"],
            "FPR": t["fpr"],
            "FNR": t["fnr"],
        })
    comp_df = pd.DataFrame(rows)
    st.dataframe(comp_df, use_container_width=True, hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        fig_auc = px.bar(
            comp_df.melt(id_vars="Model", value_vars=["ROC-AUC", "PR-AUC", "F1-Score"]),
            x="Model", y="value", color="variable", barmode="group",
            title="Unseen Test Set Metric Comparison",
        )
        st.plotly_chart(fig_auc, use_container_width=True)

    with c2:
        imp_s = pd.Series(metrics["top_features"]).sort_values(ascending=True)
        fig_imp = px.bar(
            x=imp_s.values, y=imp_s.index, orientation="h",
            labels={"x": "Split Count", "y": "Feature"},
            title="Top 15 LightGBM Features",
        )
        st.plotly_chart(fig_imp, use_container_width=True)

    iso = metrics["isolation_forest_test"]
    st.subheader("Unsupervised Isolation Forest Summary (Test Split)")
    st.write(
        f"- Flagged **{iso['flagged_anomaly_count']:,}** ({iso['flagged_anomaly_pct']}%) transactions as statistically anomalous.\n"
        f"- Fraud rate inside anomalies: **{iso['fraud_rate_among_anomalies_pct']}%** vs **{iso['fraud_rate_among_normal_pct']}%** in normal records."
    )

    st.warning(
        "**Key Limitations:**\n"
        "1. Models use `class_weight='balanced'`, so raw probabilities are ranking signals rather than calibrated probabilities.\n"
        "2. Anonymized `V1`–`V339` columns were excluded to preserve human-readable investigator explanations.\n"
        "3. `TransactionDT` represents relative seconds rather than wall-clock calendar dates."
    )
