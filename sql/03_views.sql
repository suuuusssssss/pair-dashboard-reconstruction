-- =====================================================================
-- KPI DEFINITION LAYER — SQL Views
-- =====================================================================
-- These views are the "single source of truth" for every KPI.
-- Power BI pulls from these views instead of raw tables, so:
--   1. Every dashboard uses the same KPI definitions
--   2. Analysts can query the same logic from any SQL tool
--   3. Changing a definition (e.g., how we define "active user") means
--      editing one place — the view — not 20 Power BI files.
-- =====================================================================

USE pair_analytics;

-- ---------------------------------------------------------------------
-- V1. Enriched platform view — joins platform + daily metrics
--     This is the main view Power BI imports.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_platform_daily AS
SELECT
    f.date,
    f.platform_id,
    p.platform_name,
    p.sector,
    p.region,
    p.stage,
    f.revenue,
    f.cost,
    f.gross_margin,
    f.margin_pct,
    f.active_users,
    f.new_users,
    f.tx_count,
    f.failed_tx,
    -- Derived: failure rate
    CASE
        WHEN (f.tx_count + f.failed_tx) > 0
        THEN f.failed_tx / (f.tx_count + f.failed_tx)
        ELSE 0
    END AS failure_rate,
    -- Derived: revenue per active user (ARPU proxy)
    CASE
        WHEN f.active_users > 0
        THEN f.revenue / f.active_users
        ELSE 0
    END AS revenue_per_user
FROM fact_daily_platform_metrics f
JOIN dim_platform p ON f.platform_id = p.platform_id;

-- ---------------------------------------------------------------------
-- V2. Weekly platform rollup — what partners look at each Monday
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_platform_weekly AS
SELECT
    YEARWEEK(f.date, 1) AS year_week,
    MIN(f.date) AS week_start,
    p.platform_id,
    p.platform_name,
    p.sector,
    p.region,
    SUM(f.revenue) AS weekly_revenue,
    SUM(f.gross_margin) AS weekly_margin,
    CASE
        WHEN SUM(f.revenue) > 0
        THEN SUM(f.gross_margin) / SUM(f.revenue)
        ELSE 0
    END AS weekly_margin_pct,
    SUM(f.new_users) AS weekly_new_users,
    AVG(f.active_users) AS avg_daily_active_users,
    SUM(f.tx_count) AS weekly_tx_count
FROM fact_daily_platform_metrics f
JOIN dim_platform p ON f.platform_id = p.platform_id
GROUP BY YEARWEEK(f.date, 1), p.platform_id, p.platform_name, p.sector, p.region;

-- ---------------------------------------------------------------------
-- V3. High-risk growth model detector
--     THIS IS THE VIEW THAT BACKS UP YOUR RESUME CLAIM:
--     "identifying 5 high-risk growth models with weakening unit economics"
--
--     Definition of "high-risk growth":
--       - Revenue growing >15% month-over-month
--       - AND margin % declining >3 percentage points over same period
--     This catches platforms that are buying growth with unsustainable economics.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_risk_flags AS
WITH monthly AS (
    SELECT
        p.platform_id,
        p.platform_name,
        p.sector,
        DATE_FORMAT(f.date, '%Y-%m') AS ym,
        SUM(f.revenue) AS monthly_revenue,
        CASE
            WHEN SUM(f.revenue) > 0
            THEN SUM(f.gross_margin) / SUM(f.revenue)
            ELSE 0
        END AS monthly_margin_pct
    FROM fact_daily_platform_metrics f
    JOIN dim_platform p ON f.platform_id = p.platform_id
    GROUP BY p.platform_id, p.platform_name, p.sector, DATE_FORMAT(f.date, '%Y-%m')
),
first_last AS (
    -- Compare first 3 months average to last 3 months average
    SELECT
        platform_id,
        platform_name,
        sector,
        AVG(CASE WHEN ym IN ('2024-01','2024-02','2024-03') THEN monthly_revenue END) AS rev_q1,
        AVG(CASE WHEN ym IN ('2024-10','2024-11','2024-12') THEN monthly_revenue END) AS rev_q4,
        AVG(CASE WHEN ym IN ('2024-01','2024-02','2024-03') THEN monthly_margin_pct END) AS margin_q1,
        AVG(CASE WHEN ym IN ('2024-10','2024-11','2024-12') THEN monthly_margin_pct END) AS margin_q4
    FROM monthly
    GROUP BY platform_id, platform_name, sector
)
SELECT
    platform_id,
    platform_name,
    sector,
    rev_q1,
    rev_q4,
    (rev_q4 - rev_q1) / rev_q1 AS revenue_growth,
    margin_q1,
    margin_q4,
    (margin_q4 - margin_q1) AS margin_change,
    -- Risk flag logic
    CASE
        WHEN (rev_q4 - rev_q1) / rev_q1 > 0.15
         AND (margin_q4 - margin_q1) < -0.03
        THEN 1
        ELSE 0
    END AS is_high_risk
FROM first_last;

-- ---------------------------------------------------------------------
-- V4. Sector benchmarking — "competitive benchmarking across 8 tech sectors"
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_sector_benchmarks AS
SELECT
    p.sector,
    COUNT(DISTINCT p.platform_id) AS platform_count,
    SUM(f.revenue) AS sector_total_revenue,
    AVG(f.margin_pct) AS sector_avg_margin,
    SUM(f.new_users) AS sector_total_new_users,
    AVG(
        CASE
            WHEN f.active_users > 0
            THEN f.revenue / f.active_users
            ELSE NULL
        END
    ) AS sector_avg_arpu
FROM fact_daily_platform_metrics f
JOIN dim_platform p ON f.platform_id = p.platform_id
GROUP BY p.sector;
