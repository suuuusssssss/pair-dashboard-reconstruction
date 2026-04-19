-- =====================================================================
-- PAIR Partner Review Dashboard — Database Schema
-- =====================================================================
-- Design: Star schema (Kimball methodology)
--   - raw_* tables hold unmodified source data
--   - dim_* tables are dimensions (filters/slicers)
--   - fact_* tables are measurements (numbers to aggregate)
-- =====================================================================

CREATE DATABASE IF NOT EXISTS pair_analytics;
USE pair_analytics;

-- ---------------------------------------------------------------------
-- RAW LAYER — data as it arrives, no transformations
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS raw_transactions;
CREATE TABLE raw_transactions (
    transaction_id    BIGINT PRIMARY KEY,
    transaction_date  DATETIME NOT NULL,
    platform_id       VARCHAR(10) NOT NULL,
    amount_usd        DECIMAL(12,2) NOT NULL,
    cost_usd          DECIMAL(12,2) NOT NULL,
    active_users      INT,
    new_users         INT,
    status            VARCHAR(20),
    INDEX idx_date (transaction_date),
    INDEX idx_platform (platform_id)
);

-- ---------------------------------------------------------------------
-- DIMENSION TABLES — used for slicing/filtering in dashboard
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS dim_platform;
CREATE TABLE dim_platform (
    platform_id    VARCHAR(10) PRIMARY KEY,
    platform_name  VARCHAR(100) NOT NULL,
    sector         VARCHAR(50),
    region         VARCHAR(50),
    stage          VARCHAR(30)
);

DROP TABLE IF EXISTS dim_date;
CREATE TABLE dim_date (
    date           DATE PRIMARY KEY,
    year           INT,
    quarter        VARCHAR(5),
    month          INT,
    month_name     VARCHAR(20),
    week_of_year   INT,
    day_of_week    VARCHAR(20),
    is_weekend     TINYINT
);

-- ---------------------------------------------------------------------
-- FACT TABLE — daily aggregation, the "single source of truth" for KPIs
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS fact_daily_platform_metrics;
CREATE TABLE fact_daily_platform_metrics (
    date           DATE NOT NULL,
    platform_id    VARCHAR(10) NOT NULL,
    revenue        DECIMAL(14,2),
    cost           DECIMAL(14,2),
    gross_margin   DECIMAL(14,2),
    margin_pct     DECIMAL(6,4),
    active_users   INT,
    new_users      INT,
    tx_count       INT,
    failed_tx      INT,
    PRIMARY KEY (date, platform_id),
    INDEX idx_platform (platform_id),
    FOREIGN KEY (platform_id) REFERENCES dim_platform(platform_id),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);
