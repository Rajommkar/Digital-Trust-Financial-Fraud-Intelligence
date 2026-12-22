# Data Directory

## Structure
- `raw/`: Place the downloaded IEEE-CIS Fraud Detection CSV files here (`train_transaction.csv`, `train_identity.csv`). Raw files are gitignored and must **never** be modified manually.
- `processed/`: Cleaned, validated, and feature-engineered Parquet/CSV outputs generated reproducibly by `src/` scripts.

## Dataset Source
- **Name:** IEEE-CIS Fraud Detection
- **Source:** Kaggle (`ieee-fraud-detection`)
- **Files Used:** `train_transaction.csv`, `train_identity.csv`
- **Note:** Only `train_*` files contain the ground-truth `isFraud` label and are used for time-aware training, validation, and testing.
