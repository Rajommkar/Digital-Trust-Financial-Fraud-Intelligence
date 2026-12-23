-- Digital Trust & Financial Fraud Intelligence Platform
-- PostgreSQL Relational Schema (IEEE-CIS Fraud Detection)

DROP VIEW IF EXISTS vw_transaction_enriched CASCADE;
DROP TABLE IF EXISTS investigation_records CASCADE;
DROP TABLE IF EXISTS risk_assessments CASCADE;
DROP TABLE IF EXISTS transaction_identity CASCADE;
DROP TABLE IF EXISTS transactions CASCADE;
DROP TABLE IF EXISTS proxy_accounts CASCADE;

-- 1. Proxy Accounts (Derived Entity Dimension: card1 + addr1 + P_emaildomain)
CREATE TABLE proxy_accounts (
    proxy_account_id VARCHAR(128) PRIMARY KEY,
    card1            INTEGER NOT NULL,
    card2            NUMERIC(10, 2),
    card3            NUMERIC(10, 2),
    card4            VARCHAR(32),
    card5            NUMERIC(10, 2),
    card6            VARCHAR(32),
    addr1            NUMERIC(10, 2),
    addr2            NUMERIC(10, 2),
    p_emaildomain    VARCHAR(100),
    first_seen_dt    INTEGER NOT NULL,
    last_seen_dt     INTEGER NOT NULL
);

-- 2. Transactions Fact Table
CREATE TABLE transactions (
    transaction_id   BIGINT PRIMARY KEY,
    proxy_account_id VARCHAR(128) NOT NULL REFERENCES proxy_accounts(proxy_account_id),
    is_fraud         SMALLINT NOT NULL CHECK (is_fraud IN (0, 1)),
    transaction_dt   INTEGER NOT NULL CHECK (transaction_dt >= 0),
    tx_day           INTEGER NOT NULL,
    tx_hour          SMALLINT NOT NULL CHECK (tx_hour BETWEEN 0 AND 23),
    transaction_amt  NUMERIC(12, 3) NOT NULL CHECK (transaction_amt > 0),
    product_cd       VARCHAR(10) NOT NULL,
    p_emaildomain    VARCHAR(100),
    r_emaildomain    VARCHAR(100),
    dist1            NUMERIC(12, 2),
    dist2            NUMERIC(12, 2),
    -- Counting features (C1-C14)
    c1               NUMERIC(12, 2),
    c2               NUMERIC(12, 2),
    c4               NUMERIC(12, 2),
    c5               NUMERIC(12, 2),
    c6               NUMERIC(12, 2),
    c8               NUMERIC(12, 2),
    c11              NUMERIC(12, 2),
    c13              NUMERIC(12, 2),
    c14              NUMERIC(12, 2),
    -- Time delta features (D1, D2, D4, D10, D15)
    d1               NUMERIC(12, 2),
    d2               NUMERIC(12, 2),
    d4               NUMERIC(12, 2),
    d10              NUMERIC(12, 2),
    d15              NUMERIC(12, 2),
    -- Match flags (M1-M9)
    m1               VARCHAR(10),
    m2               VARCHAR(10),
    m3               VARCHAR(10),
    m4               VARCHAR(10),
    m5               VARCHAR(10),
    m6               VARCHAR(10),
    m7               VARCHAR(10),
    m8               VARCHAR(10),
    m9               VARCHAR(10)
);

-- 3. Transaction Identity (1 : 0..1 extension table for transactions with identity info)
CREATE TABLE transaction_identity (
    transaction_id   BIGINT PRIMARY KEY REFERENCES transactions(transaction_id),
    device_type      VARCHAR(32),
    device_info      VARCHAR(255),
    id_12            VARCHAR(32),
    id_15            VARCHAR(32),
    id_16            VARCHAR(32),
    id_28            VARCHAR(32),
    id_29            VARCHAR(32),
    id_30            VARCHAR(128),
    id_31            VARCHAR(128),
    id_33            VARCHAR(64),
    id_34            VARCHAR(32),
    id_35            VARCHAR(10),
    id_36            VARCHAR(10),
    id_37            VARCHAR(10),
    id_38            VARCHAR(10)
);

-- 4. Risk Assessments (populated in Phase 4)
CREATE TABLE risk_assessments (
    assessment_id        SERIAL PRIMARY KEY,
    transaction_id       BIGINT NOT NULL REFERENCES transactions(transaction_id),
    model_version        VARCHAR(64) NOT NULL,
    fraud_probability    NUMERIC(6, 5) NOT NULL CHECK (fraud_probability BETWEEN 0 AND 1),
    anomaly_score        NUMERIC(10, 6) NOT NULL,
    is_anomaly           BOOLEAN NOT NULL,
    composite_risk_score NUMERIC(5, 2) NOT NULL CHECK (composite_risk_score BETWEEN 0 AND 100),
    risk_category        VARCHAR(16) NOT NULL CHECK (risk_category IN ('Low', 'Medium', 'High')),
    reason_codes         TEXT NOT NULL,
    assessed_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 5. Investigation Records (analyst decision-support workflow)
CREATE TABLE investigation_records (
    investigation_id SERIAL PRIMARY KEY,
    transaction_id   BIGINT NOT NULL REFERENCES transactions(transaction_id),
    analyst_status   VARCHAR(32) NOT NULL DEFAULT 'Pending Review'
                     CHECK (analyst_status IN ('Pending Review', 'Confirmed Fraud', 'False Positive', 'Escalated')),
    analyst_notes    TEXT,
    updated_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for analytical queries & Power BI / Streamlit performance
CREATE INDEX idx_tx_proxy_account ON transactions(proxy_account_id);
CREATE INDEX idx_tx_dt ON transactions(transaction_dt);
CREATE INDEX idx_tx_day_hour ON transactions(tx_day, tx_hour);
CREATE INDEX idx_tx_is_fraud ON transactions(is_fraud);
CREATE INDEX idx_tx_product_cd ON transactions(product_cd);
CREATE INDEX idx_tx_p_email ON transactions(p_emaildomain);
CREATE INDEX idx_id_device_info ON transaction_identity(device_info);
CREATE INDEX idx_id_device_type ON transaction_identity(device_type);
CREATE INDEX idx_risk_tx_id ON risk_assessments(transaction_id);
CREATE INDEX idx_risk_category ON risk_assessments(risk_category);
CREATE INDEX idx_risk_score_desc ON risk_assessments(composite_risk_score DESC);

-- Enriched Analytical View
CREATE VIEW vw_transaction_enriched AS
SELECT
    t.transaction_id,
    t.proxy_account_id,
    t.is_fraud,
    t.transaction_dt,
    t.tx_day,
    t.tx_hour,
    t.transaction_amt,
    t.product_cd,
    pa.card1,
    pa.card4 AS card_network,
    pa.card6 AS card_type,
    pa.addr1,
    t.p_emaildomain,
    t.r_emaildomain,
    ti.device_type,
    ti.device_info,
    ti.id_31 AS browser_info,
    ra.fraud_probability,
    ra.anomaly_score,
    ra.is_anomaly,
    ra.composite_risk_score,
    ra.risk_category,
    ra.reason_codes
FROM transactions t
INNER JOIN proxy_accounts pa ON t.proxy_account_id = pa.proxy_account_id
LEFT JOIN transaction_identity ti ON t.transaction_id = ti.transaction_id
LEFT JOIN risk_assessments ra ON t.transaction_id = ra.transaction_id;
