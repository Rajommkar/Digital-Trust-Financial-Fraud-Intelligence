# Phase 4: Model Training & Evaluation Report

## 1. Chronological Split Summary (Zero Future Leakage)
- **Train (`tx_day <= 120`):** 414,542 rows (fraud rate: 3.52%)
- **Validation (`121 <= tx_day <= 150`):** 83,571 rows (fraud rate: 3.41%)
- **Test (`tx_day >= 151`):** 92,427 rows (fraud rate: 3.48%)

## 2. Why Accuracy Is Misleading (Imbalanced Fraud)
With ~3.5% fraud, a trivial classifier predicting 'Non-Fraud' for every transaction achieves ~96.5% accuracy while catching **0%** of fraud. Therefore, we evaluate **PR-AUC (Average Precision)**, **ROC-AUC**, **Precision**, **Recall**, **F1**, **FPR**, and **FNR**.

## 3. Unseen Test Set Comparison (Validation-Tuned Threshold)
| Model | ROC-AUC | PR-AUC | Precision | Recall | F1 | FPR | FNR | Tuned Threshold |
|---|---|---|---|---|---|---|---|---|
| Logistic Regression (Baseline) | 0.7757 | 0.1061 | 0.1527 | 0.2546 | 0.1909 | 0.0509 | 0.7454 | 0.7893 |
| Random Forest | 0.8733 | 0.4448 | 0.5174 | 0.4161 | 0.4613 | 0.014 | 0.5839 | 0.6575 |
| LightGBM | 0.8849 | 0.4806 | 0.545 | 0.4469 | 0.4911 | 0.0134 | 0.5531 | 0.7464 |

## 4. Unsupervised Isolation Forest (Test Split)
- **Flagged as Anomalous:** 5,199 (5.62%)
- **Fraud Rate inside Anomalies:** 6.92% vs **Normal:** 3.27%
- **Note:** Isolation Forest detects *statistical unusualness*, not confirmed fraud.

## 5. Top LightGBM Features (Split Gain Count)
| Feature | Importance |
|---|---|
| `card1_freq` | 6816 |
| `acct_past_avg_amt` | 4582 |
| `transaction_amt` | 4317 |
| `acct_past_tx_count` | 3300 |
| `secs_since_prev_tx` | 3037 |
| `d15` | 2965 |
| `amt_to_acct_past_avg` | 2948 |
| `dist1` | 2792 |
| `d4` | 2640 |
| `d2` | 2511 |
| `tx_hour` | 2480 |
| `d10` | 2368 |
| `c13` | 2263 |
| `p_email_freq` | 2173 |
| `d1` | 1707 |

## 6. Model Limitations & Bias
- `class_weight='balanced'` improves recall on minority fraud but produces uncalibrated probabilities that overestimate absolute fraud likelihood; probabilities must be treated as relative ranking signals.
- Models exclude anonymized `V1`-`V339` columns to preserve human-readable explainability for investigators.
- Temporal drift across the 6-month window means thresholds tuned on Month 5 require periodic recalibration.