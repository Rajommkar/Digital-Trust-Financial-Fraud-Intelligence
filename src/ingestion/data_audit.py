"""Raw data quality audit for the IEEE-CIS Fraud Detection dataset.

Inspects schemas, primary key integrity, join coverage, target balance,
missingness, invalid values, and temporal bounds without modifying raw files.
"""

from __future__ import annotations

import logging
from pathlib import Path
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

RAW_DIR = Path("data/raw")
REPORT_PATH = Path("docs/raw_data_audit_report.md")


def audit_ieee_cis(raw_dir: Path = RAW_DIR) -> dict:
    """Run a comprehensive quality audit on raw transaction and identity CSVs."""
    tx_path = raw_dir / "train_transaction.csv"
    id_path = raw_dir / "train_identity.csv"

    if not tx_path.exists() or not id_path.exists():
        raise FileNotFoundError(
            f"Expected raw files in {raw_dir}: train_transaction.csv and train_identity.csv"
        )

    logger.info("Loading train_transaction.csv (this may take a few seconds)...")
    tx = pd.read_csv(tx_path, low_memory=False)
    logger.info("Loading train_identity.csv...")
    ident = pd.read_csv(id_path, low_memory=False)

    # 1. Shape & PK integrity
    tx_rows, tx_cols = tx.shape
    id_rows, id_cols = ident.shape
    tx_pk_unique = tx["TransactionID"].is_unique
    id_pk_unique = ident["TransactionID"].is_unique

    # 2. Join coverage
    matched_ids = tx["TransactionID"].isin(ident["TransactionID"]).sum()
    join_coverage_pct = (matched_ids / tx_rows) * 100.0
    orphan_id_rows = (~ident["TransactionID"].isin(tx["TransactionID"])).sum()

    # 3. Target balance
    fraud_counts = tx["isFraud"].value_counts().to_dict()
    fraud_rate_pct = (fraud_counts.get(1, 0) / tx_rows) * 100.0

    # 4. Temporal & Amount sanity
    dt_min = int(tx["TransactionDT"].min())
    dt_max = int(tx["TransactionDT"].max())
    dt_span_days = (dt_max - dt_min) / 86400.0
    dt_monotonic = bool(tx["TransactionDT"].is_monotonic_increasing)

    amt_min = float(tx["TransactionAmt"].min())
    amt_median = float(tx["TransactionAmt"].median())
    amt_max = float(tx["TransactionAmt"].max())
    amt_non_positive = int((tx["TransactionAmt"] <= 0).sum())
    amt_nulls = int(tx["TransactionAmt"].isna().sum())

    # 5. Duplicates
    tx_dup_rows = int(tx.duplicated().sum())
    id_dup_rows = int(ident.duplicated().sum())

    # 6. Missingness summary
    core_tx_cols = [
        "TransactionID", "isFraud", "TransactionDT", "TransactionAmt",
        "ProductCD", "card1", "card2", "card3", "card4", "card5", "card6",
        "addr1", "addr2", "dist1", "dist2", "P_emaildomain", "R_emaildomain",
    ]
    core_missing = {
        col: round(float(tx[col].isna().mean() * 100.0), 2)
        for col in core_tx_cols
        if col in tx.columns
    }

    id_core_cols = ["TransactionID", "DeviceType", "DeviceInfo"]
    id_core_missing = {
        col: round(float(ident[col].isna().mean() * 100.0), 2)
        for col in id_core_cols
        if col in ident.columns
    }

    v_cols = [c for c in tx.columns if c.startswith("V")]
    v_high_missing = sum(1 for c in v_cols if tx[c].isna().mean() > 0.50)

    id_anon_cols = [c for c in ident.columns if c.startswith("id_")]
    id_high_missing = sum(1 for c in id_anon_cols if ident[c].isna().mean() > 0.50)

    # 7. Cardinality of key entity columns
    card1_nunique = int(tx["card1"].nunique(dropna=True))
    p_email_nunique = int(tx["P_emaildomain"].nunique(dropna=True))
    device_info_nunique = int(ident["DeviceInfo"].nunique(dropna=True))

    summary = {
        "tx_rows": tx_rows,
        "tx_cols": tx_cols,
        "id_rows": id_rows,
        "id_cols": id_cols,
        "tx_pk_unique": tx_pk_unique,
        "id_pk_unique": id_pk_unique,
        "matched_ids": int(matched_ids),
        "join_coverage_pct": round(join_coverage_pct, 2),
        "orphan_id_rows": int(orphan_id_rows),
        "fraud_count": int(fraud_counts.get(1, 0)),
        "non_fraud_count": int(fraud_counts.get(0, 0)),
        "fraud_rate_pct": round(fraud_rate_pct, 3),
        "dt_min": dt_min,
        "dt_max": dt_max,
        "dt_span_days": round(dt_span_days, 2),
        "dt_monotonic": dt_monotonic,
        "amt_min": amt_min,
        "amt_median": amt_median,
        "amt_max": amt_max,
        "amt_non_positive": amt_non_positive,
        "amt_nulls": amt_nulls,
        "tx_dup_rows": tx_dup_rows,
        "id_dup_rows": id_dup_rows,
        "core_missing_pct": core_missing,
        "id_core_missing_pct": id_core_missing,
        "v_cols_total": len(v_cols),
        "v_cols_gt50pct_missing": v_high_missing,
        "id_anon_cols_total": len(id_anon_cols),
        "id_anon_cols_gt50pct_missing": id_high_missing,
        "card1_nunique": card1_nunique,
        "p_email_nunique": p_email_nunique,
        "device_info_nunique": device_info_nunique,
    }
    return summary


def write_audit_report(summary: dict, output_path: Path = REPORT_PATH) -> None:
    """Write a structured Markdown audit report to docs/."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Raw Data Quality Audit Report (IEEE-CIS)",
        "",
        "## 1. Dataset Dimensions & Key Integrity",
        f"- **train_transaction.csv:** {summary['tx_rows']:,} rows x {summary['tx_cols']} columns",
        f"- **train_identity.csv:** {summary['id_rows']:,} rows x {summary['id_cols']} columns",
        f"- **TransactionID unique in transactions:** {summary['tx_pk_unique']}",
        f"- **TransactionID unique in identity:** {summary['id_pk_unique']}",
        f"- **Identity join coverage:** {summary['matched_ids']:,} / {summary['tx_rows']:,} ({summary['join_coverage_pct']}%)",
        f"- **Orphan identity rows (no matching transaction):** {summary['orphan_id_rows']}",
        f"- **Exact duplicate rows (tx / identity):** {summary['tx_dup_rows']} / {summary['id_dup_rows']}",
        "",
        "## 2. Target Distribution (`isFraud`)",
        f"- **Non-Fraud (0):** {summary['non_fraud_count']:,}",
        f"- **Fraud (1):** {summary['fraud_count']:,}",
        f"- **Fraud Rate:** {summary['fraud_rate_pct']}%",
        "",
        "## 3. Temporal & Amount Validation",
        f"- **TransactionDT range:** {summary['dt_min']:,} to {summary['dt_max']:,} seconds (~{summary['dt_span_days']} days)",
        f"- **TransactionDT monotonic increasing:** {summary['dt_monotonic']}",
        f"- **TransactionAmt min / median / max:** {summary['amt_min']} / {summary['amt_median']} / {summary['amt_max']}",
        f"- **TransactionAmt <= 0 count:** {summary['amt_non_positive']} | Nulls: {summary['amt_nulls']}",
        "",
        "## 4. Entity Cardinality",
        f"- **Distinct `card1`:** {summary['card1_nunique']:,}",
        f"- **Distinct `P_emaildomain`:** {summary['p_email_nunique']:,}",
        f"- **Distinct `DeviceInfo`:** {summary['device_info_nunique']:,}",
        "",
        "## 5. Missingness Overview",
        f"- **`V1`-`V339` columns with >50% missing:** {summary['v_cols_gt50pct_missing']} / {summary['v_cols_total']}",
        f"- **`id_01`-`id_38` columns with >50% missing:** {summary['id_anon_cols_gt50pct_missing']} / {summary['id_anon_cols_total']}",
        "",
        "### Core Transaction Columns Missingness (%)",
        "| Column | Missing % |",
        "|---|---|",
    ]
    for col, pct in summary["core_missing_pct"].items():
        lines.append(f"| `{col}` | {pct}% |")

    lines.extend([
        "",
        "### Core Identity Columns Missingness (%)",
        "| Column | Missing % |",
        "|---|---|",
    ])
    for col, pct in summary["id_core_missing_pct"].items():
        lines.append(f"| `{col}` | {pct}% |")

    output_path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("Audit report written to %s", output_path)


if __name__ == "__main__":
    audit_summary = audit_ieee_cis()
    write_audit_report(audit_summary)
    print("AUDIT_COMPLETE")
    for k, v in audit_summary.items():
        if not isinstance(v, dict):
            print(f"  {k}: {v}")
