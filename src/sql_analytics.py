"""Local SQLite analytics runner mirroring Oracle star-schema joins, GROUP BY, and window functions."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from src.config import SQLITE_DB_PATH, STAR_SCHEMA_DIR


def load_star_schema_to_sqlite(
    star_dir: Path = STAR_SCHEMA_DIR, db_path: Path = SQLITE_DB_PATH
) -> Path:
    """Load normalized CSVs from star_schema/ into a local SQLite database."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        for table in ("dim_locations", "dim_products", "dim_customers", "fact_sales"):
            df = pd.read_csv(star_dir / f"{table}.csv")
            df.to_sql(table, conn, if_exists="replace", index=False)

        conn.execute("CREATE INDEX IF NOT EXISTS idx_fact_order_month ON fact_sales(order_month)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_fact_location ON fact_sales(location_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_fact_product ON fact_sales(product_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_fact_customer ON fact_sales(customer_id)")
    return db_path


def run_analytical_queries(db_path: Path = SQLITE_DB_PATH) -> dict[str, pd.DataFrame]:
    """Execute core KPI, JOIN + GROUP BY, and window-function queries against SQLite."""
    queries = {
        "executive_kpis": """
            SELECT
                COUNT(DISTINCT transaction_id) AS total_orders,
                COUNT(DISTINCT customer_id) AS unique_customers,
                SUM(quantity) AS total_units_sold,
                ROUND(SUM(sales), 2) AS total_sales,
                ROUND(SUM(profit), 2) AS total_profit,
                ROUND(AVG(sales), 2) AS avg_order_value,
                ROUND((SUM(profit) * 100.0) / NULLIF(SUM(sales), 0), 2) AS profit_margin_pct,
                ROUND(AVG(is_returned) * 100.0, 2) AS return_rate_pct
            FROM fact_sales
        """,
        "regional_performance": """
            SELECT
                l.region,
                COUNT(f.transaction_id) AS total_orders,
                ROUND(SUM(f.sales), 2) AS total_sales,
                ROUND(SUM(f.profit), 2) AS total_profit,
                ROUND((SUM(f.profit) * 100.0) / NULLIF(SUM(f.sales), 0), 2) AS profit_margin_pct,
                ROUND(AVG(f.is_returned) * 100.0, 2) AS return_rate_pct,
                RANK() OVER (ORDER BY SUM(f.sales) DESC) AS sales_rank
            FROM fact_sales f
            INNER JOIN dim_locations l ON f.location_id = l.location_id
            GROUP BY l.region
            ORDER BY total_sales DESC
        """,
        "monthly_mom_ytd": """
            WITH monthly_kpi AS (
                SELECT
                    order_year,
                    order_month,
                    COUNT(transaction_id) AS total_orders,
                    ROUND(SUM(sales), 2) AS monthly_sales,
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
                    ((monthly_sales - LAG(monthly_sales) OVER (ORDER BY order_month)) * 100.0)
                    / NULLIF(LAG(monthly_sales) OVER (ORDER BY order_month), 0),
                    2
                ) AS mom_growth_pct,
                ROUND(
                    SUM(monthly_sales) OVER (
                        PARTITION BY order_year
                        ORDER BY order_month
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                    ),
                    2
                ) AS ytd_cumulative_sales
            FROM monthly_kpi
            ORDER BY order_month
        """,
        "top_products_per_region": """
            WITH regional_prod AS (
                SELECT
                    l.region,
                    p.product_category,
                    p.product,
                    SUM(f.quantity) AS units_sold,
                    ROUND(SUM(f.sales), 2) AS total_sales,
                    ROUND(SUM(f.profit), 2) AS total_profit
                FROM fact_sales f
                INNER JOIN dim_locations l ON f.location_id = l.location_id
                INNER JOIN dim_products p ON f.product_id = p.product_id
                GROUP BY l.region, p.product_category, p.product
            ),
            ranked AS (
                SELECT
                    *,
                    DENSE_RANK() OVER (PARTITION BY region ORDER BY total_sales DESC) AS region_rank
                FROM regional_prod
            )
            SELECT region, region_rank, product_category, product, units_sold, total_sales, total_profit
            FROM ranked
            WHERE region_rank <= 3
            ORDER BY region, region_rank
        """,
        "state_share_window": """
            WITH state_sales AS (
                SELECT
                    l.region,
                    l.state,
                    COUNT(f.transaction_id) AS total_orders,
                    ROUND(SUM(f.sales), 2) AS state_sales,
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
                RANK() OVER (ORDER BY state_sales DESC) AS national_rank,
                ROUND((state_sales * 100.0) / SUM(state_sales) OVER (), 2) AS national_share_pct
            FROM state_sales
            ORDER BY state_sales DESC
        """,
    }

    results: dict[str, pd.DataFrame] = {}
    with sqlite3.connect(db_path) as conn:
        for name, sql in queries.items():
            results[name] = pd.read_sql_query(sql, conn)
    return results


if __name__ == "__main__":
    load_star_schema_to_sqlite()
    outputs = run_analytical_queries()
    for title, df in outputs.items():
        print(f"\n=== {title.upper()} ===")
        print(df.head(10).to_string(index=False))
