# Supply Chain Demand Optimizer

An end-to-end data engineering and analytics project that optimizes 
inventory policy across 500 SKUs using demand forecasting and 
inventory optimization algorithms.

**Business Question:** What reorder point and order quantity per SKU 
minimizes total cost (holding + stockout) at a target service level?

---

## Key Findings

| Metric | Value |
|--------|-------|
| SKUs analyzed | 500 (10 stores × 50 items) |
| Demand growth | 200/200 item-year combinations showed positive YoY growth |
| Critical risk SKUs | 2 Critical (BUFFER), 388 High (LEAN), 110 Standard |
| Top risk SKUs | Item 41 — Store 3 and Store 8, both flagged BUFFER |
| Total annual holding cost | $9.27M across all 500 SKUs |
| Average holding cost per SKU | $18.54K |
| Peak vs trough demand | July is ~90% higher than January |
| Forecast horizon | 90 days per item (item-level) using Holt-Winters ES |

> Two items with identical average demand but different variability 
> require up to 3× different safety stock levels. This is the core 
> insight the model quantifies.

**Note on risk classification methodology:** SKUs are classified by 
the ratio of `safety_stock` to `lead_time_demand` (avg_daily_demand × 
lead_time_days), ranked by percentile across all 500 SKUs. The top 
~0.4% (extreme tail) are flagged **BUFFER** (Critical), a broad upper 
band is **LEAN** (High), and the remainder is **STANDARD**.

This replaced an earlier fixed-multiplier threshold 
(`safety_stock > 2 × mu × L` for BUFFER), which was structurally 
unreachable for realistic lead times: safety stock scales with 
√(lead_time), while a fixed multiple of lead-time demand scales 
linearly with lead_time — so the threshold could never be crossed, 
producing zero BUFFER SKUs regardless of the underlying data.

---

## Architecture
Kaggle CSV (913k rows, 5 years daily sales)

↓

extract.py        → load + validate raw demand data

↓

transform.py      → clean data + generate synthetic cost parameters

↓

load.py           → push to MySQL (913k demand rows + 500 SKU master)

↓

MySQL Database    → supply_chain_optimiser

↓

forecast.py       → Holt-Winters exponential smoothing (50 items × 90 days, item-level)

↓

optimise.py       → safety stock + reorder point + EOQ + percentile-based risk policy per SKU

↓

export_csv.py     → export all tables to CSV

↓

Power BI          → 4-page interactive dashboard

↓

AWS (in progress) → S3 raw/processed storage + RDS MySQL

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Data Storage | MySQL 8.0 |
| ETL | Python — pandas, SQLAlchemy |
| Forecasting | statsmodels — Holt-Winters Exponential Smoothing |
| Optimization | scipy, numpy |
| SQL Analysis | MySQL — window functions, CTEs, LAG |
| Visualization | Power BI Desktop |
| Cloud (WIP) | AWS S3 + RDS MySQL |

---

## Inventory Optimization Logic

### Safety Stock
Safety Stock = Z × σ_demand × √(lead_time)

| Variable | Meaning |
|----------|---------|
| Z | Service level z-score (0.90→1.28, 0.95→1.645, 0.99→2.326) |
| σ_demand | Std deviation of forecast residuals (demand uncertainty) |
| √lead_time | Uncertainty compounds over the lead time window |

### Reorder Point
Reorder Point = avg_daily_demand × lead_time + safety_stock

### Economic Order Quantity
EOQ = √(2 × annual_demand × order_cost / holding_cost_per_unit)

### SKU Risk Policy

Policy is assigned by ranking each SKU's `ss_ratio` (safety_stock ÷ 
lead_time_demand) against the full 500-SKU distribution:

| Policy | Criteria |
|--------|---------|
| BUFFER | Top of the ss_ratio distribution (≈ top 0.2–0.4%) — disproportionately high safety stock relative to lead-time demand; conservative / highest risk |
| LEAN | Upper-middle band of ss_ratio — meaningful safety stock cushion needed |
| STANDARD | Bulk of SKUs — low relative safety stock; predictable demand |

---

## SQL Analysis Highlights

Five analytical queries built on top of MySQL covering:

- **Demand variability** — coefficient of variation per item (drives safety stock)
- **Monthly seasonality index** — quantifies deviation from annual average per month
- **Year-over-year growth** — window function (LAG) to compute YoY % change per item
- **SKU cost profile** — joins demand history with synthetic cost parameters
- **High risk SKU identification** — flags SKUs by variability + stockout cost

---

## Power BI Dashboard

Four-page interactive report built on the exported CSVs (`data/processed/`), 
sourced from `reorder_recommendations.csv`, `forecast_output.csv`, 
`sku_master.csv`, and `demand_history.csv`.

**Note:** `forecast_output` is generated at the **item level** 
(aggregated across all 10 stores), not per store-item. The 
`sku_master[item]` → `forecast_output[item]` relationship reflects 
this — there is intentionally no store-level relationship on this 
table, since none exists in the underlying forecast.

### Page 1 — Executive Summary ✅
- KPI cards: Total SKUs (500), Critical SKUs (2), Average Demand (717.30), 
  Average Safety Stock (146.88), Average Reorder Point (5.78K), Average 
  Economic Order Quantity (2.63K)
- Bar chart: average safety stock by item, colored by recommended_policy 
  (STANDARD / LEAN / BUFFER)
- Tagline: "Reorder points which minimize total inventory cost"

### Page 2 — Demand & Forecast ✅
- Line chart: historical daily sales by item (2013–2017), showing seasonality
- Line chart: 90-day demand forecast by item (Holt-Winters additive)
- Two item slicers (one per table, synced via Power BI's Sync Slicers pane) 
  filter both charts together without a direct model relationship on 
  `store` — avoids the store-granularity mismatch noted above
- Supporting cards: Average Sales (18.36), Average Predicted Sales (259.88), 
  Model Used (HoltWinters_additive)

### Page 3 — Inventory Optimization ✅
- Table: all 500 SKUs — store, item, safety_stock, reorder_point, 
  economic_order_qty, recommended_policy, stockout_risk_pct
- Bar chart: count of SKUs by recommended_policy (SKU Distribution by 
  Inventory Policy)
- Scatter plot: avg_daily_demand vs safety_stock, colored by recommended_policy
- Store slicer for filtering the table and visuals
- Confirms the two BUFFER SKUs: Store 3/Item 41 and Store 8/Item 41

### Page 4 — Cost Analysis ✅
- Bar chart: top 20 SKUs by holding_cost_annual
- Bar chart: top 20 SKUs by stockout_risk_pct
- KPI cards: Total Annual Holding Cost ($9.27M), Average Holding Cost per 
  SKU ($18.54K)
- Bar chart: average holding cost by recommended_policy — BUFFER carries 
  the highest average holding cost (~25K), followed by LEAN (~21K), then 
  STANDARD (~9K)
- Store slicer for filtering

---

## Project Structure
supply-chain-optimizer/

├── src/

│   ├── extract.py            # CSV ingestion + validation

│   ├── transform.py          # cleaning + synthetic cost generation

│   ├── load.py               # MySQL loader — chunked, 913k rows

│   ├── forecast.py           # Holt-Winters forecasting per SKU

│   ├── optimise.py           # safety stock + ROP + EOQ + risk policy optimization

│   ├── export_csv.py         # export all tables for Power BI

│   └── check_queries.py      # SQL analysis runner

├── sql/

│   ├── schema.sql            # table definitions — 4 tables

│   └── analysis_queries.sql  # 5 analytical SQL queries

├── requirements.txt

└── README.md

---

## Setup & Run

### Prerequisites

- Python 3.10+
- MySQL 8.0
- Power BI Desktop (Windows)

### Installation

```bash
git clone https://github.com/yourusername/supply-chain-optimizer.git
cd supply-chain-optimizer
pip install -r requirements.txt
```

### Data

Download `train.csv` from the
[Store Item Demand Forecasting Challenge](https://www.kaggle.com/c/demand-forecasting-kernels-only/data)
on Kaggle and place it at: data/raw/train.csv

### Configure credentials

Store credentials in a `.env` file (not committed to git) rather than 
hardcoding them in each script:

```
DB_USER=root
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=3307
DB_NAME=supply_chain_optimiser
```

### Run the pipeline

```bash
# Step 1 — Load raw data into MySQL
python src/load.py

# Step 2 — Run demand forecasting (2–4 minutes)
python src/forecast.py

# Step 3 — Run inventory optimization
python src/optimise.py

# Step 4 — Export to CSV for Power BI
python src/export_csv.py
```

Then open the Power BI report and **Refresh** to pull the latest CSVs.

---

## Dataset

**Source:** [Kaggle — Store Item Demand Forecasting Challenge](https://www.kaggle.com/c/demand-forecasting-kernels-only)

| Property | Value |
|----------|-------|
| Rows | 913,000 |
| Period | 2013–2017 (5 years daily) |
| Stores | 10 |
| Items | 50 |
| Cost parameters | Synthetically generated with realistic retail assumptions |

Cost parameters (holding cost, stockout cost, lead time, service level) 
are generated synthetically using `numpy` with realistic retail 
industry assumptions — a standard approach when cost data is 
proprietary or unavailable.

---

## Author

**Riya Majumdar**  
[Email](riyamajumdar2003@gmail.com)
