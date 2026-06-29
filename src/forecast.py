import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
from statsmodels.tsa.holtwinters import ExponentialSmoothing
import warnings
warnings.filterwarnings('ignore')

DB_USER     = "root"
DB_PASSWORD = "your_pw"
DB_HOST     = "localhost"
DB_PORT     = 3307
DB_NAME     = "supply_chain_optimiser"

FORECAST_DAYS  = 90
TRAIN_CUTOFF   = "2017-06-30"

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

def load_demand(engine):
    print("Loading demand history from MySQL...")
    query = """
        SELECT date, item, SUM(sales) AS total_sales
        FROM demand_history
        GROUP BY date, item
        ORDER BY item, date
    """
    df = pd.read_sql(query, engine, parse_dates=['date'])
    print(f"  Loaded {len(df):,} rows across {df['item'].nunique()} items")
    return df

def fit_forecast_item(item_df, item_id):
    """
    Fit Holt-Winters Exponential Smoothing for one item.
    Returns forecast dataframe + forecast error (std of residuals).
    """
    ts = item_df.set_index('date')['total_sales'].asfreq('D').ffill()

    train = ts[ts.index <= TRAIN_CUTOFF]
    valid = ts[ts.index >  TRAIN_CUTOFF]

    model = ExponentialSmoothing(
        train,
        trend='add',
        seasonal='add',
        seasonal_periods=7
    ).fit(optimized=True)

    residuals       = train - model.fittedvalues
    forecast_error  = float(residuals.std())

    last_date       = ts.index.max()
    forecast_index  = pd.date_range(
        start=last_date + pd.Timedelta(days=1),
        periods=FORECAST_DAYS,
        freq='D'
    )
    forecast_values = model.forecast(FORECAST_DAYS)

    forecast_df = pd.DataFrame({
        'store'          : 0,
        'item'           : item_id,
        'forecast_date'  : forecast_index,
        'predicted_sales': np.maximum(forecast_values.values, 0),
        'forecast_error' : forecast_error,
        'model_used'     : 'HoltWinters_additive'
    })

    return forecast_df, forecast_error

def run_forecast(engine):
    demand_df   = load_demand(engine)
    items       = sorted(demand_df['item'].unique())
    all_forecasts = []

    print(f"\nFitting models for {len(items)} items...")
    print(f"  {'Item':<6} {'Avg Forecast':<14} {'Forecast Error (std)'}")
    print(f"  {'-'*6} {'-'*14} {'-'*20}")

    for item_id in items:
        item_df      = demand_df[demand_df['item'] == item_id].copy()
        forecast_df, error = fit_forecast_item(item_df, item_id)
        all_forecasts.append(forecast_df)

        avg_forecast = forecast_df['predicted_sales'].mean()
        print(f"  {item_id:<6} {avg_forecast:<14.2f} {error:.2f}")

    combined = pd.concat(all_forecasts, ignore_index=True)
    print(f"\nTotal forecast rows: {len(combined):,}")
    return combined

def save_forecasts(forecast_df, engine):
    print("\nWriting forecasts to MySQL...")

    with engine.connect() as conn:
        conn.execute(text("DELETE FROM forecast_output"))
        conn.commit()

    forecast_df.to_sql(
        name      = 'forecast_output',
        con       = engine,
        if_exists = 'append',
        index     = False,
        chunksize = 1000
    )
    print("  forecast_output ✓")

    with engine.connect() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM forecast_output")).scalar()
        print(f"  Rows written: {count:,}")

def main():
    engine = get_engine()
    forecast_df = run_forecast(engine)
    save_forecasts(forecast_df, engine)
    print("\nStep 5 complete. Ready for optimization.")

if __name__ == "__main__":
    main()