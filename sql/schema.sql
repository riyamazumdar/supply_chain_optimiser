CREATE TABLE demand_history (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    date        DATE NOT NULL,
    store       TINYINT NOT NULL,
    item        TINYINT NOT NULL,
    sales       INT NOT NULL,
    INDEX idx_store_item (store, item),
    INDEX idx_date (date)
);

CREATE TABLE sku_master (
    sku_id              INT AUTO_INCREMENT PRIMARY KEY,
    store               TINYINT NOT NULL,
    item                TINYINT NOT NULL,
    unit_cost           DECIMAL(10,2) NOT NULL,
    holding_cost_pct    DECIMAL(5,4) NOT NULL,
    stockout_cost       DECIMAL(10,2) NOT NULL,
    lead_time_days      TINYINT NOT NULL,
    service_level       DECIMAL(4,3) NOT NULL,
    UNIQUE KEY uq_store_item (store, item)
);

CREATE TABLE forecast_output (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    store           TINYINT NOT NULL,
    item            TINYINT NOT NULL,
    forecast_date   DATE NOT NULL,
    predicted_sales DECIMAL(10,2) NOT NULL,
    forecast_error  DECIMAL(10,2) NOT NULL,
    model_used      VARCHAR(50),
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_store_item_date (store, item, forecast_date)
);

CREATE TABLE reorder_recommendations (
    id                  INT AUTO_INCREMENT PRIMARY KEY,
    store               TINYINT NOT NULL,
    item                TINYINT NOT NULL,
    avg_daily_demand    DECIMAL(10,2),
    demand_std_dev      DECIMAL(10,2),
    safety_stock        INT NOT NULL,
    reorder_point       INT NOT NULL,
    economic_order_qty  INT NOT NULL,
    holding_cost_annual DECIMAL(10,2),
    stockout_risk_pct   DECIMAL(5,2),
    recommended_policy  VARCHAR(20),
    calculated_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_store_item (store, item)
);
