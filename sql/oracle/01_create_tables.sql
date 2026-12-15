-- ============================================================================
-- Project 1: Sales Performance Dashboard (Retail & E-Commerce)
-- Oracle SQL DDL: Star Schema Tables, Constraints & Analytical Indexes
-- ============================================================================

-- Drop tables safely if re-running in Oracle 12c+ / 19c+ / 23c
BEGIN EXECUTE IMMEDIATE 'DROP TABLE fact_sales CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE dim_locations CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE dim_products CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE dim_customers CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/

CREATE TABLE dim_locations (
    location_id   VARCHAR2(16)  CONSTRAINT pk_dim_locations PRIMARY KEY,
    region        VARCHAR2(20)  NOT NULL,
    state         VARCHAR2(60)  NOT NULL,
    city          VARCHAR2(60)  NOT NULL,
    CONSTRAINT uq_dim_locations_geo UNIQUE (region, state, city)
);

CREATE TABLE dim_products (
    product_id        VARCHAR2(16)   CONSTRAINT pk_dim_products PRIMARY KEY,
    product           VARCHAR2(120)  NOT NULL,
    product_category  VARCHAR2(60)   NOT NULL,
    CONSTRAINT uq_dim_products_name UNIQUE (product, product_category)
);

CREATE TABLE dim_customers (
    customer_id        VARCHAR2(20)  CONSTRAINT pk_dim_customers PRIMARY KEY,
    gender             VARCHAR2(16)  NOT NULL,
    age                NUMBER(3)     CHECK (age BETWEEN 18 AND 90),
    income             NUMBER(12,2)  CHECK (income > 0),
    preferred_segment  VARCHAR2(30)  NOT NULL,
    first_order_date   DATE          NOT NULL,
    last_order_date    DATE          NOT NULL,
    age_group          VARCHAR2(16)  NOT NULL
);

CREATE TABLE fact_sales (
    transaction_id      VARCHAR2(20)  CONSTRAINT pk_fact_sales PRIMARY KEY,
    customer_id         VARCHAR2(20)  NOT NULL,
    product_id          VARCHAR2(16)  NOT NULL,
    location_id         VARCHAR2(16)  NOT NULL,
    order_date          DATE          NOT NULL,
    delivery_date       DATE          NOT NULL,
    delivery_days       NUMBER(4)     CHECK (delivery_days >= 0),
    order_year          NUMBER(4)     NOT NULL,
    order_quarter       VARCHAR2(4)   NOT NULL,
    order_month         VARCHAR2(7)   NOT NULL,
    customer_segment    VARCHAR2(30)  NOT NULL,
    delivery_mode       VARCHAR2(30)  NOT NULL,
    payment_method      VARCHAR2(40)  NOT NULL,
    quantity            NUMBER(6)     CHECK (quantity > 0),
    unit_price          NUMBER(12,2)  CHECK (unit_price > 0),
    discount            NUMBER(5,2)   CHECK (discount BETWEEN 0 AND 1),
    gross_sales         NUMBER(14,2)  NOT NULL,
    discount_amount     NUMBER(14,2)  NOT NULL,
    sales               NUMBER(14,2)  NOT NULL,
    cost                NUMBER(14,2)  NOT NULL,
    profit              NUMBER(14,2)  NOT NULL,
    profit_margin_pct   NUMBER(6,2)   NOT NULL,
    customer_rating     NUMBER(3,1)   CHECK (customer_rating BETWEEN 1 AND 5),
    satisfaction_level  VARCHAR2(16)  NOT NULL,
    returned            VARCHAR2(5)   CHECK (returned IN ('Yes', 'No')),
    is_returned         NUMBER(1)     CHECK (is_returned IN (0, 1)),
    CONSTRAINT fk_fact_customer FOREIGN KEY (customer_id) REFERENCES dim_customers(customer_id),
    CONSTRAINT fk_fact_product  FOREIGN KEY (product_id)  REFERENCES dim_products(product_id),
    CONSTRAINT fk_fact_location FOREIGN KEY (location_id) REFERENCES dim_locations(location_id)
);

-- Indexes to accelerate Power BI DirectQuery / analytical joins & filters
CREATE INDEX idx_fact_order_date   ON fact_sales (order_date);
CREATE INDEX idx_fact_order_month  ON fact_sales (order_month);
CREATE INDEX idx_fact_location     ON fact_sales (location_id);
CREATE INDEX idx_fact_product      ON fact_sales (product_id);
CREATE INDEX idx_fact_customer     ON fact_sales (customer_id);
