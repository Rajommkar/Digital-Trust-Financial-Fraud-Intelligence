-- Phase 6: Curated PostgreSQL Views for Power BI Desktop

DROP VIEW IF EXISTS vw_pbi_daily_kpis CASCADE;
DROP VIEW IF EXISTS vw_pbi_channel_device_summary CASCADE;
DROP VIEW IF EXISTS vw_pbi_top_risk_accounts CASCADE;

-- 1. Daily KPI & Risk Trend Mart
CREATE VIEW vw_pbi_daily_kpis AS
SELECT
    t.tx_day,
    COUNT(*) AS total_tx,
    SUM(t.is_fraud) AS fraud_tx,
    ROUND(100.0 * SUM(t.is_fraud) / COUNT(*), 3) AS fraud_rate_pct,
    ROUND(SUM(t.transaction_amt), 2) AS total_amount,
    ROUND(SUM(CASE WHEN t.is_fraud = 1 THEN t.transaction_amt ELSE 0 END), 2) AS fraud_amount,
    SUM(CASE WHEN ra.risk_category = 'High' THEN 1 ELSE 0 END) AS high_risk_tx,
    SUM(CASE WHEN ra.risk_category = 'Medium' THEN 1 ELSE 0 END) AS medium_risk_tx,
    SUM(CASE WHEN ra.risk_category = 'Low' THEN 1 ELSE 0 END) AS low_risk_tx,
    ROUND(AVG(ra.composite_risk_score), 2) AS avg_risk_score
FROM transactions t
LEFT JOIN risk_assessments ra ON t.transaction_id = ra.transaction_id
GROUP BY t.tx_day
ORDER BY t.tx_day;

-- 2. Channel, Device & Risk Tier Summary
CREATE VIEW vw_pbi_channel_device_summary AS
SELECT
    t.product_cd,
    COALESCE(ti.device_type, 'no_identity') AS device_type,
    COALESCE(ra.risk_category, 'Unscored') AS risk_category,
    t.tx_hour,
    COUNT(*) AS total_tx,
    SUM(t.is_fraud) AS fraud_tx,
    ROUND(SUM(t.transaction_amt), 2) AS total_amount,
    ROUND(AVG(ra.composite_risk_score), 2) AS avg_risk_score
FROM transactions t
LEFT JOIN transaction_identity ti ON t.transaction_id = ti.transaction_id
LEFT JOIN risk_assessments ra ON t.transaction_id = ra.transaction_id
GROUP BY t.product_cd, COALESCE(ti.device_type, 'no_identity'), COALESCE(ra.risk_category, 'Unscored'), t.tx_hour;

-- 3. Top 500 High-Risk Proxy Accounts for Investigation Queue
CREATE VIEW vw_pbi_top_risk_accounts AS
SELECT
    pa.proxy_account_id,
    pa.card4 AS card_network,
    pa.card6 AS card_type,
    pa.p_emaildomain,
    COUNT(*) AS total_tx,
    SUM(t.is_fraud) AS fraud_tx,
    ROUND(100.0 * SUM(t.is_fraud) / COUNT(*), 2) AS fraud_rate_pct,
    ROUND(SUM(t.transaction_amt), 2) AS total_amount,
    ROUND(AVG(ra.composite_risk_score), 2) AS avg_risk_score,
    MAX(ra.composite_risk_score) AS max_risk_score,
    SUM(CASE WHEN ra.risk_category = 'High' THEN 1 ELSE 0 END) AS high_risk_tx
FROM transactions t
INNER JOIN proxy_accounts pa ON t.proxy_account_id = pa.proxy_account_id
LEFT JOIN risk_assessments ra ON t.transaction_id = ra.transaction_id
GROUP BY pa.proxy_account_id, pa.card4, pa.card6, pa.p_emaildomain
ORDER BY high_risk_tx DESC, avg_risk_score DESC
LIMIT 500;
