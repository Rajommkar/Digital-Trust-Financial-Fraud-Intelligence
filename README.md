# Digital Trust & Financial Fraud Intelligence Platform

An end-to-end **analytical decision-support platform** for financial transaction monitoring, behavioural fraud risk scoring, entity-relationship investigation, and business intelligence—built on the **IEEE-CIS Fraud Detection** dataset (`590,540` transactions, `3.499%` fraud rate).

> **Live Interactive Investigation App:** [Digital Trust & Fraud Intelligence (Streamlit Cloud)](https://digital-trust-financial-fraud-intelligence-7uyq8kxafhbqvsvmu9n.streamlit.app/)

> **Core Principle:** This platform surfaces **explainable, prioritised risk assessments** to support human fraud investigators—it is not an autonomous blocking engine, and model scores are not proof of fraud.

---

## Key Capabilities & Tech Stack

- **Data Engineering & PostgreSQL:** Reproducible ingestion, quality audit, normalised 5-table relational schema (`proxy_accounts`, `transactions`, `transaction_identity`, `risk_assessments`, `investigation_records`), bulk `psycopg` `COPY`, and SQL validation checks.
- **Advanced SQL Analytics:** 8 business-driven PostgreSQL queries (`INNER JOIN`, `LEFT JOIN`, CTEs, `RANK()`/`DENSE_RANK()`, `LAG()`, rolling 7-day windows, `PERCENTILE_CONT`) + Power BI views.
- **Leakage-Free Feature Engineering:** Chronological split (`Train <= Day 120`, `Val 121–150`, `Test >= 151`), causal account velocity (`1h`, `24h`, `<=5m` rapid repeat), causal amount spike (`>=3x` past average), informative missingness flags, and train-only frequency encodings.
- **Machine Learning & Anomaly Detection:** Baseline Logistic Regression, Random Forest, LightGBM (early stopping on Validation PR-AUC), and unsupervised Isolation Forest.
- **Explainable Risk Scoring:** Transparent `0–100` Analytical Prioritisation Score (`55%` LightGBM + `20%` Isolation Forest + `25%` behavioural indicators) with human-readable `reason_codes`.
- **Entity Relationship Intelligence:** NetworkX bipartite graph (`proxy_account_id <-> device_info`) with `37,389` nodes, `57,820` edges, connected components, and generic-OS filtering.
- **BI & Investigation UI:** 4-page Power BI setup + 5-page interactive **Streamlit** application (`app/main.py`).

---

## Observed Results (Unseen Chronological Test Split, `n = 92,427`)

| Model | ROC-AUC | PR-AUC | Precision | Recall | F1-Score | FPR |
|---|---:|---:|---:|---:|---:|---:|
| Logistic Regression (Baseline) | 0.7757 | 0.1061 | 15.27% | 25.46% | 0.1909 | 5.09% |
| Random Forest | 0.8733 | 0.4448 | 51.74% | 41.61% | 0.4613 | 1.40% |
| **LightGBM** | **0.8849** | **0.4806** | **54.50%** | **44.69%** | **0.4911** | **1.34%** |

- **Isolation Forest (Unsupervised):** Flagged `5.62%` of Test transactions as anomalous, achieving a **6.92%** fraud rate inside anomalies vs **3.27%** inside normal transactions.
- **Composite Risk Tier Validation (Unseen Test Split):**
  - **High Risk (`>= 65`, `1,883` tx):** **64.10%** fraud rate
  - **Medium Risk (`35–64.99`, `6,339` tx):** **12.38%** fraud rate
  - **Low Risk (`< 35`, `84,205` tx):** **1.45%** fraud rate

---

## Project Structure

```text
├── app/                      # 5-page Streamlit investigation application
├── dashboard/powerbi/        # Power BI setup guide, Power Query & DAX measures
├── data/
│   ├── demo/                 # Lightweight ~1.7 MB artifacts for Streamlit Cloud
│   ├── raw/                  # Raw IEEE-CIS CSVs (gitignored)
│   └── processed/            # Cleaned Parquet & feature matrices (gitignored)
├── docs/                     # Audit, EDA, SQL, Model Eval, Graph, Architecture, Limitations
├── models/                   # Model metrics JSON (binaries gitignored)
├── sql/                      # Schema, validation, analytical queries, Power BI views
├── src/
│   ├── ingestion/            # Data audit, DB utils, PostgreSQL COPY loader, demo prep
│   ├── preprocessing/        # Cleaning pipeline & EDA visualisations
│   ├── features/             # Causal feature engineering & chronological splitting
│   ├── models/               # LogReg, Random Forest, LightGBM, Isolation Forest
│   ├── risk_scoring/         # 0-100 composite score & reason codes
│   └── graph_analysis/       # NetworkX entity-device graph & cluster detection
└── tests/                    # pytest unit & integration tests (12 tests)
```

---

## Local Setup & Execution

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Configure PostgreSQL (.env) and download IEEE-CIS train_*.csv into data/raw/
Copy-Item .env.example .env

# 3. Run pipeline end-to-end
python -m src.ingestion.data_audit
python -m src.ingestion.load_to_postgres
python -m src.ingestion.run_sql_analytics
python -m src.preprocessing.eda_analysis
python -m src.features.build_features
python -m src.models.train_models
python -m src.risk_scoring.score_transactions
python -m src.graph_analysis.build_entity_graph

# 4. Run tests & launch Streamlit
pytest -v
streamlit run app/main.py
```

---

## Free Deployment (Streamlit Community Cloud)

The repository includes `data/demo/` (~1.7 MB) and `models/model_metrics.json`, allowing `app/main.py` to run on **Streamlit Community Cloud** without requiring a live cloud PostgreSQL instance:
1. Push repository to GitHub (already on `main`).
2. Go to [share.streamlit.io](https://share.streamlit.io) -> **New app**.
3. Select repository `Rajommkar/Digital-Trust-Financial-Fraud-Intelligence`, branch `main`, main file `app/main.py`, and deploy.

---

## Documentation & Reports

- [System Architecture](docs/architecture.md)
- [Raw Data Quality Audit](docs/raw_data_audit_report.md)
- [SQL Analytical Findings](docs/sql_analytics_results.md)
- [Exploratory Data Analysis (EDA)](docs/eda_report.md)
- [Model Evaluation Report](docs/model_evaluation.md)
- [Entity Graph Analysis Report](docs/graph_analysis_report.md)
- [Power BI Setup & DAX Guide](dashboard/powerbi/powerbi_setup_guide.md)
- [Limitations & Responsible AI](docs/limitations.md)

---

## Dashboard & Visual Highlights

### Power BI Executive & Analytical Dashboards (`dashboard/powerbi/fraud_intelligence_dashboard.pbix`)
| Page 1: Executive Overview | Page 2: Transaction Intelligence |
|---|---|
| ![Power BI Executive Overview](dashboard/powerbi/screenshots/page1_overview.png) | ![Power BI Transaction Intelligence](dashboard/powerbi/screenshots/page2_transaction_intel.png) |

| Page 3: Risk Analysis | Page 4: Model Performance |
|---|---|
| ![Power BI Risk Analysis](dashboard/powerbi/screenshots/page3_risk_analysis.png) | ![Power BI Model Performance](dashboard/powerbi/screenshots/page4_model_performance.png) |
