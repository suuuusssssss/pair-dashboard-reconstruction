"""
Generate synthetic data for PAIR-style partner review dashboard.

Produces 3 CSVs:
  - platforms.csv      : dim table — 20 platforms with sector, stage, region
  - transactions.csv   : fact table — daily transactions across platforms
  - users.csv          : dim table — user-level data for retention analysis

Design decisions (so you can explain them in the interview):
  - 20 platforms across 8 sectors (matches resume's "8 tech sectors")
  - 365 days of history
  - 5 platforms are deliberately "high-risk growth" — revenue grows fast but
    margins deteriorate (matches resume's "5 high-risk growth models")
  - Weekly seasonality (weekends lower)
  - Month-end spikes for B2B platforms (invoice cycles)
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(42)  # reproducibility

OUT = Path("/home/claude/powerbi_project/data")
OUT.mkdir(parents=True, exist_ok=True)

# ----- Platform master list -----
# Sectors deliberately diverse to match "competitive benchmarking across 8 tech sectors"
SECTORS = ["FinTech", "HealthTech", "EdTech", "E-commerce",
           "SaaS", "Marketplace", "Consumer", "B2B Services"]
REGIONS = ["North America", "Europe", "Asia-Pacific", "Latin America"]
STAGES  = ["Seed", "Series A", "Series B", "Series C", "Growth"]

# 20 platforms with hand-designed profiles
PLATFORMS = [
    # (id, name, sector, region, stage, base_daily_revenue_usd, growth_rate, margin, is_risky)
    ("P001", "Lumenpay",     "FinTech",      "North America", "Series B", 18000, 0.18, 0.42, False),
    ("P002", "MedSync",      "HealthTech",   "North America", "Series C",  26000, 0.12, 0.38, False),
    ("P003", "Scholarly",    "EdTech",       "Europe",        "Series A",   9500, 0.22, 0.28, False),
    ("P004", "ShopFlux",     "E-commerce",   "Asia-Pacific",  "Growth",    42000, 0.08, 0.15, False),
    ("P005", "Dataforge",    "SaaS",         "North America", "Series B",  31000, 0.25, 0.62, False),
    ("P006", "MarketHive",   "Marketplace",  "Europe",        "Series B",  22000, 0.35, 0.12, True),   # risky: fast growth, thin margin
    ("P007", "FreshCart",    "Consumer",     "North America", "Series A",   7200, 0.45, 0.08, True),   # risky
    ("P008", "Logisteer",    "B2B Services", "North America", "Series C",  38000, 0.10, 0.35, False),
    ("P009", "ChainLedger",  "FinTech",      "Asia-Pacific",  "Series A",   6400, 0.55, 0.05, True),   # risky
    ("P010", "ClinicGrid",   "HealthTech",   "Europe",        "Series B",  15800, 0.16, 0.44, False),
    ("P011", "Tutorly",      "EdTech",       "Latin America", "Seed",       2200, 0.28, 0.22, False),
    ("P012", "Bazaario",     "E-commerce",   "Latin America", "Series B",  12500, 0.40, 0.10, True),   # risky
    ("P013", "CloudPivot",   "SaaS",         "North America", "Growth",    58000, 0.14, 0.68, False),
    ("P014", "ArtisanMart",  "Marketplace",  "North America", "Series A",   5100, 0.20, 0.25, False),
    ("P015", "Pantrio",      "Consumer",     "Europe",        "Series B",  17300, 0.30, 0.11, True),   # risky
    ("P016", "FleetOps",     "B2B Services", "Asia-Pacific",  "Series B",  21000, 0.18, 0.41, False),
    ("P017", "Quanthedge",   "FinTech",      "Europe",        "Series C",  48000, 0.11, 0.55, False),
    ("P018", "VitalStream",  "HealthTech",   "North America", "Series A",   8900, 0.26, 0.32, False),
    ("P019", "Campusly",     "EdTech",       "North America", "Series B",  14200, 0.19, 0.36, False),
    ("P020", "Retailyn",     "E-commerce",   "Europe",        "Series C",  34000, 0.09, 0.18, False),
]

# ----- Write platforms.csv (Dim_Platform) -----
with open(OUT / "platforms.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["platform_id", "platform_name", "sector", "region", "stage"])
    for p in PLATFORMS:
        w.writerow([p[0], p[1], p[2], p[3], p[4]])

# ----- Generate transactions.csv (Fact_Transactions) -----
START = datetime(2024, 1, 1)
END   = datetime(2024, 12, 31)
days  = (END - START).days + 1

tx_rows = []
tx_id = 1

for p in PLATFORMS:
    pid, name, sector, region, stage, base_rev, growth, margin, risky = p
    # Each platform has its own user pool — we simulate daily *activity*
    # not every individual transaction to keep the file small but realistic

    # Simulate daily aggregates then "explode" into a few transactions per day
    for d_offset in range(days):
        date = START + timedelta(days=d_offset)
        # Growth curve (linear growth over the year)
        growth_factor = 1 + growth * (d_offset / days)
        # Weekend dip
        weekend = 0.65 if date.weekday() >= 5 else 1.0
        # Month-end spike for B2B (invoice cycles)
        month_end = 1.5 if (sector == "B2B Services" and date.day >= 28) else 1.0
        # Random daily noise
        noise = random.uniform(0.85, 1.15)

        daily_rev = base_rev * growth_factor * weekend * month_end * noise

        # Margin: for risky platforms, margin DECAYS as revenue grows
        if risky:
            # margin drops from initial level toward near-zero
            current_margin = max(0.02, margin - 0.12 * (d_offset / days))
        else:
            # margin stays stable with small fluctuation
            current_margin = margin + random.uniform(-0.02, 0.02)

        daily_cost = daily_rev * (1 - current_margin)
        # Active users (scales roughly with revenue, capped)
        active_users = int(daily_rev / random.uniform(25, 80))
        # New signups (smaller number)
        new_users = int(active_users * random.uniform(0.03, 0.08))

        # Break daily into 3-5 "transactions" for a realistic fact table
        n_tx = random.randint(3, 5)
        per_tx_rev = daily_rev / n_tx
        for i in range(n_tx):
            ts = date + timedelta(hours=random.randint(6, 22),
                                  minutes=random.randint(0, 59))
            tx_amount = per_tx_rev * random.uniform(0.7, 1.3)
            tx_cost = tx_amount * (1 - current_margin)
            tx_rows.append([
                tx_id,
                ts.strftime("%Y-%m-%d %H:%M:%S"),
                pid,
                round(tx_amount, 2),
                round(tx_cost, 2),
                active_users if i == 0 else 0,   # record active_users once per day
                new_users if i == 0 else 0,
                "completed"
            ])
            tx_id += 1

        # Inject a few "failed" transactions (~1.5%)
        if random.random() < 0.015:
            ts = date + timedelta(hours=random.randint(6, 22))
            tx_rows.append([
                tx_id,
                ts.strftime("%Y-%m-%d %H:%M:%S"),
                pid,
                round(per_tx_rev * random.uniform(0.5, 1.5), 2),
                0,
                0,
                0,
                "failed"
            ])
            tx_id += 1

# Write transactions
with open(OUT / "transactions.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["transaction_id", "transaction_date", "platform_id",
                "amount_usd", "cost_usd", "active_users", "new_users", "status"])
    w.writerows(tx_rows)

# ----- Date dimension (Dim_Date) -----
with open(OUT / "dim_date.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "year", "quarter", "month", "month_name",
                "week_of_year", "day_of_week", "is_weekend"])
    for d_offset in range(days):
        date = START + timedelta(days=d_offset)
        w.writerow([
            date.strftime("%Y-%m-%d"),
            date.year,
            f"Q{(date.month - 1) // 3 + 1}",
            date.month,
            date.strftime("%B"),
            date.isocalendar()[1],
            date.strftime("%A"),
            1 if date.weekday() >= 5 else 0
        ])

print(f"✓ platforms.csv     — {len(PLATFORMS)} platforms")
print(f"✓ transactions.csv  — {len(tx_rows):,} transactions")
print(f"✓ dim_date.csv      — {days} days")
print(f"\nOutput directory: {OUT}")
