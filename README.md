# PAIR Partner Review Dashboard

**A reconstruction of the partner-review Power BI dashboard I built at Pacific Investment Research (PAIR), rebuilt with synthetic data for public sharing.**

This project demonstrates the data architecture, SQL transformation layer, and Power BI implementation I used to automate weekly performance reviews across 20+ portfolio platforms.

---

## 📊 What this dashboard does

Tracks daily performance across 20 portfolio platforms in 8 sectors. Replaces a manual, multi-hour weekly reporting process with a single interactive dashboard that answers questions like:
- How is each platform performing week-over-week?
- Which platforms show "high-risk growth" — rapidly increasing revenue but deteriorating margins?
- How do sector-level economics compare?

### Key results

| Metric | Value |
|--------|-------|
| Platforms tracked | 20 |
| Sectors | 8 |
| Daily transactions in fact table | ~29,500 |
| High-risk platforms auto-flagged | 4 |

---

## 🖼️ Dashboard preview

### 1. Portfolio overview

![Portfolio overview](screenshots/overall.png)

Portfolio-level KPIs, daily revenue trend, and a sector-colored platform ranking. The color coding on the margin column instantly separates healthy platforms (green) from ones with unhealthy unit economics (red) — partners get a 5-second read every Monday.

### 2. Consumer sector — margin collapse signal

![Consumer filtered](screenshots/consumer.png)

Filtering to the Consumer sector tells a different story than the portfolio average: revenue is substantial (~$10M) but blended margin drops to **9.3%** — a fraction of the portfolio-wide 36%. Two platforms drive this — MarketHive (5.9% margin) and ArtisanMart (25%). This is the "high-risk growth" pattern: fast top-line, fragile unit economics.

### 3. Marketplace sector — clearest red flag

![Marketplace filtered](screenshots/marketplace.png)

Isolating Marketplace shows the sharpest single-sector risk signal. MarketHive alone shows the pattern: meaningful revenue with a margin that can't sustain the business long-term.

---

## 🏗️ Architecture

```
20+ Platform feeds
        │
        ▼
  MySQL (raw layer)
        │
        ▼
  SQL Views (KPI definition layer)
        │
        ▼
  Power BI Star Schema
        │
        ▼
  Interactive Dashboard
```

### Star schema

```
                 dim_date
                    │
                    ▼
  dim_platform ──► fact_daily_platform_metrics
                    ▲
                    │
               risk_flags
```

- **Fact table** (`fact_daily_platform_metrics`): platform-day grain, holding revenue, cost, user counts, transaction counts
- **Dimension tables**:
  - `dim_platform` — sector, region, stage
  - `dim_date` — calendar attributes for time intelligence
  - `risk_flags` — rule-based detection of unsustainable growth patterns

All relationships are many-to-one with single cross-filter direction.

---

## 📁 Repository structure

```
pair-dashboard-reconstruction/
├── README.md                          (this file)
├── data/                              (synthetic data exports)
│   ├── dim_platform.csv               (20 platforms)
│   ├── dim_date.csv                   (366 days)
│   ├── fact_daily_platform_metrics.csv (7,320 rows)
│   └── risk_flags.csv
├── sql/
│   ├── 01_schema.sql                  (MySQL DDL)
│   ├── 02_load_data.sql               (raw → fact transformation)
│   └── 03_views.sql                   (KPI definition layer)
├── scripts/
│   ├── generate_data.py               (synthetic data generator)
│   └── validate_pipeline.py           (SQLite-based pipeline test)
├── screenshots/                       (dashboard visuals)
│   ├── overall.png
│   ├── consumer.png
│   └── marketplace.png
└── PAIR_Partner_Review_Dashboard.pbix (Power BI project file)
```

---

## 🔧 Technical highlights

### SQL KPI layer (sql/03_views.sql)

Single source of truth for every metric. Any tool querying the database sees the same KPI definitions:

```sql
CREATE VIEW vw_platform_daily AS
SELECT
    f.date, f.platform_id, p.platform_name, p.sector, p.region,
    f.revenue, f.cost, f.gross_margin, f.margin_pct,
    f.active_users, f.new_users, f.tx_count, f.failed_tx,
    CASE WHEN (f.tx_count + f.failed_tx) > 0
         THEN f.failed_tx / (f.tx_count + f.failed_tx) ELSE 0 END AS failure_rate
FROM fact_daily_platform_metrics f
JOIN dim_platform p ON f.platform_id = p.platform_id;
```

### High-risk growth detector (sql/03_views.sql)

Rule-based: flags platforms where Q4 revenue grew >15% over Q1, but margin deteriorated by >3 percentage points over the same window. Threshold is configurable.

### Power BI DAX measures

Six core measures live in the .pbix:
- `Total Revenue`, `Margin %`, `Active Users`, `New Users` — base aggregations
- `Revenue WoW %` — time intelligence using `DATEADD` for week-over-week comparison
- `High Risk Count` — `CALCULATE + DISTINCTCOUNT` with a filter condition

---

## 🚀 How to run locally

### Prerequisites
- Power BI Desktop (Windows)
- Optional: MySQL 8+ or SQLite

### Open the dashboard
1. Clone or download this repo
2. Open `PAIR_Partner_Review_Dashboard.pbix` in Power BI Desktop
3. If data sources need to be refreshed, point them to the CSVs in `data/`

### Regenerate data from scratch
```bash
python scripts/generate_data.py
python scripts/validate_pipeline.py  # sanity-checks the pipeline
```

---

## 📝 Notes on reconstruction

**This is a reconstruction, not the original.** The PAIR dashboard I built in 2024–2025 lives inside their private infrastructure and is covered by NDA. I rebuilt the architecture here with synthetic data so I could share the work publicly.

What's faithful to the original:
- The star schema design
- The SQL view pattern (KPI definition layer)
- The DAX measure approach
- The risk-detection logic

What's synthetic:
- Platform names (Lumenpay, MedSync, etc. are fictional)
- All numeric values
- Specific sector distribution

The synthetic data generator (`scripts/generate_data.py`) deliberately embeds patterns I knew to look for in the original work — weekly cyclicality, month-end B2B spikes, and 5 intentionally-planted "high-risk growth" platforms where revenue rises but margin erodes.

---

## 👤 About

Built by **Susan Xiong** — UPenn B.A. Mathematics & Computer Science (AI), Class of 2027.

Originally built at Pacific Investment Research (Aug 2024 – Dec 2025) as part of weekly partner-review automation that reduced reporting time by ~60%.

Reconstructed in April 2026 for sharing with prospective employers.
