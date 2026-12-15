-- ============================================================================
-- Project 1: Sales Performance Dashboard (Retail & E-Commerce)
-- Oracle SQL: Window Functions (RANK, DENSE_RANK, LAG, Running Totals, NTILE)
-- ============================================================================

-- 1. Monthly Revenue with MoM Growth %, Cumulative YTD Sales & 3-Month Moving Average
WITH monthly_kpi AS (
    SELECT
        order_year,
        order_month,
        COUNT(transaction_id) AS total_orders,
        ROUND(SUM(sales), 2)  AS monthly_sales,
        ROUND(SUM(profit), 2) AS monthly_profit
    FROM fact_sales
    GROUP BY order_year, order_month
)
SELECT
    order_year,
    order_month,
    total_orders,
    monthly_sales,
    monthly_profit,
    LAG(monthly_sales) OVER (ORDER BY order_month) AS prev_month_sales,
    ROUND(
        ((monthly_sales - LAG(monthly_sales) OVER (ORDER BY order_month))
        / NULLIF(LAG(monthly_sales) OVER (ORDER BY order_month), 0)) * 100,
        2
    ) AS mom_growth_pct,
    ROUND(
        SUM(monthly_sales) OVER (
            PARTITION BY order_year
            ORDER BY order_month
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ),
        2
    ) AS ytd_cumulative_sales,
    ROUND(
        AVG(monthly_sales) OVER (
            ORDER BY order_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS rolling_3m_avg_sales
FROM monthly_kpi
ORDER BY order_month;

-- 2. Top 3 Products per Region by Revenue (DENSE_RANK + PARTITION BY)
WITH regional_product_sales AS (
    SELECT
        l.region,
        p.product_category,
        p.product,
        SUM(f.quantity)       AS units_sold,
        ROUND(SUM(f.sales), 2)  AS total_sales,
        ROUND(SUM(f.profit), 2) AS total_profit
    FROM fact_sales f
    INNER JOIN dim_locations l ON f.location_id = l.location_id
    INNER JOIN dim_products  p ON f.product_id  = p.product_id
    GROUP BY l.region, p.product_category, p.product
),
ranked_products AS (
    SELECT
        region,
        product_category,
        product,
        units_sold,
        total_sales,
        total_profit,
        DENSE_RANK() OVER (PARTITION BY region ORDER BY total_sales DESC) AS region_rank
    FROM regional_product_sales
)
SELECT
    region,
    region_rank,
    product_category,
    product,
    units_sold,
    total_sales,
    total_profit
FROM ranked_products
WHERE region_rank <= 3
ORDER BY region, region_rank;

-- 3. State Revenue Share % & Regional Contribution (Window Aggregates)
WITH state_sales AS (
    SELECT
        l.region,
        l.state,
        COUNT(f.transaction_id) AS total_orders,
        ROUND(SUM(f.sales), 2)  AS state_sales,
        ROUND(SUM(f.profit), 2) AS state_profit
    FROM fact_sales f
    INNER JOIN dim_locations l ON f.location_id = l.location_id
    GROUP BY l.region, l.state
)
SELECT
    region,
    state,
    total_orders,
    state_sales,
    state_profit,
    RANK() OVER (ORDER BY state_sales DESC)                                      AS national_rank,
    RANK() OVER (PARTITION BY region ORDER BY state_sales DESC)                  AS regional_rank,
    ROUND((state_sales / NULLIF(SUM(state_sales) OVER (PARTITION BY region), 0)) * 100, 2) AS region_share_pct,
    ROUND((state_sales / NULLIF(SUM(state_sales) OVER (), 0)) * 100, 2)                    AS national_share_pct
FROM state_sales
ORDER BY state_sales DESC;

-- 4. Customer Lifetime Value Tiering with NTILE(4)
WITH customer_clv AS (
    SELECT
        c.customer_id,
        c.gender,
        c.age_group,
        c.preferred_segment,
        COUNT(f.transaction_id) AS total_orders,
        ROUND(SUM(f.sales), 2)  AS lifetime_sales,
        ROUND(SUM(f.profit), 2) AS lifetime_profit
    FROM fact_sales f
    INNER JOIN dim_customers c ON f.customer_id = c.customer_id
    GROUP BY c.customer_id, c.gender, c.age_group, c.preferred_segment
)
SELECT
    customer_id,
    gender,
    age_group,
    preferred_segment,
    total_orders,
    lifetime_sales,
    lifetime_profit,
    NTILE(4) OVER (ORDER BY lifetime_sales DESC) AS clv_quartile,
    ROW_NUMBER() OVER (ORDER BY lifetime_sales DESC) AS overall_rank
FROM customer_clv
ORDER BY overall_rank;
