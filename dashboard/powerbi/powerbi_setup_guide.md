# Power BI Dashboard Setup & DAX Guide

## 1. Connecting Power BI Desktop to PostgreSQL
1. Open **Power BI Desktop** -> **Get Data** -> **PostgreSQL database**.
2. **Server:** `localhost:5432` | **Database:** `fraud_intelligence`.
3. Choose **Import** mode (recommended for fast slicers) and select these curated views:
   - `vw_pbi_daily_kpis`
   - `vw_pbi_channel_device_summary`
   - `vw_pbi_top_risk_accounts`
4. Also import `models/model_metrics.json` (via **Get Data -> JSON**) for Page 4 (Model Performance).

---

## 2. Recommended Power Query Transformations
- In `vw_pbi_daily_kpis`, ensure `tx_day` is **Whole Number** and `fraud_rate_pct` / `total_amount` are **Decimal Number**.
- In `vw_pbi_channel_device_summary`, add a Conditional Column `Time Bucket` on `tx_hour`:
  - `0–5`: `00-05 Late Night`
  - `6–11`: `06-11 Morning`
  - `12–17`: `12-17 Afternoon`
  - `18–23`: `18-23 Evening`

---

## 3. Core DAX Measures

```dax
Total Transactions = SUM(vw_pbi_daily_kpis[total_tx])

Fraud Transactions = SUM(vw_pbi_daily_kpis[fraud_tx])

Fraud Rate % =
DIVIDE([Fraud Transactions], [Total Transactions], 0)

Account Fraud Rate % =
DIVIDE(SUM(vw_pbi_top_risk_accounts[fraud_tx]), SUM(vw_pbi_top_risk_accounts[total_tx]), 0)

Total Transaction Value = SUM(vw_pbi_daily_kpis[total_amount])

Fraud Exposure Value = SUM(vw_pbi_daily_kpis[fraud_amount])

High Risk Transactions = SUM(vw_pbi_daily_kpis[high_risk_tx])

High Risk Share % =
DIVIDE([High Risk Transactions], [Total Transactions], 0)
```

---

## 4. 4-Page Dashboard Blueprint

### Page 1: Executive Overview
- **KPI Cards:** `Total Transactions`, `Fraud Transactions`, `Fraud Rate %`, `Total Transaction Value`, `High Risk Transactions`
- **Line Chart:** `tx_day` (X) vs `fraud_rate_pct` and `high_risk_tx` (Y)
- **Donut Chart:** Risk Tier distribution (`High`, `Medium`, `Low`)

### Page 2: Transaction Intelligence
- **Clustered Bar Chart:** `product_cd` vs `Fraud Rate %` and `Total Transactions`
- **Column Chart:** `Time Bucket` vs `Fraud Rate %`
- **Matrix:** `device_type` × `product_cd` showing `Total Transactions` and `Fraud Rate %`

### Page 3: Risk Analysis & Investigation Priorities
- **Table:** Top High-Risk Proxy Accounts (`vw_pbi_top_risk_accounts`) sorted by `high_risk_tx` and `avg_risk_score`
- **Scatter Plot:** `total_amount` (X) vs `avg_risk_score` (Y), sized by `high_risk_tx`
- **Slicers:** `card_network`, `card_type`, `risk_category`

### Page 4: Model Performance (Unseen Test Split)
- **Comparison Table / Bar Chart** from `model_metrics.json`:
  - Logistic Regression (ROC-AUC: `0.7757`, PR-AUC: `0.1061`, F1: `0.1909`)
  - Random Forest (ROC-AUC: `0.8733`, PR-AUC: `0.4448`, F1: `0.4613`)
  - LightGBM (ROC-AUC: `0.8849`, PR-AUC: `0.4806`, F1: `0.4911`)
- **Confusion Matrix Summary Card** for LightGBM (Test Split: `TP=1,436`, `FP=1,199`, `FN=1,777`, `TN=88,015`).
