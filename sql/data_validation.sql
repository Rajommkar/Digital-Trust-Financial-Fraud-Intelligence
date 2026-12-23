-- Data Validation Checks for PostgreSQL Tables (Phase 2 QA)

-- 1. Table row counts
SELECT 'proxy_accounts' AS table_name, COUNT(*) AS row_count FROM proxy_accounts
UNION ALL
SELECT 'transactions', COUNT(*) FROM transactions
UNION ALL
SELECT 'transaction_identity', COUNT(*) FROM transaction_identity
UNION ALL
SELECT 'vw_transaction_enriched', COUNT(*) FROM vw_transaction_enriched;

-- 2. Fraud label distribution
SELECT
    is_fraud,
    COUNT(*) AS tx_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 3) AS pct_share
FROM transactions
GROUP BY is_fraud
ORDER BY is_fraud;

-- 3. Invalid amount or temporal bounds check (expect 0 invalid rows)
SELECT
    SUM(CASE WHEN transaction_amt <= 0 THEN 1 ELSE 0 END) AS non_positive_amounts,
    SUM(CASE WHEN transaction_dt < 0 THEN 1 ELSE 0 END) AS negative_dt,
    MIN(transaction_dt) AS min_dt,
    MAX(transaction_dt) AS max_dt,
    MIN(tx_day) AS min_day,
    MAX(tx_day) AS max_day
FROM transactions;

-- 4. Referential integrity / orphan checks (expect 0 orphans)
SELECT
    (SELECT COUNT(*) FROM transactions t LEFT JOIN proxy_accounts p ON t.proxy_account_id = p.proxy_account_id WHERE p.proxy_account_id IS NULL) AS orphan_tx_accounts,
    (SELECT COUNT(*) FROM transaction_identity ti LEFT JOIN transactions t ON ti.transaction_id = t.transaction_id WHERE t.transaction_id IS NULL) AS orphan_identity_rows;
