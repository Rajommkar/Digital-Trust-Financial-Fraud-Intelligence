# Phase 3: Exploratory Data Analysis (EDA) Report

All visualisations were generated reproducibly from `data/processed/transactions_clean.parquet` and `data/processed/identity_clean.parquet`.

---

## Chart 1: Transaction Amount Distribution (`01_amount_distribution.png`)
![Transaction Amount Distribution](figures/01_amount_distribution.png)

1. **What does the chart show?**
   A log10-transformed density and boxplot comparison of `TransactionAmt` between Non-Fraud (median: 68.5, mean: 134.51) and Fraud (median: 75.0, mean: 149.24). Both distributions are heavily right-skewed, with fraud slightly shifted toward higher amounts and exhibiting secondary peaks.
2. **Why is the pattern important?**
   Raw transaction amounts alone cannot separate fraud from legitimate spending—both overlap heavily between $20 and $200. However, extreme right-tail amounts and deviations from an account's *own* baseline carry signal.
3. **Business / investigation insight:**
   Static amount thresholds (e.g., "flag everything > $500") would overwhelm investigators with false positives. Relative amount deviation (e.g., ratio to account historical average/median) is far more actionable.
4. **Next analysis:**
   Engineer `amt_to_account_avg_ratio` and `amt_zscore_by_account` using strictly past transactions in Phase 4.

---

## Chart 2: Product Category & Identity Segment Risk (`02_product_and_identity_risk.png`)
![Product and Identity Risk](figures/02_product_and_identity_risk.png)

1. **What does the chart show?**
   `ProductCD = C` has an **11.69%** fraud rate despite representing only 11.6% of total transactions, whereas `W` (74.5% of volume) has a **2.04%** fraud rate. Similarly, transactions with captured device identity (`mobile`: **10.17%**, `desktop`: **6.52%**) have 3x–5x higher fraud rates than `No Identity` (**2.09%**).
2. **Why is the pattern important?**
   Risk is not uniformly distributed across channels. Digital/identity-captured channels (`C`, `S`, `H`, `mobile`) concentrate fraud risk.
3. **Business / investigation insight:**
   Investigator queues and risk thresholds should account for product channel and device capture context rather than treating all transactions identically.
4. **Next analysis:**
   Include `product_cd`, `device_type`, and `has_identity` flags in both supervised models and risk-scoring explainability.

---

## Chart 3: Temporal Cycles & 182-Day Trend (`03_temporal_patterns.png`)
![Temporal Patterns](figures/03_temporal_patterns.png)

1. **What does the chart show?**
   The relative 24-hour cycle shows transaction volume peaking mid-cycle while fraud rate spikes to ~7% during hours 6–11 (low-volume window). Across the 182-day window, the 7-day rolling fraud rate fluctuates between ~2.5% and ~5.0%.
2. **Why is the pattern important?**
   Because fraud rate shifts over time (concept/temporal drift), a random train/test split would leak future fraud waves into training and overestimate real-world performance.
3. **Business / investigation insight:**
   Monitoring rolling 7-day fraud rates helps operations spot emerging attack waves early (e.g., around Days 59–65 and Days 114–117).
4. **Next analysis:**
   Enforce a **strictly chronological train/validation/test split** in Phase 4 (e.g., Days 1–120 train, Days 121–150 validation, Days 151–182 test).

---

## Chart 4: Email Domain & Missingness Signals (`04_email_and_missingness_signals.png`)
![Email and Missingness Signals](figures/04_email_and_missingness_signals.png)

1. **What does the chart show?**
   Certain `P_emaildomain` values (e.g., `protonmail.com`, `mail.com`, `outlook.es`, `aim.com`) show substantially elevated fraud rates compared to mainstream domains. Furthermore, **missing `addr1`** and **present `R_emaildomain`** are both associated with dramatically higher fraud rates.
2. **Why is the pattern important?**
   In fraud analytics, *missingness is often informative*, not random! Blindly imputing `addr1` or `R_emaildomain` without preserving missingness indicators would destroy a strong predictive signal.
3. **Business / investigation insight:**
   Missing billing address (`addr1`) combined with cross-border/anonymous email domains is a classic high-risk indicator for investigators.
4. **Next analysis:**
   Create explicit `is_addr1_missing` and `has_r_email` binary features before imputation in Phase 4.

---

## Chart 5: Spearman Correlation Heatmap (`05_correlation_heatmap.png`)
![Correlation Heatmap](figures/05_correlation_heatmap.png)

1. **What does the chart show?**
   Spearman rank correlations among core numeric features (`transaction_amt`, `C1–C14`, `D1–D15`) and `is_fraud`. Many `C`-features (`C1`, `C2`, `C6`, `C14`) are strongly inter-correlated (>0.80), while `D1`/`D10`/`D15` show negative correlation with `is_fraud` (newer/shorter-tenure cards are riskier).
2. **Why is the pattern important?**
   High multicollinearity among `C` features affects linear models (Logistic Regression) and dilutes feature importance if unaddressed, while tree models handle it better.
3. **Business / investigation insight:**
   Newer cards/accounts (low `D1` days since card start) warrant tighter scrutiny than established accounts.
4. **Next analysis:**
   Use regularisation (`L2`) and scaling for our Logistic Regression baseline, and test tree-based models (Random Forest, LightGBM) in Phase 4.
