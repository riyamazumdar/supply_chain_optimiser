import pandas as pd
from sqlalchemy import create_engine
import os

DB_USER     = "root"
DB_PASSWORD = "your_pw"
DB_HOST     = "localhost"
DB_PORT     = 3307
DB_NAME     = "supply_chain_optimiser"

engine = create_engine(
    "mysql+pymysql://",
    connect_args={
        "host"  : DB_HOST,
        "port"  : DB_PORT,
        "user"  : DB_USER,
        "passwd": DB_PASSWORD,
        "db"    : DB_NAME
    }
)

tables = [
    'demand_history',
    'sku_master',
    'forecast_output',
    'reorder_recommendations'
]

print("Exporting tables to CSV...")
for table in tables:
    df = pd.read_sql(f"SELECT * FROM {table}", engine)
    path = f"data/processed/{table}.csv"
    df.to_csv(path, index=False)
    print(f"  {table:<30}: {len(df):,} rows → {path}")

print("\nDone. All CSVs in data/processed/")