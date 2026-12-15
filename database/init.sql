CREATE TABLE IF NOT EXISTS boxes (
    box_id INTEGER PRIMARY KEY,
    box_name VARCHAR(10) UNIQUE NOT NULL,
    length_cm NUMERIC(10,2) NOT NULL,
    width_cm NUMERIC(10,2) NOT NULL,
    height_cm NUMERIC(10,2) NOT NULL,
    empty_weight_kg NUMERIC(10,3) NOT NULL,
    max_load_kg NUMERIC(10,2) NOT NULL,
    price_eur NUMERIC(10,2) NOT NULL,
    material VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS shipping_rates (
    route_id SERIAL PRIMARY KEY,
    origin VARCHAR(50) NOT NULL,
    destination VARCHAR(50) NOT NULL,
    mode VARCHAR(20) NOT NULL,
    rate_eur NUMERIC(10,2) NOT NULL,
    billing_unit VARCHAR(10) NOT NULL,
    fixed_fee_eur NUMERIC(10,2) NOT NULL,
    min_days INTEGER NOT NULL,
    max_days INTEGER NOT NULL,
    UNIQUE (origin, destination, mode),
    CHECK (min_days <= max_days)
);
