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

CREATE TABLE IF NOT EXISTS expeditions (
    expedition_id SERIAL PRIMARY KEY,
    origin VARCHAR(50) NOT NULL,
    destination VARCHAR(50) NOT NULL,
    box_name VARCHAR(10) NOT NULL REFERENCES boxes (box_name),
    mode VARCHAR(20) NOT NULL,
    incoterm VARCHAR(3) NOT NULL,
    total_weight_kg NUMERIC(10,3) NOT NULL,
    freight_eur NUMERIC(10,2) NOT NULL,
    min_days INTEGER NOT NULL,
    max_days INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    cancelled_at TIMESTAMPTZ
);

-- Événements à envoyer à Redis. « sent_at » reste vide tant que Redis ne l'a pas reçu.
CREATE TABLE IF NOT EXISTS outbox (
    outbox_id BIGSERIAL PRIMARY KEY,
    event_id UUID UNIQUE NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS outbox_en_attente ON outbox (outbox_id) WHERE sent_at IS NULL;
