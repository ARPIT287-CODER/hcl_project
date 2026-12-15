-- ============================================================================
-- Project 1: Sales Performance Dashboard (Retail & E-Commerce)
-- Oracle SQL: Joins & GROUP BY Analytical Queries
-- ============================================================================

-- 1. Executive KPI Summary
SELECT
    COUNT(DISTINCT transaction_id)                        AS total_orders,
    COUNT(DISTINCT customer_id)                           AS unique_customers,
    SUM(quantity)                                         AS total_units_sold,
    ROUND(SUM(gross_sales), 2)                            AS total_gross_sales,
    ROUND(SUM(discount_amount), 2)                        AS total_discounts,
    ROUND(SUM(sales), 2)                                  AS total_net_sales,
    ROUND(SUM(profit), 2)                                 AS total_profit,
    ROUND(AVG(sales), 2)                                  AS avg_order_value,
    ROUND((SUM(profit) / NULLIF(SUM(sales), 0)) * 100, 2) AS profit_margin_pct,
    ROUND(AVG(is_returned) * 100, 2)                      AS return_rate_pct,
    ROUND(AVG(customer_rating), 2)                        AS avg_customer_rating
FROM fact_sales;

-- 2. Regional & State Performance (INNER JOIN + GROUP BY)
SELECT
    l.region,
    l.state,
    COUNT(f.transaction_id)                               AS total_orders,
    COUNT(DISTINCT f.customer_id)                         AS unique_customers,
    ROUND(SUM(f.sales), 2)                                AS total_sales,
    ROUND(SUM(f.profit), 2)                               AS total_profit,
    ROUND((SUM(f.profit) / NULLIF(SUM(f.sales), 0)) * 100, 2) AS profit_margin_pct,
    ROUND(AVG(f.is_returned) * 100, 2)                    AS return_rate_pct
FROM fact_sales f
INNER JOIN dim_locations l
    ON f.location_id = l.location_id
GROUP BY l.region, l.state
ORDER BY total_sales DESC;

-- 3. Product Category & Product Performance
SELECT
    p.product_category,
    p.product,
    COUNT(f.transaction_id)                               AS order_count,
    SUM(f.quantity)                                       AS units_sold,
    ROUND(SUM(f.sales), 2)                                AS total_sales,
    ROUND(SUM(f.profit), 2)                               AS total_profit,
    ROUND(AVG(f.discount) * 100, 2)                       AS avg_discount_pct,
    ROUND(AVG(f.customer_rating), 2)                      AS avg_rating
FROM fact_sales f
INNER JOIN dim_products p
    ON f.product_id = p.product_id
GROUP BY p.product_category, p.product
HAVING SUM(f.sales) > 0
ORDER BY p.product_category, total_sales DESC;

-- 4. Customer Segment & Gender Demographics (JOIN DIM_CUSTOMERS)
SELECT
    f.customer_segment,
    c.gender,
    c.age_group,
    COUNT(f.transaction_id)                               AS total_orders,
    ROUND(SUM(f.sales), 2)                                AS total_sales,
    ROUND(AVG(f.sales), 2)                                AS avg_order_value,
    ROUND(SUM(f.profit), 2)                               AS total_profit
FROM fact_sales f
INNER JOIN dim_customers c
    ON f.customer_id = c.customer_id
GROUP BY f.customer_segment, c.gender, c.age_group
ORDER BY f.customer_segment, total_sales DESC;

-- 5. Monthly Sales & Profit Trend
SELECT
    order_year,
    order_quarter,
    order_month,
    COUNT(transaction_id)                                 AS total_orders,
    ROUND(SUM(sales), 2)                                  AS monthly_sales,
    ROUND(SUM(profit), 2)                                 AS monthly_profit,
    ROUND((SUM(profit) / NULLIF(SUM(sales), 0)) * 100, 2) AS profit_margin_pct
FROM fact_sales
GROUP BY order_year, order_quarter, order_month
ORDER BY order_month;

-- 6. Delivery Mode SLA & Payment Method Analysis
SELECT
    delivery_mode,
    payment_method,
    COUNT(transaction_id)                                 AS total_orders,
    ROUND(AVG(delivery_days), 2)                          AS avg_delivery_days,
    ROUND(SUM(sales), 2)                                  AS total_sales,
    ROUND(AVG(is_returned) * 100, 2)                      AS return_rate_pct
FROM fact_sales
GROUP BY delivery_mode, payment_method
ORDER BY delivery_mode, total_sales DESC;
