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
    """
    mu      = row['avg_daily_demand']     
    sigma   = row['avg_forecast_error']
    L       = row['lead_time_days']
    Z       = norm.ppf(row['service_level'])

    unit_cost       = row['unit_cost']
    holding_cost_pct= row['holding_cost_pct']
    stockout_cost   = row['stockout_cost']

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


    demand_during_lt    = mu * L
    std_during_lt       = sigma * np.sqrt(L)
    if std_during_lt > 0:
        stockout_risk = (1 - norm.cdf(reorder_point, demand_during_lt, std_during_lt)) * 100
    else:
        stockout_risk = 0.0

    if safety_stock > 2 * mu * L:
        policy = 'BUFFER'
    elif safety_stock < 0.5 * mu * L:
        policy = 'LEAN'
    else:
        policy = 'STANDARD'

    return pd.Series({
        'safety_stock'        : int(safety_stock),
        'reorder_point'       : int(reorder_point),
        'economic_order_qty'  : int(eoq),
        'holding_cost_annual' : round(holding_cost_annual, 2),
        'stockout_risk_pct'   : round(stockout_risk, 4),
        'recommended_policy'  : policy
    })

def run_optimization(forecast_df, sku_df):
    print("\nRunning inventory optimization...")

    merged = sku_df.merge(forecast_df, on='item', how='left')

    results = merged.apply(calculate_reorder_policy, axis=1)
    output  = pd.concat([merged[['store','item','avg_daily_demand',
                                  'avg_forecast_error']], results], axis=1)
    output  = output.rename(columns={'avg_forecast_error': 'demand_std_dev'})

    print(f"  Optimized {len(output):,} SKUs")
    print(f"\n  Policy distribution:")
    print(output['recommended_policy'].value_counts().to_string())

    print(f"\n  Sample recommendations (top 5 by reorder point):")
    top5 = output.nlargest(5, 'reorder_point')[
        ['store','item','avg_daily_demand','safety_stock',
         'reorder_point','economic_order_qty','recommended_policy']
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
    print("  reorder_recommendations ✓")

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