"""
Validate the SQL logic end-to-end using SQLite.

Why SQLite: lets us prove the pipeline works without needing a MySQL server.
The SQL is 95% compatible — we just translate MySQL-specific syntax.
"""

import sqlite3
import csv
from pathlib import Path

DB = "/home/claude/powerbi_project/pair.db"
DATA = Path("/home/claude/powerbi_project/data")

Path(DB).unlink(missing_ok=True)
conn = sqlite3.connect(DB)
cur = conn.cursor()

# ----- Schema (SQLite-compatible version) -----
cur.executescript("""
CREATE TABLE raw_transactions (
    transaction_id    INTEGER PRIMARY KEY,
    transaction_date  TEXT NOT NULL,
    platform_id       TEXT NOT NULL,
    amount_usd        REAL NOT NULL,
    cost_usd          REAL NOT NULL,
    active_users      INTEGER,
    new_users         INTEGER,
    status            TEXT
);

CREATE TABLE dim_platform (
    platform_id    TEXT PRIMARY KEY,
    platform_name  TEXT NOT NULL,
    sector         TEXT,
    region         TEXT,
    stage          TEXT
);

CREATE TABLE dim_date (
    date           TEXT PRIMARY KEY,
    year           INTEGER,
    quarter        TEXT,
    month          INTEGER,
    month_name     TEXT,
    week_of_year   INTEGER,
    day_of_week    TEXT,
    is_weekend     INTEGER
);

CREATE TABLE fact_daily_platform_metrics (
    date           TEXT NOT NULL,
    platform_id    TEXT NOT NULL,
    revenue        REAL,
    cost           REAL,
    gross_margin   REAL,
    margin_pct     REAL,
    active_users   INTEGER,
    new_users      INTEGER,
    tx_count       INTEGER,
    failed_tx      INTEGER,
    PRIMARY KEY (date, platform_id)
);
""")

# ----- Load CSVs -----
def load_csv(path, table, cols):
    with open(path) as f:
        r = csv.reader(f); next(r)
        rows = [row for row in r]
    placeholders = ",".join(["?"] * len(cols))
    cur.executemany(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({placeholders})", rows)

load_csv(DATA / "platforms.csv", "dim_platform",
         ["platform_id","platform_name","sector","region","stage"])
load_csv(DATA / "dim_date.csv", "dim_date",
         ["date","year","quarter","month","month_name","week_of_year","day_of_week","is_weekend"])
load_csv(DATA / "transactions.csv", "raw_transactions",
         ["transaction_id","transaction_date","platform_id","amount_usd","cost_usd","active_users","new_users","status"])

# ----- Build fact table -----
cur.executescript("""
INSERT INTO fact_daily_platform_metrics
SELECT
    DATE(transaction_date) AS date,
    platform_id,
    SUM(CASE WHEN status='completed' THEN amount_usd ELSE 0 END) AS revenue,
    SUM(CASE WHEN status='completed' THEN cost_usd   ELSE 0 END) AS cost,
    SUM(CASE WHEN status='completed' THEN amount_usd - cost_usd ELSE 0 END) AS gross_margin,
    CASE
      WHEN SUM(CASE WHEN status='completed' THEN amount_usd ELSE 0 END) > 0
      THEN SUM(CASE WHEN status='completed' THEN amount_usd - cost_usd ELSE 0 END)
         / SUM(CASE WHEN status='completed' THEN amount_usd ELSE 0 END)
      ELSE 0
    END AS margin_pct,
    MAX(active_users),
    MAX(new_users),
    SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END),
    SUM(CASE WHEN status='failed'    THEN 1 ELSE 0 END)
FROM raw_transactions
GROUP BY DATE(transaction_date), platform_id;
""")

# ----- Views (SQLite versions) -----
cur.executescript("""
CREATE VIEW vw_platform_daily AS
SELECT
    f.date, f.platform_id, p.platform_name, p.sector, p.region, p.stage,
    f.revenue, f.cost, f.gross_margin, f.margin_pct,
    f.active_users, f.new_users, f.tx_count, f.failed_tx,
    CASE WHEN (f.tx_count + f.failed_tx) > 0
         THEN CAST(f.failed_tx AS REAL) / (f.tx_count + f.failed_tx)
         ELSE 0 END AS failure_rate,
    CASE WHEN f.active_users > 0 THEN f.revenue / f.active_users ELSE 0 END AS revenue_per_user
FROM fact_daily_platform_metrics f
JOIN dim_platform p ON f.platform_id = p.platform_id;

CREATE VIEW vw_risk_flags AS
WITH monthly AS (
    SELECT p.platform_id, p.platform_name, p.sector,
           strftime('%Y-%m', f.date) AS ym,
           SUM(f.revenue) AS monthly_revenue,
           CASE WHEN SUM(f.revenue) > 0
                THEN SUM(f.gross_margin) / SUM(f.revenue)
                ELSE 0 END AS monthly_margin_pct
    FROM fact_daily_platform_metrics f
    JOIN dim_platform p ON f.platform_id = p.platform_id
    GROUP BY p.platform_id, p.platform_name, p.sector, strftime('%Y-%m', f.date)
),
first_last AS (
    SELECT platform_id, platform_name, sector,
           AVG(CASE WHEN ym IN ('2024-01','2024-02','2024-03') THEN monthly_revenue END) AS rev_q1,
           AVG(CASE WHEN ym IN ('2024-10','2024-11','2024-12') THEN monthly_revenue END) AS rev_q4,
           AVG(CASE WHEN ym IN ('2024-01','2024-02','2024-03') THEN monthly_margin_pct END) AS margin_q1,
           AVG(CASE WHEN ym IN ('2024-10','2024-11','2024-12') THEN monthly_margin_pct END) AS margin_q4
    FROM monthly
    GROUP BY platform_id, platform_name, sector
)
SELECT platform_id, platform_name, sector,
       rev_q1, rev_q4, (rev_q4 - rev_q1) / rev_q1 AS revenue_growth,
       margin_q1, margin_q4, (margin_q4 - margin_q1) AS margin_change,
       CASE WHEN (rev_q4 - rev_q1) / rev_q1 > 0.15
             AND (margin_q4 - margin_q1) < -0.03
            THEN 1 ELSE 0 END AS is_high_risk
FROM first_last;

CREATE VIEW vw_sector_benchmarks AS
SELECT p.sector,
       COUNT(DISTINCT p.platform_id) AS platform_count,
       SUM(f.revenue) AS sector_total_revenue,
       AVG(f.margin_pct) AS sector_avg_margin,
       SUM(f.new_users) AS sector_total_new_users
FROM fact_daily_platform_metrics f
JOIN dim_platform p ON f.platform_id = p.platform_id
GROUP BY p.sector;
""")

conn.commit()

# ----- Validation queries -----
print("=" * 70)
print("VALIDATION: Does the pipeline produce sensible numbers?")
print("=" * 70)

print("\n1. Row counts")
for t in ["raw_transactions", "fact_daily_platform_metrics", "dim_platform"]:
    c = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    print(f"   {t:40s}  {c:>10,}")

print("\n2. Top 5 platforms by annual revenue")
for row in cur.execute("""
    SELECT p.platform_name, p.sector,
           ROUND(SUM(f.revenue)/1e6, 2) AS rev_M,
           ROUND(AVG(f.margin_pct)*100, 1) AS avg_margin_pct
    FROM fact_daily_platform_metrics f
    JOIN dim_platform p ON f.platform_id = p.platform_id
    GROUP BY p.platform_name, p.sector
    ORDER BY SUM(f.revenue) DESC LIMIT 5
""").fetchall():
    print(f"   {row[0]:15s} {row[1]:15s}  ${row[2]:>6.2f}M  margin {row[3]:>5.1f}%")

print("\n3. HIGH-RISK GROWTH MODELS (the resume claim)")
print("   " + "-" * 65)
for row in cur.execute("""
    SELECT platform_name, sector,
           ROUND(revenue_growth*100, 1) AS rev_growth_pct,
           ROUND(margin_change*100, 1)  AS margin_change_pp
    FROM vw_risk_flags
    WHERE is_high_risk = 1
    ORDER BY revenue_growth DESC
""").fetchall():
    print(f"   🚨 {row[0]:15s} {row[1]:15s}  revenue +{row[2]:>5.1f}%  margin {row[3]:>+5.1f}pp")

print("\n4. Sector benchmarking (8 sectors)")
print("   " + "-" * 65)
for row in cur.execute("""
    SELECT sector, platform_count,
           ROUND(sector_total_revenue/1e6, 1) AS total_rev_M,
           ROUND(sector_avg_margin*100, 1)    AS avg_margin_pct
    FROM vw_sector_benchmarks
    ORDER BY sector_total_revenue DESC
""").fetchall():
    print(f"   {row[0]:15s}  {row[1]} platforms  ${row[2]:>6.1f}M  margin {row[3]:>5.1f}%")

conn.close()
print("\n" + "=" * 70)
print(f"✓ Database saved to: {DB}")
print(f"✓ Ready to export to CSV for Power BI")
