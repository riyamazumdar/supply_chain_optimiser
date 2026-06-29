import pandas as pd
from sqlalchemy import create_engine, text
from extract import extract
from transform import transform

DB_USER     = "root"
DB_PASSWORD = "your_pw"
DB_HOST     = "localhost"
DB_PORT     = "3307"
DB_NAME     = "supply_chain_optimiser"

def get_engine():
    engine = create_engine(
        "mysql+pymysql://",
        connect_args={
            "host"  : DB_HOST,
            "port"  : int(DB_PORT),
            "user"  : DB_USER,
            "passwd": DB_PASSWORD,
            "db"    : DB_NAME
        }
    )
    return engine

def load():
    raw = extract()
    demand, sku_master = transform(raw)

    engine = get_engine()

    print("\nLoading demand_history into MySQL...")
    print("  (913k rows — expect 60–90 seconds)")
    demand.to_sql(
        name      = 'demand_history',
        con       = engine,
        if_exists = 'append',
        index     = False,
        chunksize = 10000
    )
    print("  demand_history ✓")

    print("\nLoading sku_master into MySQL...")
    sku_master.to_sql(
        name      = 'sku_master',
        con       = engine,
        if_exists = 'append',
        index     = False,
        chunksize = 500
    )
    print("  sku_master ✓")

    print("\nVerifying row counts...")
    with engine.connect() as conn:
        for table in ['demand_history', 'sku_master']:
            count = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
            print(f"  {table:<20}: {count:,} rows")

    print("\nAll done. Database is ready for SQL analysis.")

if __name__ == "__main__":
    load()