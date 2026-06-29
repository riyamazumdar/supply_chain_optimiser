import pandas as pd
import numpy as np

np.random.seed(42)

def transform(df):
    print("\nTransforming demand history...")
    df = df.copy()
    df['date'] = pd.to_datetime(df['date'])
    df['store'] = df['store'].astype(int)
    df['item']  = df['item'].astype(int)
    df['sales'] = df['sales'].astype(int)
    df = df.sort_values(['store', 'item', 'date']).reset_index(drop=True)
    print(f"  demand_history rows : {len(df):,}")

    print("  Generating synthetic cost parameters...")
    skus = []
    for store in sorted(df['store'].unique()):
        for item in sorted(df['item'].unique()):

            if item <= 17:
                unit_cost = round(np.random.uniform(5, 20), 2)
            elif item <= 34:
                unit_cost = round(np.random.uniform(20, 60), 2)
            else:
                unit_cost = round(np.random.uniform(60, 150), 2)

            holding_cost_pct = round(np.random.uniform(0.20, 0.30) / 365, 6)

            stockout_cost = round(unit_cost * np.random.uniform(2, 5), 2)

            lead_time_days = int(np.random.choice([3, 5, 7, 10, 14]))

            if unit_cost > 60:
                service_level = 0.99
            elif unit_cost > 20:
                service_level = 0.95
            else:
                service_level = 0.90

            skus.append({
                'store'           : store,
                'item'            : item,
                'unit_cost'       : unit_cost,
                'holding_cost_pct': holding_cost_pct,
                'stockout_cost'   : stockout_cost,
                'lead_time_days'  : lead_time_days,
                'service_level'   : service_level
            })

    sku_master = pd.DataFrame(skus)
    print(f"  sku_master rows     : {len(sku_master):,}")
    print(f"\n  Sample cost parameters:")
    print(sku_master[['store','item','unit_cost','stockout_cost',
                       'lead_time_days','service_level']].head(8).to_string(index=False))

    return df, sku_master

if __name__ == "__main__":
    from extract import extract
    raw = extract()
    demand, skus = transform(raw)