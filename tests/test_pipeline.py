"""Automated pytest suite verifying pandas cleaning, star-schema integrity, and SQL analytics."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.data_cleaning import run_cleaning_pipeline
from src.sql_analytics import load_star_schema_to_sqlite, run_analytical_queries


def test_cleaning_and_star_schema_integrity(tmp_path: Path) -> None:
    cleaned_csv = tmp_path / "cleaned.csv"
    report_json = tmp_path / "report.json"
    star_dir = tmp_path / "star_schema"
    sqlite_db = tmp_path / "test_retail.db"

    df, report = run_cleaning_pipeline(
        cleaned_path=cleaned_csv,
        report_path=report_json,
        star_dir=star_dir,
    )

    assert report["raw_rows"] == 7084
    assert report["cleaned_rows"] == 7000
    assert report["duplicates_removed"] == 84
    assert report["remaining_null_cells"] == 0

    assert set(df["Region"].unique()) == {"North", "South", "East", "West"}
    assert set(df["Gender"].unique()) == {"Male", "Female"}
    assert df["Age"].between(18, 90).all()
    assert df["Discount"].between(0.0, 1.0).all()
    assert df["Delivery_Days"].ge(0).all()

    fact = pd.read_csv(star_dir / "fact_sales.csv")
    dim_loc = pd.read_csv(star_dir / "dim_locations.csv")
    dim_prod = pd.read_csv(star_dir / "dim_products.csv")
    dim_cust = pd.read_csv(star_dir / "dim_customers.csv")

    assert len(fact) == 7000
    assert fact["Location_ID"].isin(dim_loc["Location_ID"]).all()
    assert fact["Product_ID"].isin(dim_prod["Product_ID"]).all()
    assert fact["Customer_ID"].isin(dim_cust["Customer_ID"]).all()

    load_star_schema_to_sqlite(star_dir=star_dir, db_path=sqlite_db)
    results = run_analytical_queries(db_path=sqlite_db)

    kpi_sales = float(results["executive_kpis"].loc[0, "total_sales"])
    assert abs(kpi_sales - float(df["Sales"].sum())) < 0.1
    assert len(results["regional_performance"]) == 4
    assert len(results["top_products_per_region"]) == 12
