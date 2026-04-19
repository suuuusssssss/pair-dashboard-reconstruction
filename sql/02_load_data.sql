-- =====================================================================
-- Data Loading: CSV → Raw → Fact
-- =====================================================================
-- In a real MySQL environment you'd use LOAD DATA INFILE.
-- Adjust the file paths below to match your local system.
-- =====================================================================

USE pair_analytics;

-- ---------------------------------------------------------------------
-- 1. Load dimensions
-- ---------------------------------------------------------------------
LOAD DATA LOCAL INFILE 'data/platforms.csv'
INTO TABLE dim_platform
FIELDS TERMINATED BY ',' ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS;

LOAD DATA LOCAL INFILE 'data/dim_date.csv'
INTO TABLE dim_date
FIELDS TERMINATED BY ',' ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS;

-- ---------------------------------------------------------------------
-- 2. Load raw transactions
-- ---------------------------------------------------------------------
LOAD DATA LOCAL INFILE 'data/transactions.csv'
INTO TABLE raw_transactions
FIELDS TERMINATED BY ',' ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS;

-- ---------------------------------------------------------------------
-- 3. Build the fact table from raw
-- ---------------------------------------------------------------------
-- This is the critical transformation step. We aggregate transactions
-- to daily level per platform — that's the grain of our fact table.
-- Failed transactions are counted separately (not revenue).
-- ---------------------------------------------------------------------
TRUNCATE TABLE fact_daily_platform_metrics;

INSERT INTO fact_daily_platform_metrics
SELECT
    DATE(transaction_date) AS date,
    platform_id,
    SUM(CASE WHEN status = 'completed' THEN amount_usd ELSE 0 END) AS revenue,
    SUM(CASE WHEN status = 'completed' THEN cost_usd   ELSE 0 END) AS cost,
    SUM(CASE WHEN status = 'completed' THEN amount_usd - cost_usd ELSE 0 END) AS gross_margin,
    -- margin % — handle zero-revenue days safely
    CASE
        WHEN SUM(CASE WHEN status = 'completed' THEN amount_usd ELSE 0 END) > 0
        THEN SUM(CASE WHEN status = 'completed' THEN amount_usd - cost_usd ELSE 0 END)
             / SUM(CASE WHEN status = 'completed' THEN amount_usd ELSE 0 END)
        ELSE 0
    END AS margin_pct,
    MAX(active_users) AS active_users,   -- recorded once per day in source
    MAX(new_users)    AS new_users,
    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS tx_count,
    SUM(CASE WHEN status = 'failed'    THEN 1 ELSE 0 END) AS failed_tx
FROM raw_transactions
GROUP BY DATE(transaction_date), platform_id;
