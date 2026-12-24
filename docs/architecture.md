# System Architecture — Digital Trust & Financial Fraud Intelligence Platform

## 1. End-to-End Architecture

```mermaid
flowchart TD
    A["Raw IEEE-CIS CSVs (data/raw/)"] --> B["Audit & Cleaning (src/ingestion, src/preprocessing)"]
    B --> C[("PostgreSQL: proxy_accounts, transactions, transaction_identity, risk_assessments")]
    B --> D["Processed Parquet (data/processed/)"]
    C --> E["SQL Analytics & Power BI Views (sql/)"]
    D --> F["Causal Feature Engineering (src/features/build_features.py)"]
    F --> G["ML & Anomaly Models (LogReg, RF, LightGBM, Isolation Forest)"]
    G --> H["Explainable Risk Scoring (src/risk_scoring/score_transactions.py)"]
    H --> C
    D --> I["NetworkX Entity Graph (src/graph_analysis/build_entity_graph.py)"]
    H --> I
    E --> J["Power BI Desktop (4-Page BI Dashboard)"]
    H --> K["Demo Slice (data/demo/, ~1.7 MB)"]
    I --> K
    K --> L["Streamlit Investigation App (app/main.py)"]
```

## 2. Design Decisions
- **PostgreSQL as Single Source of Truth:** Normalises `proxy_accounts` (`90,375`), `transactions` (`590,540`), `transaction_identity` (`144,233`), and `risk_assessments` (`590,540`) with foreign keys, indexes, and pre-aggregated Power BI views (`vw_pbi_*`).
- **Chronological Splitting (`tx_day`):** Train (`<= 120`), Validation (`121–150`), and Test (`>= 151`) prevent future fraud patterns from leaking into training.
- **Dual-Mode Storage for Deployment:** Full 590k+ records run locally in PostgreSQL and Parquet, while `data/demo/` (~1.7 MB) provides exact full-dataset daily KPIs plus a 25k stratified investigation sample for free Streamlit Community Cloud hosting.
