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
| Critical risk SKUs | 1 Critical, 390 High, 109 Standard |
| Top risk SKU | Store 6, Item 5 — CV=0.37, 14-day lead time |
| Peak vs trough demand | July is ~90% higher than January |
| Forecast horizon | 90 days per SKU using Holt-Winters ES |

> Two items with identical average demand but different variability 
> require up to 3× different safety stock levels. This is the core 
> insight the model quantifies.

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

forecast.py       → Holt-Winters exponential smoothing (50 items × 90 days)

↓

optimize.py       → safety stock + reorder point + EOQ per SKU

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

###Economic Order Quantity
EOQ = √(2 × annual_demand × order_cost / holding_cost_per_unit)

### SKU Risk Policy

| Policy | Criteria |
|--------|---------|
| BUFFER | Safety stock > 2× average demand during lead time — conservative |
| STANDARD | Safety stock between 0.5× and 2× lead time demand — balanced |
| LEAN | Safety stock < 0.5× average demand during lead time — aggressive |

---

## SQL Analysis Highlights

Five analytical queries built on top of MySQL covering:

- **Demand variability** — coefficient of variation per item (drives safety stock)
- **Monthly seasonality index** — quantifies deviation from annual average per month
- **Year-over-year growth** — window function (LAG) to compute YoY % change per item
- **SKU cost profile** — joins demand history with synthetic cost parameters
- **High risk SKU identification** — flags SKUs by variability + stockout cost

---

## Project Structure
supply-chain-optimizer/

├── src/

│   ├── extract.py            # CSV ingestion + validation

│   ├── transform.py          # cleaning + synthetic cost generation

│   ├── load.py               # MySQL loader — chunked, 913k rows

│   ├── forecast.py           # Holt-Winters forecasting per SKU

│   ├── optimize.py           # safety stock + ROP + EOQ optimization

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
on Kaggle and place it at:data/raw/train.csv

### Configure credentials

Edit the credentials block at the top of each script:

```python
DB_USER     = "root"
DB_PASSWORD = "your_password"
DB_HOST     = "localhost"
DB_PORT     = 3306             # use 3307 if your MySQL runs on non-default port
DB_NAME     = "supply_chain_optimiser"
```

### Run the pipeline

```bash
# Step 1 — Load raw data into MySQL
python src/load.py

# Step 2 — Run demand forecasting (2–4 minutes)
python src/forecast.py

# Step 3 — Run inventory optimization
python src/optimize.py

# Step 4 — Export to CSV for Power BI
python src/export_csv.py
```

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
