import sqlalchemy as sa
from sqlalchemy import text

DB_USER     = "root"
DB_PASSWORD = "your_pw"
DB_HOST     = "localhost"
DB_PORT     = 3307
DB_NAME     = "supply_chain_optimiser"

engine = sa.create_engine(
    "mysql+pymysql://",
    connect_args={
        "host"  : DB_HOST,
        "port"  : DB_PORT,
        "user"  : DB_USER,
        "passwd": DB_PASSWORD,
        "db"    : DB_NAME
    }
)

with engine.connect() as conn:

    print("=" * 50)
    print("QUERY 3 — YoY Growth (growing vs shrinking)")
    print("=" * 50)
    result = conn.execute(text("""
        WITH yearly AS (
            SELECT item, YEAR(date) AS yr,
                   ROUND(AVG(sales), 2) AS avg_sales
            FROM demand_history
            GROUP BY item, YEAR(date)
        ),
        yoy AS (
            SELECT item, yr, avg_sales,
                   LAG(avg_sales) OVER (PARTITION BY item ORDER BY yr) AS prev_year_sales
            FROM yearly
        )
        SELECT
            SUM(CASE WHEN (avg_sales - prev_year_sales) > 0 THEN 1 ELSE 0 END) AS growing,
            SUM(CASE WHEN (avg_sales - prev_year_sales) <= 0 THEN 1 ELSE 0 END) AS shrinking
        FROM yoy
        WHERE prev_year_sales IS NOT NULL
    """))
    for row in result:
        print(f"  Growing  : {row[0]}")
        print(f"  Shrinking: {row[1]}")

    print()
    print("=" * 50)
    print("QUERY 5 — Risk Category Summary")
    print("=" * 50)
    result = conn.execute(text("""
        WITH sku_stats AS (
            SELECT
                d.store, d.item,
                ROUND(STD(d.sales) / AVG(d.sales), 4)  AS coeff_of_variation,
                s.stockout_cost
            FROM demand_history d
            JOIN sku_master s ON d.store = s.store AND d.item = s.item
            GROUP BY d.store, d.item, s.stockout_cost
        )
        SELECT
            risk_category,
            COUNT(*) AS sku_count
        FROM (
            SELECT
                CASE
                    WHEN coeff_of_variation > 0.37
                     AND stockout_cost > 50  THEN 'CRITICAL'
                    WHEN coeff_of_variation > 0.37
                     OR  stockout_cost > 50  THEN 'HIGH'
                    ELSE                          'STANDARD'
                END AS risk_category
            FROM sku_stats
        ) categorised
        GROUP BY risk_category
        ORDER BY FIELD(risk_category, 'CRITICAL', 'HIGH', 'STANDARD')
    """))
    print(f"  {'Category':<12} {'SKU Count':>10}")
    print(f"  {'-'*12} {'-'*10}")
    for row in result:
        print(f"  {row[0]:<12} {row[1]:>10}")

    print()
    print("=" * 50)
    print("BONUS — Top 5 highest risk SKUs")
    print("=" * 50)
    result = conn.execute(text("""
        SELECT
            d.store,
            d.item,
            ROUND(STD(d.sales) / AVG(d.sales), 4)  AS coeff_of_variation,
            s.stockout_cost,
            s.lead_time_days
        FROM demand_history d
        JOIN sku_master s ON d.store = s.store AND d.item = s.item
        GROUP BY d.store, d.item, s.stockout_cost, s.lead_time_days
        ORDER BY coeff_of_variation DESC, stockout_cost DESC
        LIMIT 5
    """))
    print(f"  {'Store':<6} {'Item':<6} {'CV':<8} {'Stockout $':<12} {'Lead Days'}")
    print(f"  {'-'*6} {'-'*6} {'-'*8} {'-'*12} {'-'*9}")
    for row in result:
        print(f"  {row[0]:<6} {row[1]:<6} {row[2]:<8} {row[3]:<12} {row[4]}")

print("\nDone.")