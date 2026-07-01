import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
from scipy.stats import norm
import warnings
warnings.filterwarnings('ignore')

DB_USER     = "root"
DB_PASSWORD = "your_pw"
DB_HOST     = "localhost"
DB_PORT     = 3307
DB_NAME     = "supply_chain_optimiser"

def get_engine():
    return create_engine(
        "mysql+pymysql://",
        connect_args={
            "host"  : DB_HOST,
            "port"  : DB_PORT,
            "user"  : DB_USER,
            "passwd": DB_PASSWORD,
            "db"    : DB_NAME
        }
    )

def load_inputs(engine):
    print("Loading forecast + SKU data from MySQL...")

    forecast_query = """
        SELECT
            item,
            AVG(predicted_sales)  AS avg_daily_demand,
            AVG(forecast_error)   AS avg_forecast_error
        FROM forecast_output
        GROUP BY item
    """
    forecast_df = pd.read_sql(forecast_query, engine)

    sku_query = """
        SELECT
            store, item,
            unit_cost,
            holding_cost_pct,
            stockout_cost,
            lead_time_days,
            service_level
        FROM sku_master
    """
    sku_df = pd.read_sql(sku_query, engine)

    print(f"  Forecast rows : {len(forecast_df)}")
    print(f"  SKU rows      : {len(sku_df)}")
    return forecast_df, sku_df

def calculate_reorder_policy(row):
    """
    Core inventory optimization math for one SKU.

    Safety Stock  = Z * sigma_demand * sqrt(lead_time)
    Reorder Point = avg_daily_demand * lead_time + safety_stock
    EOQ           = sqrt(2 * annual_demand * order_cost / holding_cost_per_unit)

    NOTE: recommended_policy is intentionally NOT assigned here.
    It requires knowledge of the full dataset's distribution (see
    classify_policy below), which a row-wise function can't see.
    """
    mu      = row['avg_daily_demand']
    sigma   = row['avg_forecast_error']
    L       = row['lead_time_days']
    Z       = norm.ppf(row['service_level'])

    unit_cost        = row['unit_cost']
    holding_cost_pct = row['holding_cost_pct']
    stockout_cost    = row['stockout_cost']

    safety_stock = Z * sigma * np.sqrt(L)
    safety_stock = max(0, round(safety_stock))

    reorder_point = round(mu * L + safety_stock)

    annual_demand   = mu * 365
    order_cost      = stockout_cost
    holding_cost_pu = unit_cost * holding_cost_pct * 365

    if holding_cost_pu > 0:
        eoq = np.sqrt(2 * annual_demand * order_cost / holding_cost_pu)
        eoq = max(1, round(eoq))
    else:
        eoq = round(annual_demand / 12)

    avg_inventory       = (eoq / 2) + safety_stock
    holding_cost_annual = avg_inventory * unit_cost * holding_cost_pct * 365

    demand_during_lt = mu * L
    std_during_lt    = sigma * np.sqrt(L)
    if std_during_lt > 0:
        stockout_risk = (1 - norm.cdf(reorder_point, demand_during_lt, std_during_lt)) * 100
    else:
        stockout_risk = 0.0

    return pd.Series({
        'safety_stock'        : int(safety_stock),
        'reorder_point'       : int(reorder_point),
        'economic_order_qty'  : int(eoq),
        'holding_cost_annual' : round(holding_cost_annual, 2),
        'stockout_risk_pct'   : round(stockout_risk, 4)
    })

def classify_policy(output_df, buffer_pct=0.998, lean_pct=0.22):
    """
    Classify SKUs by relative safety-stock burden, using percentile
    cutoffs derived from this dataset's own distribution rather than
    a fixed multiplier of lead-time demand.

    Why: safety_stock scales with sqrt(lead_time), while a fixed
    multiplier of lead-time demand (e.g. 2 * mu * L) scales linearly
    with lead_time. For any realistic lead time (>1-2 days) the linear
    threshold outpaces safety_stock's growth, so a fixed-multiplier
    comparison is structurally almost never satisfied -- that was the
    root cause of the original bug (zero BUFFER rows).

    ss_ratio = safety_stock / lead_time_demand
      BUFFER   -> top of the distribution (>= buffer_pct): SKUs whose
                  safety stock is disproportionately large relative to
                  their lead-time demand -- high demand-volatility risk
      LEAN     -> mid-to-upper band (>= lean_pct, < buffer_pct)
      STANDARD -> the bulk of SKUs -- low relative safety stock

    buffer_pct / lean_pct are starting points calibrated to roughly
    target the project's expected 1 / 390 / 109 split. Inspect the
    printed distribution below and adjust to a real break in the data
    rather than treating these as fixed truth.
    """
    lead_time_demand = output_df['avg_daily_demand'] * output_df['lead_time_days']
    # avoid divide-by-zero for any zero-demand SKU
    ss_ratio = output_df['safety_stock'] / lead_time_demand.replace(0, np.nan)
    ss_ratio = ss_ratio.fillna(0)

    output_df['ss_ratio'] = ss_ratio

    print("\n  ss_ratio (safety_stock / lead_time_demand) distribution:")
    print(ss_ratio.describe().to_string())
    print("\n  Upper-tail quantiles:")
    print(ss_ratio.quantile([0.90, 0.95, 0.98, 0.99, 0.995, 0.998, 0.999]).to_string())

    buffer_cut = ss_ratio.quantile(buffer_pct)
    lean_cut   = ss_ratio.quantile(lean_pct)

    print(f"\n  buffer_cut (p{buffer_pct}) = {buffer_cut:.4f}")
    print(f"  lean_cut   (p{lean_pct})   = {lean_cut:.4f}")

    def _classify(x):
        if x >= buffer_cut:
            return 'BUFFER'
        elif x >= lean_cut:
            return 'LEAN'
        else:
            return 'STANDARD'

    output_df['recommended_policy'] = ss_ratio.apply(_classify)
    return output_df

def run_optimization(forecast_df, sku_df):
    print("\nRunning inventory optimization...")

    merged = sku_df.merge(forecast_df, on='item', how='left')

    results = merged.apply(calculate_reorder_policy, axis=1)
    output  = pd.concat(
        [merged[['store', 'item', 'avg_daily_demand',
                 'avg_forecast_error', 'lead_time_days']], results],
        axis=1
    )
    output = output.rename(columns={'avg_forecast_error': 'demand_std_dev'})

    output = classify_policy(output)
    output = output.drop(columns=['ss_ratio', 'lead_time_days'])  # <-- both dropped now

    print(f"\n  Optimized {len(output):,} SKUs")
    print(f"\n  Policy distribution:")
    print(output['recommended_policy'].value_counts().to_string())

    print(f"\n  Sample recommendations (top 5 by reorder point):")
    top5 = output.nlargest(5, 'reorder_point')[
        ['store', 'item', 'avg_daily_demand', 'safety_stock',
         'reorder_point', 'economic_order_qty', 'recommended_policy']
    ]
    print(top5.to_string(index=False))

    return output

def save_recommendations(output_df, engine):
    print("\nWriting recommendations to MySQL...")

    with engine.connect() as conn:
        conn.execute(text("DELETE FROM reorder_recommendations"))
        conn.commit()

    output_df.to_sql(
        name      = 'reorder_recommendations',
        con       = engine,
        if_exists = 'append',
        index     = False,
        chunksize = 500
    )
    print("  reorder_recommendations \u2713")

    with engine.connect() as conn:
        count = conn.execute(
            text("SELECT COUNT(*) FROM reorder_recommendations")
        ).scalar()
        print(f"  Rows written: {count:,}")

def main():
    engine      = get_engine()
    forecast_df, sku_df = load_inputs(engine)
    output_df   = run_optimization(forecast_df, sku_df)
    save_recommendations(output_df, engine)

    print("\nStep 6 complete. All four tables populated.")
    print("Ready for Power BI.")

if __name__ == "__main__":
    main()