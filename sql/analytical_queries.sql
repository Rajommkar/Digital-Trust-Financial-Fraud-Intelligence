-- Phase 3: Advanced SQL Analytical Queries
-- Digital Trust & Financial Fraud Intelligence Platform (PostgreSQL)

-- ============================================================================
-- Q1: Fraud Rate and Transaction Value Share by Product Category (ProductCD)
-- Business Purpose: Identify which product lines carry disproportionate fraud
-- risk and financial exposure for investigator prioritisation.
-- Techniques: GROUP BY, Aggregate functions, Window SUM() OVER ()
-- ============================================================================
SELECT
    product_cd,
    COUNT(*) AS total_tx,
    SUM(is_fraud) AS fraud_tx,
    ROUND(100.0 * SUM(is_fraud) / COUNT(*), 2) AS fraud_rate_pct,
    ROUND(SUM(transaction_amt), 2) AS total_amount,
    ROUND(SUM(CASE WHEN is_fraud = 1 THEN transaction_amt ELSE 0 END), 2) AS fraud_amount,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS tx_share_pct
FROM transactions
GROUP BY product_cd
ORDER BY fraud_rate_pct DESC;

-- ============================================================================
-- Q2: Top 15 High-Risk Proxy Accounts by Fraud Frequency & Exposure
-- Business Purpose: Pinpoint repeat-offending or compromised proxy accounts
-- (card1 + addr1 + email) that warrant immediate entity-level review.
-- Techniques: INNER JOIN, GROUP BY, HAVING, Window RANK()
-- ============================================================================
SELECT
    pa.proxy_account_id,
    pa.card4 AS card_network,
    pa.card6 AS card_type,
    pa.p_emaildomain,
    COUNT(*) AS total_tx,
    SUM(t.is_fraud) AS fraud_tx,
    ROUND(100.0 * SUM(t.is_fraud) / COUNT(*), 2) AS fraud_rate_pct,
    ROUND(SUM(t.transaction_amt), 2) AS total_amt,
    RANK() OVER (ORDER BY SUM(t.is_fraud) DESC, SUM(t.transaction_amt) DESC) AS risk_rank
FROM transactions t
INNER JOIN proxy_accounts pa ON t.proxy_account_id = pa.proxy_account_id
GROUP BY pa.proxy_account_id, pa.card4, pa.card6, pa.p_emaildomain
HAVING SUM(t.is_fraud) >= 5
ORDER BY risk_rank
LIMIT 15;

-- ============================================================================
-- Q3: Temporal Risk Patterns by Time-of-Day Bucket
-- Business Purpose: Detect off-hour or overnight spikes in fraud rate to
-- inform time-based risk rules and staffing.
-- Techniques: CASE statement, GROUP BY, Aggregate functions
-- ============================================================================
SELECT
    CASE
        WHEN tx_hour BETWEEN 0 AND 5 THEN '00-05 Late Night'
        WHEN tx_hour BETWEEN 6 AND 11 THEN '06-11 Morning'
        WHEN tx_hour BETWEEN 12 AND 17 THEN '12-17 Afternoon'
        ELSE '18-23 Evening'
    END AS time_bucket,
    COUNT(*) AS total_tx,
    SUM(is_fraud) AS fraud_tx,
    ROUND(100.0 * SUM(is_fraud) / COUNT(*), 2) AS fraud_rate_pct,
    ROUND(AVG(transaction_amt), 2) AS avg_amount
FROM transactions
GROUP BY 1
ORDER BY fraud_rate_pct DESC;

-- ============================================================================
-- Q4: Fraud vs. Non-Fraud Behavioural & Amount Comparison
-- Business Purpose: Quantify how transaction amount and historical counters
-- (C1, C13, D1) differ between legitimate and fraudulent activity.
-- Techniques: GROUP BY, PERCENTILE_CONT, AVG, STDDEV
-- ============================================================================
SELECT
    CASE WHEN is_fraud = 1 THEN 'Fraud' ELSE 'Non-Fraud' END AS tx_class,
    COUNT(*) AS tx_count,
    ROUND(AVG(transaction_amt), 2) AS avg_amt,
    ROUND(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY transaction_amt)::NUMERIC, 2) AS median_amt,
    ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY transaction_amt)::NUMERIC, 2) AS p95_amt,
    ROUND(AVG(c1), 2) AS avg_c1_count,
    ROUND(AVG(c13), 2) AS avg_c13_count,
    ROUND(AVG(d1), 2) AS avg_d1_days_since_card
FROM transactions
GROUP BY is_fraud
ORDER BY is_fraud;

-- ============================================================================
-- Q5: Identity Coverage & Device Type Risk Profile
-- Business Purpose: Evaluate whether transactions with captured device
-- identity behave differently from card-not-present / non-identity traffic.
-- Techniques: LEFT JOIN, CASE, GROUP BY
-- ============================================================================
SELECT
    CASE
        WHEN ti.transaction_id IS NULL THEN 'No Identity Record'
        ELSE COALESCE(ti.device_type, 'identity_unknown_device')
    END AS identity_segment,
    COUNT(*) AS total_tx,
    SUM(t.is_fraud) AS fraud_tx,
    ROUND(100.0 * SUM(t.is_fraud) / COUNT(*), 2) AS fraud_rate_pct,
    ROUND(AVG(t.transaction_amt), 2) AS avg_amt
FROM transactions t
LEFT JOIN transaction_identity ti ON t.transaction_id = ti.transaction_id
GROUP BY 1
ORDER BY fraud_rate_pct DESC;

-- ============================================================================
-- Q6: Shared Device Investigation (Devices Linked to Multiple Proxy Accounts)
-- Business Purpose: Surface devices shared across many distinct accounts, a
-- classic indicator of device farms or coordinated fraud rings.
-- Techniques: INNER JOIN, GROUP BY, HAVING, DENSE_RANK()
-- ============================================================================
SELECT
    ti.device_info,
    ti.device_type,
    COUNT(DISTINCT t.proxy_account_id) AS distinct_accounts,
    COUNT(*) AS total_tx,
    SUM(t.is_fraud) AS fraud_tx,
    ROUND(100.0 * SUM(t.is_fraud) / COUNT(*), 2) AS fraud_rate_pct,
    DENSE_RANK() OVER (ORDER BY SUM(t.is_fraud) DESC) AS fraud_volume_rank
FROM transaction_identity ti
INNER JOIN transactions t ON ti.transaction_id = t.transaction_id
WHERE ti.device_info IS NOT NULL
GROUP BY ti.device_info, ti.device_type
HAVING COUNT(DISTINCT t.proxy_account_id) >= 10
ORDER BY fraud_rate_pct DESC, fraud_tx DESC
LIMIT 15;

-- ============================================================================
-- Q7: Account-Level Velocity & Amount Spike Detection via Window Functions
-- Business Purpose: Identify transactions that occurred rapidly after the
-- account's prior transaction AND exceeded 3x the account's average amount.
-- Techniques: CTE, Window LAG(), Window AVG() OVER PARTITION BY, Subquery
-- ============================================================================
WITH account_sequence AS (
    SELECT
        transaction_id,
        proxy_account_id,
        is_fraud,
        transaction_dt,
        transaction_amt,
        transaction_dt - LAG(transaction_dt) OVER (
            PARTITION BY proxy_account_id ORDER BY transaction_dt, transaction_id
        ) AS seconds_since_prev_tx,
        AVG(transaction_amt) OVER (
            PARTITION BY proxy_account_id
        ) AS account_avg_amt
    FROM transactions
)
SELECT
    CASE
        WHEN seconds_since_prev_tx IS NOT NULL
         AND seconds_since_prev_tx <= 300
         AND transaction_amt > 3 * account_avg_amt THEN 'Rapid + 3x Amount Spike'
        WHEN seconds_since_prev_tx IS NOT NULL
         AND seconds_since_prev_tx <= 300 THEN 'Rapid Repeat (<=5 min)'
        ELSE 'Normal Cadence'
    END AS behavioural_flag,
    COUNT(*) AS tx_count,
    SUM(is_fraud) AS fraud_tx,
    ROUND(100.0 * SUM(is_fraud) / COUNT(*), 2) AS fraud_rate_pct
FROM account_sequence
GROUP BY 1
ORDER BY fraud_rate_pct DESC;

-- ============================================================================
-- Q8: Rolling 7-Day Fraud Trend Over the 182-Day Observation Window
-- Business Purpose: Track whether fraud rates drift or spike over time,
-- informing time-aware ML splitting and monitoring.
-- Techniques: CTE, Window AVG() ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
-- ============================================================================
WITH daily_stats AS (
    SELECT
        tx_day,
        COUNT(*) AS daily_tx,
        SUM(is_fraud) AS daily_fraud,
        ROUND(100.0 * SUM(is_fraud) / COUNT(*), 3) AS daily_fraud_rate_pct
    FROM transactions
    GROUP BY tx_day
)
SELECT
    tx_day,
    daily_tx,
    daily_fraud,
    daily_fraud_rate_pct,
    ROUND(AVG(daily_fraud_rate_pct) OVER (
        ORDER BY tx_day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 3) AS rolling_7d_fraud_rate_pct
FROM daily_stats
ORDER BY daily_fraud_rate_pct DESC
LIMIT 10;
