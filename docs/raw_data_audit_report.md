# Raw Data Quality Audit Report (IEEE-CIS)

## 1. Dataset Dimensions & Key Integrity
- **train_transaction.csv:** 590,540 rows x 394 columns
- **train_identity.csv:** 144,233 rows x 41 columns
- **TransactionID unique in transactions:** True
- **TransactionID unique in identity:** True
- **Identity join coverage:** 144,233 / 590,540 (24.42%)
- **Orphan identity rows (no matching transaction):** 0
- **Exact duplicate rows (tx / identity):** 0 / 0

## 2. Target Distribution (`isFraud`)
- **Non-Fraud (0):** 569,877
- **Fraud (1):** 20,663
- **Fraud Rate:** 3.499%

## 3. Temporal & Amount Validation
- **TransactionDT range:** 86,400 to 15,811,131 seconds (~182.0 days)
- **TransactionDT monotonic increasing:** True
- **TransactionAmt min / median / max:** 0.251 / 68.769 / 31937.391
- **TransactionAmt <= 0 count:** 0 | Nulls: 0

## 4. Entity Cardinality
- **Distinct `card1`:** 13,553
- **Distinct `P_emaildomain`:** 59
- **Distinct `DeviceInfo`:** 1,786

## 5. Missingness Overview
- **`V1`-`V339` columns with >50% missing:** 159 / 339
- **`id_01`-`id_38` columns with >50% missing:** 12 / 38

### Core Transaction Columns Missingness (%)
| Column | Missing % |
|---|---|
| `TransactionID` | 0.0% |
| `isFraud` | 0.0% |
| `TransactionDT` | 0.0% |
| `TransactionAmt` | 0.0% |
| `ProductCD` | 0.0% |
| `card1` | 0.0% |
| `card2` | 1.51% |
| `card3` | 0.27% |
| `card4` | 0.27% |
| `card5` | 0.72% |
| `card6` | 0.27% |
| `addr1` | 11.13% |
| `addr2` | 11.13% |
| `dist1` | 59.65% |
| `dist2` | 93.63% |
| `P_emaildomain` | 15.99% |
| `R_emaildomain` | 76.75% |

### Core Identity Columns Missingness (%)
| Column | Missing % |
|---|---|
| `TransactionID` | 0.0% |
| `DeviceType` | 2.37% |
| `DeviceInfo` | 17.73% |