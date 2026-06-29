SELECT
    item,
    ROUND(AVG(sales), 2) AS avg_daily_sales,
    ROUND(STD(sales), 2) AS std_dev_sales,
    ROUND(STD(sales) / AVG(sales), 4) AS coeff_of_variation,
    MIN(sales) AS min_sales,
    MAX(sales) AS max_sales
FROM demand_history
GROUP BY item
ORDER BY coeff_of_variation DESC;

WITH monthly_avg AS (
    SELECT
        item,
        MONTH(date)            AS month_num,
        AVG(sales)             AS avg_monthly_sales
    FROM demand_history
    GROUP BY item, MONTH(date)
),
annual_avg AS (
    SELECT
        item,
        AVG(sales)             AS avg_annual_sales
    FROM demand_history
    GROUP BY item
)

SELECT
    m.item,
    m.month_num,
    ROUND(m.avg_monthly_sales, 2)                           AS avg_monthly_sales,
    ROUND(a.avg_annual_sales, 2)                            AS avg_annual_sales,
    ROUND(m.avg_monthly_sales / a.avg_annual_sales, 4)      AS seasonality_index
FROM monthly_avg m
JOIN annual_avg a ON m.item = a.item
ORDER BY m.item, m.month_num;

WITH yearly AS (
    SELECT
        item,
        YEAR(date)             AS yr,
        ROUND(AVG(sales), 2)   AS avg_sales
    FROM demand_history
    GROUP BY item, YEAR(date)
),
yoy AS (
    SELECT
        item,
        yr,
        avg_sales,
        LAG(avg_sales) OVER (PARTITION BY item ORDER BY yr)   AS prev_year_sales
    FROM yearly
)
SELECT
    item,
    yr,
    avg_sales,
    prev_year_sales,
    ROUND(
        (avg_sales - prev_year_sales) / prev_year_sales * 100
    , 2)                                                      AS yoy_growth_pct
FROM yoy
WHERE prev_year_sales IS NOT NULL
ORDER BY item, yr;

SELECT
    s.store,
    s.item,
    ROUND(AVG(d.sales), 2)        AS avg_daily_demand,
    ROUND(STD(d.sales), 2)        AS demand_std_dev,
    s.unit_cost,
    s.stockout_cost,
    s.lead_time_days,
    s.service_level,
    ROUND(s.unit_cost *
          s.holding_cost_pct * 365, 2)  AS annual_holding_cost_per_unit
FROM demand_history d
JOIN sku_master s
    ON d.store = s.store AND d.item = s.item
GROUP BY
    s.store, s.item,
    s.unit_cost, s.holding_cost_pct,
    s.stockout_cost, s.lead_time_days,
    s.service_level
ORDER BY s.store, s.item;

WITH sku_stats AS (
    SELECT
        d.store,
        d.item,
        ROUND(AVG(d.sales), 2)          AS avg_daily_demand,
        ROUND(STD(d.sales), 2)          AS demand_std_dev,
        ROUND(STD(d.sales)
            / AVG(d.sales), 4)          AS coeff_of_variation,
        s.unit_cost,
        s.stockout_cost,
        s.lead_time_days,
        s.service_level
    FROM demand_history d
    JOIN sku_master s
        ON d.store = s.store AND d.item = s.item
    GROUP BY
        d.store, d.item,
        s.unit_cost, s.stockout_cost,
        s.lead_time_days, s.service_level
)
SELECT
    store,
    item,
    avg_daily_demand,
    demand_std_dev,
    coeff_of_variation,
    stockout_cost,
    lead_time_days,
    CASE
        WHEN coeff_of_variation > 0.37
         AND stockout_cost > 50   THEN 'CRITICAL'
        WHEN coeff_of_variation > 0.37
         OR  stockout_cost > 50   THEN 'HIGH'
        ELSE                           'STANDARD'
    END                               AS risk_category
FROM sku_stats
ORDER BY coeff_of_variation DESC, stockout_cost DESC;