-- Dimension Tables
CREATE TABLE dim_product (
    item_id TEXT PRIMARY KEY,
    item_name TEXT,
    category TEXT,
    stock_level INTEGER,
    kpi_score FLOAT,
    inventory_value FLOAT
);

CREATE TABLE dim_date (
    date_key DATE PRIMARY KEY,
    year INT,
    month INT,
    month_name TEXT,
    weekday TEXT
);

-- Fact Table
CREATE TABLE fact_movements (
    movement_id TEXT PRIMARY KEY,
    item_id TEXT REFERENCES dim_product(item_id),
    movement_datetime TIMESTAMP,
    from_location TEXT,
    to_location TEXT,
    quantity_moved INTEGER,
    movement_type TEXT,
    net_change INTEGER,
    risk_score FLOAT
);