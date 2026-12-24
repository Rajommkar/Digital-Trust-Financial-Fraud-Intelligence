"""Entity Relationship Intelligence using NetworkX.

Constructs a bipartite graph linking `proxy_account_id` nodes to `device_info`
nodes, computes degree centrality, connected components, and cluster-level
fraud concentration, and saves curated Parquet/JSON outputs plus a visual
subgraph of the highest-risk multi-account device cluster.

Guardrail: High network centrality alone does NOT imply fraud (e.g., generic
strings like 'Windows' or 'iOS Device' naturally connect many legitimate users).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

from src.features.build_features import PROCESSED_DIR

logger = logging.getLogger(__name__)

FIG_DIR = Path("docs/figures")
REPORT_PATH = Path("docs/graph_analysis_report.md")

# Generic OS-level strings that represent shared platform names rather than specific devices
GENERIC_DEVICE_LABELS = {"windows", "ios device", "macos", "trident/7.0"}


def build_account_device_graph(df: pd.DataFrame) -> nx.Graph:
    """Build a bipartite NetworkX graph of proxy_account_id <-> device_info."""
    G = nx.Graph()
    valid = df[df["device_info"].notna()].copy()
    if valid.empty:
        return G

    grouped = (
        valid.groupby(["proxy_account_id", "device_info"], as_index=False)
        .agg(
            tx_count=("transaction_id", "count"),
            fraud_tx=("is_fraud", "sum"),
            total_amt=("transaction_amt", "sum"),
            avg_risk_score=("composite_risk_score", "mean"),
        )
    )

    for row in grouped.itertuples(index=False):
        acct_node = f"ACCT::{row.proxy_account_id}"
        dev_node = f"DEV::{row.device_info}"
        G.add_node(acct_node, node_type="account", label=row.proxy_account_id)
        G.add_node(dev_node, node_type="device", label=row.device_info)
        G.add_edge(
            acct_node,
            dev_node,
            tx_count=int(row.tx_count),
            fraud_tx=int(row.fraud_tx),
            total_amt=float(row.total_amt),
            avg_risk_score=float(row.avg_risk_score),
        )
    return G


def summarize_device_hubs(G: nx.Graph) -> pd.DataFrame:
    """Compute degree and fraud metrics for each device node."""
    records = []
    for node, data in G.nodes(data=True):
        if data.get("node_type") != "device":
            continue
        neighbors = list(G.neighbors(node))
        tx_count = sum(G[node][nbr]["tx_count"] for nbr in neighbors)
        fraud_tx = sum(G[node][nbr]["fraud_tx"] for nbr in neighbors)
        total_amt = sum(G[node][nbr]["total_amt"] for nbr in neighbors)
        weighted_risk = sum(
            G[node][nbr]["avg_risk_score"] * G[node][nbr]["tx_count"] for nbr in neighbors
        )
        label = data["label"]
        records.append({
            "device_info": label,
            "is_generic_os": label.strip().lower() in GENERIC_DEVICE_LABELS,
            "distinct_accounts": len(neighbors),
            "degree_centrality": round(nx.degree_centrality(G)[node], 6) if G.number_of_nodes() > 1 else 0.0,
            "total_tx": int(tx_count),
            "fraud_tx": int(fraud_tx),
            "fraud_rate_pct": round(100.0 * fraud_tx / max(tx_count, 1), 2),
            "total_amt": round(float(total_amt), 2),
            "avg_risk_score": round(weighted_risk / max(tx_count, 1), 2),
        })

    if not records:
        return pd.DataFrame(columns=[
            "device_info", "is_generic_os", "distinct_accounts",
            "degree_centrality", "total_tx", "fraud_tx",
            "fraud_rate_pct", "total_amt", "avg_risk_score",
        ])

    return pd.DataFrame(records).sort_values(
        ["fraud_tx", "distinct_accounts"], ascending=[False, False]
    ).reset_index(drop=True)


def summarize_connected_components(G: nx.Graph) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extract connected components and map each account to its cluster stats."""
    comp_rows = []
    acct_rows = []

    for comp_id, nodes in enumerate(
        sorted(nx.connected_components(G), key=len, reverse=True), start=1
    ):
        sub = G.subgraph(nodes)
        accts = [n for n, d in sub.nodes(data=True) if d.get("node_type") == "account"]
        devs = [n for n, d in sub.nodes(data=True) if d.get("node_type") == "device"]
        tx_count = sum(d["tx_count"] for _, _, d in sub.edges(data=True))
        fraud_tx = sum(d["fraud_tx"] for _, _, d in sub.edges(data=True))
        fraud_rate = round(100.0 * fraud_tx / max(tx_count, 1), 2)

        comp_rows.append({
            "component_id": comp_id,
            "num_accounts": len(accts),
            "num_devices": len(devs),
            "total_tx": int(tx_count),
            "fraud_tx": int(fraud_tx),
            "fraud_rate_pct": fraud_rate,
        })
        for a in accts:
            acct_rows.append({
                "proxy_account_id": G.nodes[a]["label"],
                "component_id": comp_id,
                "component_accounts": len(accts),
                "component_devices": len(devs),
                "component_fraud_rate_pct": fraud_rate,
            })

    return pd.DataFrame(comp_rows), pd.DataFrame(acct_rows)


def plot_top_suspicious_cluster(
    G: nx.Graph,
    hubs_df: pd.DataFrame,
    fig_dir: Path = FIG_DIR,
) -> str | None:
    """Visualize the top non-generic high-fraud shared-device ego network."""
    candidates = hubs_df[
        (~hubs_df["is_generic_os"])
        & (hubs_df["distinct_accounts"] >= 5)
        & (hubs_df["fraud_rate_pct"] >= 50.0)
    ]
    if candidates.empty:
        return None

    top_dev = candidates.iloc[0]["device_info"]
    dev_node = f"DEV::{top_dev}"
    neighbors = list(G.neighbors(dev_node))[:25]  # cap for visual readability
    sub = G.subgraph([dev_node] + neighbors)

    fig, ax = plt.subplots(figsize=(10, 7))
    pos = nx.spring_layout(sub, seed=42, k=0.6)

    node_colors = []
    node_sizes = []
    labels = {}
    for n in sub.nodes():
        if n == dev_node:
            node_colors.append("#7c3aed")
            node_sizes.append(900)
            labels[n] = top_dev[:24]
        else:
            edge_data = sub[dev_node][n]
            is_fraud_acct = edge_data["fraud_tx"] > 0
            node_colors.append("#dc2626" if is_fraud_acct else "#2563eb")
            node_sizes.append(300)
            labels[n] = G.nodes[n]["label"][:14]

    nx.draw_networkx_edges(sub, pos, ax=ax, alpha=0.45, edge_color="#64748b")
    nx.draw_networkx_nodes(sub, pos, ax=ax, node_color=node_colors, node_size=node_sizes, alpha=0.9)
    nx.draw_networkx_labels(sub, pos, labels=labels, font_size=7.5, ax=ax)
    ax.set_title(
        f"Shared-Device Cluster: {top_dev}\n"
        f"(Purple = Device, Red = Account w/ Fraud, Blue = Clean Account)"
    )
    ax.axis("off")
    fig_dir.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    plt.savefig(fig_dir / "06_suspicious_device_cluster.png", dpi=150)
    plt.close(fig)
    return top_dev


def run_graph_analysis(processed_dir: Path = PROCESSED_DIR) -> dict:
    """Run Phase 5 NetworkX entity graph pipeline and save artifacts."""
    logger.info("Loading features & risk assessments for entity graph...")
    feat = pd.read_parquet(
        processed_dir / "features_matrix.parquet",
        columns=["transaction_id", "proxy_account_id", "transaction_amt", "is_fraud", "device_info"],
    )
    risk = pd.read_parquet(
        processed_dir / "risk_assessments.parquet",
        columns=["transaction_id", "composite_risk_score"],
    )
    df = feat.merge(risk, on="transaction_id", how="left")

    G = build_account_device_graph(df)
    hubs_df = summarize_device_hubs(G)
    comp_df, acct_clusters_df = summarize_connected_components(G)
    top_cluster_dev = plot_top_suspicious_cluster(G, hubs_df)

    hubs_df.to_parquet(processed_dir / "graph_device_hubs.parquet", index=False)
    acct_clusters_df.to_parquet(processed_dir / "graph_account_clusters.parquet", index=False)

    num_accounts = sum(1 for _, d in G.nodes(data=True) if d.get("node_type") == "account")
    num_devices = sum(1 for _, d in G.nodes(data=True) if d.get("node_type") == "device")

    summary = {
        "total_nodes": G.number_of_nodes(),
        "account_nodes": num_accounts,
        "device_nodes": num_devices,
        "total_edges": G.number_of_edges(),
        "network_density": round(float(nx.density(G)), 8) if G.number_of_nodes() > 1 else 0.0,
        "num_connected_components": len(comp_df),
        "largest_component_accounts": int(comp_df["num_accounts"].max()) if not comp_df.empty else 0,
        "top_suspicious_device_cluster": top_cluster_dev,
    }
    (processed_dir / "graph_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    write_graph_report(summary, hubs_df, comp_df)
    logger.info("Phase 5 Graph Analysis complete: %s", summary)
    return summary


def write_graph_report(
    summary: dict,
    hubs_df: pd.DataFrame,
    comp_df: pd.DataFrame,
    report_path: Path = REPORT_PATH,
) -> None:
    """Write Phase 5 graph analysis findings and metric limitations."""
    non_generic_top = hubs_df[
        (~hubs_df["is_generic_os"]) & (hubs_df["distinct_accounts"] >= 5)
    ].head(10)

    lines = [
        "# Phase 5: Entity Relationship & Graph Analysis Report",
        "",
        "## 1. Global Bipartite Graph Statistics (`proxy_account_id` <-> `device_info`)",
        f"- **Total Nodes:** {summary['total_nodes']:,} ({summary['account_nodes']:,} proxy accounts, {summary['device_nodes']:,} devices)",
        f"- **Total Edges (unique account-device pairs):** {summary['total_edges']:,}",
        f"- **Network Density:** {summary['network_density']}",
        f"- **Connected Components:** {summary['num_connected_components']:,}",
        f"- **Largest Component Size:** {summary['largest_component_accounts']:,} accounts (driven by generic OS labels like `Windows` / `iOS Device`)",
        "",
        "## 2. Top Specific Shared-Device Hubs (>= 5 Accounts, Excluding Generic OS Strings)",
        "| Device Info | Distinct Accounts | Total Tx | Fraud Tx | Fraud Rate % | Avg Risk Score |",
        "|---|---|---|---|---|---|",
    ]
    for r in non_generic_top.itertuples(index=False):
        lines.append(
            f"| `{r.device_info}` | {r.distinct_accounts} | {r.total_tx} | {r.fraud_tx} | {r.fraud_rate_pct}% | {r.avg_risk_score} |"
        )

    lines.extend([
        "",
        "## 3. Visualisation: Top High-Risk Shared-Device Cluster",
        "![Suspicious Device Cluster](figures/06_suspicious_device_cluster.png)",
        "",
        "## 4. Metric Relevance & Limitations",
        "- **Degree Centrality:** Identifies devices shared across many accounts. However, high centrality alone does **not** prove fraud—generic labels (`Windows`, `iOS Device`, `MacOS`) naturally have high degree across legitimate users.",
        "- **Connected Components:** Reveals isolated device-sharing rings vs. giant platform components.",
        "- **Coverage Limitation:** Only ~24.4% of IEEE-CIS transactions include `transaction_identity` records; transactions without `device_info` cannot be linked via device edges.",
    ])
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("Graph report written to %s", report_path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    run_graph_analysis()
