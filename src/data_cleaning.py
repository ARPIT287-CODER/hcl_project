"""Pandas data cleaning pipeline and star-schema exporter for retail sales data."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config import (
    CLEANED_DATA_PATH,
    CLEANED_DIR,
    CLEANING_REPORT_PATH,
    GENDER_MAP,
    MAX_VALID_AGE,
    MAX_VALID_DISCOUNT,
    MIN_VALID_AGE,
    MIN_VALID_DISCOUNT,
    RAW_DATA_PATH,
    REGION_MAP,
    STAR_SCHEMA_DIR,
    STATE_TO_REGION,
)

_DATE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^\d{4}-\d{2}-\d{2}$"), "%Y-%m-%d"),
    (re.compile(r"^\d{2}-[A-Za-z]{3}-\d{4}$"), "%d-%b-%Y"),
    (re.compile(r"^\d{2}/\d{2}/\d{4}$"), "%d/%m/%Y"),
    (re.compile(r"^\d{2}-\d{2}-\d{4}$"), "%m-%d-%Y"),
]


def parse_mixed_date_series(series: pd.Series) -> pd.Series:
    """Parse mixed date string formats unambiguously into pandas Timestamps."""
    text = series.astype("string").str.strip()
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")

    for pattern, fmt in _DATE_PATTERNS:
        mask = text.notna() & text.str.match(pattern, na=False) & parsed.isna()
        if mask.any():
            parsed.loc[mask] = pd.to_datetime(text.loc[mask], format=fmt, errors="coerce")

    remaining = text.notna() & (text != "") & parsed.isna()
    if remaining.any():
        parsed.loc[remaining] = pd.to_datetime(text.loc[remaining], errors="coerce")

    return parsed


def _standardize_categories(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Trim whitespace and normalize Region and Gender labels."""
    stats: dict[str, int] = {}

    obj_cols = df.select_dtypes(include=["object", "string"]).columns
    for col in obj_cols:
        df[col] = df[col].astype("string").str.strip()

    raw_region = df["Region"].copy()
    norm_region = df["Region"].str.lower().map(REGION_MAP).fillna(df["Region"].str.title())
    # Enforce canonical Region using verified State -> Region mapping where available
    state_region = df["State"].map(STATE_TO_REGION)
    df["Region"] = state_region.fillna(norm_region)
    stats["regions_standardized"] = int((raw_region != df["Region"]).sum())

    raw_gender = df["Gender"].copy()
    df["Gender"] = df["Gender"].str.lower().map(GENDER_MAP).fillna("Other")
    stats["genders_standardized"] = int((raw_gender != df["Gender"]).sum())

    return df, stats


def _clean_discounts(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Repair missing or out-of-range discounts using Sales = Qty * Unit_Price * (1 - d)."""
    for col in ("Quantity", "Unit_Price", "Discount", "Sales", "Cost", "Profit"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    invalid_disc = (
        df["Discount"].isna()
        | (df["Discount"] < MIN_VALID_DISCOUNT)
        | (df["Discount"] > MAX_VALID_DISCOUNT)
    )
    fixed_count = int(invalid_disc.sum())

    if fixed_count > 0:
        gross = df.loc[invalid_disc, "Quantity"] * df.loc[invalid_disc, "Unit_Price"]
        inferred = (1.0 - (df.loc[invalid_disc, "Sales"] / gross)).clip(0.0, 0.90).round(2)
        df.loc[invalid_disc, "Discount"] = inferred

    return df, fixed_count


def _clean_demographics_and_ratings(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Handle invalid ages, missing incomes, ratings, and satisfaction levels."""
    stats: dict[str, int] = {}

    df["Age"] = pd.to_numeric(df["Age"], errors="coerce")
    bad_age = df["Age"].isna() | (df["Age"] < MIN_VALID_AGE) | (df["Age"] > MAX_VALID_AGE)
    stats["ages_repaired_or_imputed"] = int(bad_age.sum())
    df.loc[bad_age, "Age"] = np.nan

    seg_age_medians = df.groupby("Customer_Segment")["Age"].transform("median")
    df["Age"] = df["Age"].fillna(seg_age_medians).fillna(df["Age"].median()).round(0).astype(int)

    df["Income"] = pd.to_numeric(df["Income"], errors="coerce")
    bad_income = df["Income"].isna() | (df["Income"] <= 0)
    stats["incomes_imputed"] = int(bad_income.sum())
    df.loc[bad_income, "Income"] = np.nan

    seg_income_medians = df.groupby("Customer_Segment")["Income"].transform("median")
    df["Income"] = df["Income"].fillna(seg_income_medians).fillna(df["Income"].median()).round(2)

    df["Customer_Rating"] = pd.to_numeric(df["Customer_Rating"], errors="coerce")
    missing_rating = df["Customer_Rating"].isna()
    stats["ratings_imputed"] = int(missing_rating.sum())

    sat_rating_medians = df.groupby("Satisfaction_Level")["Customer_Rating"].transform("median")
    df["Customer_Rating"] = (
        df["Customer_Rating"]
        .fillna(sat_rating_medians)
        .fillna(df["Customer_Rating"].median())
        .clip(1.0, 5.0)
        .round(1)
    )

    missing_sat = df["Satisfaction_Level"].isna() | (df["Satisfaction_Level"] == "")
    stats["satisfaction_imputed"] = int(missing_sat.sum())
    if missing_sat.any():
        inferred_sat = np.select(
            [
                df.loc[missing_sat, "Customer_Rating"] >= 4.0,
                df.loc[missing_sat, "Customer_Rating"] >= 2.5,
            ],
            ["High", "Medium"],
            default="Low",
        )
        df.loc[missing_sat, "Satisfaction_Level"] = inferred_sat

    return df, stats


def _clean_dates_and_delivery(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Parse mixed date formats and impute missing delivery dates per Delivery_Mode."""
    stats: dict[str, int] = {}
    df["Order_Date"] = parse_mixed_date_series(df["Order_Date"])
    df["Delivery_Date"] = parse_mixed_date_series(df["Delivery_Date"])

    raw_lag = (df["Delivery_Date"] - df["Order_Date"]).dt.days
    invalid_delivery = df["Delivery_Date"].isna() | (raw_lag < 0)
    stats["delivery_dates_imputed"] = int(invalid_delivery.sum())

    valid_lags = raw_lag.where(~invalid_delivery)
    mode_medians = (
        valid_lags.groupby(df["Delivery_Mode"]).median().fillna(valid_lags.median()).round(0)
    )

    if invalid_delivery.any():
        fallback_days = df.loc[invalid_delivery, "Delivery_Mode"].map(mode_medians).astype(int)
        df.loc[invalid_delivery, "Delivery_Date"] = df.loc[
            invalid_delivery, "Order_Date"
        ] + pd.to_timedelta(fallback_days, unit="D")

    df["Delivery_Days"] = (df["Delivery_Date"] - df["Order_Date"]).dt.days.astype(int)
    return df, stats


def _add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create business KPIs and calendar dimensions for analytics and Power BI."""
    df["Gross_Sales"] = (df["Quantity"] * df["Unit_Price"]).round(2)
    df["Discount_Amount"] = (df["Gross_Sales"] - df["Sales"]).clip(lower=0.0).round(2)
    df["Profit_Margin_Pct"] = np.where(
        df["Sales"] > 0, ((df["Profit"] / df["Sales"]) * 100).round(2), 0.0
    )
    df["Is_Returned"] = (df["Returned"] == "Yes").astype(int)

    df["Order_Year"] = df["Order_Date"].dt.year.astype(int)
    df["Order_Quarter"] = "Q" + df["Order_Date"].dt.quarter.astype(str)
    df["Order_Month"] = df["Order_Date"].dt.strftime("%Y-%m")
    df["Order_Month_Name"] = df["Order_Date"].dt.strftime("%b")
    df["Day_of_Week"] = df["Order_Date"].dt.day_name()

    df["Age_Group"] = pd.cut(
        df["Age"],
        bins=[17, 25, 35, 45, 60, 120],
        labels=["18-25", "26-35", "36-45", "46-60", "60+"],
    ).astype(str)

    return df


def build_star_schema(df: pd.DataFrame, out_dir: Path = STAR_SCHEMA_DIR) -> dict[str, int]:
    """Normalize cleaned flat table into 3 dimensions + 1 fact table for Oracle & Power BI."""
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. DIM_LOCATIONS
    dim_locations = (
        df[["Region", "State", "City"]]
        .drop_duplicates()
        .sort_values(["Region", "State", "City"])
        .reset_index(drop=True)
    )
    dim_locations.insert(
        0, "Location_ID", [f"LOC{i:03d}" for i in range(1, len(dim_locations) + 1)]
    )

    # 2. DIM_PRODUCTS
    dim_products = (
        df[["Product", "Product_Category"]]
        .drop_duplicates()
        .sort_values(["Product_Category", "Product"])
        .reset_index(drop=True)
    )
    dim_products.insert(
        0, "Product_ID", [f"PROD{i:03d}" for i in range(1, len(dim_products) + 1)]
    )

    # 3. DIM_CUSTOMERS (canonical profile per Customer_ID)
    def _mode_or_first(s: pd.Series) -> Any:
        m = s.mode()
        return m.iloc[0] if not m.empty else s.iloc[0]

    dim_customers = (
        df.sort_values("Order_Date")
        .groupby("Customer_ID", as_index=False)
        .agg(
            Gender=("Gender", _mode_or_first),
            Age=("Age", "median"),
            Income=("Income", "median"),
            Preferred_Segment=("Customer_Segment", _mode_or_first),
            First_Order_Date=("Order_Date", "min"),
            Last_Order_Date=("Order_Date", "max"),
        )
    )
    dim_customers["Age"] = dim_customers["Age"].round(0).astype(int)
    dim_customers["Income"] = dim_customers["Income"].round(2)
    dim_customers["Age_Group"] = pd.cut(
        dim_customers["Age"],
        bins=[17, 25, 35, 45, 60, 120],
        labels=["18-25", "26-35", "36-45", "46-60", "60+"],
    ).astype(str)
    dim_customers["First_Order_Date"] = dim_customers["First_Order_Date"].dt.strftime("%Y-%m-%d")
    dim_customers["Last_Order_Date"] = dim_customers["Last_Order_Date"].dt.strftime("%Y-%m-%d")

    # 4. FACT_SALES
    fact_df = df.merge(dim_locations, on=["Region", "State", "City"], how="left")
    fact_df = fact_df.merge(dim_products, on=["Product", "Product_Category"], how="left")

    fact_cols = [
        "Transaction_ID",
        "Customer_ID",
        "Product_ID",
        "Location_ID",
        "Order_Date",
        "Delivery_Date",
        "Delivery_Days",
        "Order_Year",
        "Order_Quarter",
        "Order_Month",
        "Customer_Segment",
        "Delivery_Mode",
        "Payment_Method",
        "Quantity",
        "Unit_Price",
        "Discount",
        "Gross_Sales",
        "Discount_Amount",
        "Sales",
        "Cost",
        "Profit",
        "Profit_Margin_Pct",
        "Customer_Rating",
        "Satisfaction_Level",
        "Returned",
        "Is_Returned",
    ]
    fact_sales = fact_df[fact_cols].copy()
    fact_sales["Order_Date"] = fact_sales["Order_Date"].dt.strftime("%Y-%m-%d")
    fact_sales["Delivery_Date"] = fact_sales["Delivery_Date"].dt.strftime("%Y-%m-%d")

    dim_locations.to_csv(out_dir / "dim_locations.csv", index=False)
    dim_products.to_csv(out_dir / "dim_products.csv", index=False)
    dim_customers.to_csv(out_dir / "dim_customers.csv", index=False)
    fact_sales.to_csv(out_dir / "fact_sales.csv", index=False)

    return {
        "dim_locations_rows": len(dim_locations),
        "dim_products_rows": len(dim_products),
        "dim_customers_rows": len(dim_customers),
        "fact_sales_rows": len(fact_sales),
    }


def run_cleaning_pipeline(
    raw_path: Path = RAW_DATA_PATH,
    cleaned_path: Path = CLEANED_DATA_PATH,
    report_path: Path = CLEANING_REPORT_PATH,
    star_dir: Path = STAR_SCHEMA_DIR,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Execute end-to-end pandas cleaning, star-schema export, and audit logging."""
    raw_df = pd.read_csv(raw_path, dtype=str, keep_default_na=True)
    raw_rows = len(raw_df)

    df = raw_df.copy()
    df, cat_stats = _standardize_categories(df)

    # Deduplicate on Transaction_ID after whitespace trimming
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["Transaction_ID"], keep="first").reset_index(drop=True)
    duplicates_removed = before_dedup - len(df)

    df, discounts_repaired = _clean_discounts(df)
    df, demo_stats = _clean_demographics_and_ratings(df)
    df, date_stats = _clean_dates_and_delivery(df)
    df = _add_derived_features(df)
    df = df.sort_values(["Order_Date", "Transaction_ID"]).reset_index(drop=True)

    CLEANED_DIR.mkdir(parents=True, exist_ok=True)
    export_df = df.copy()
    export_df["Order_Date"] = export_df["Order_Date"].dt.strftime("%Y-%m-%d")
    export_df["Delivery_Date"] = export_df["Delivery_Date"].dt.strftime("%Y-%m-%d")
    export_df.to_csv(cleaned_path, index=False)

    star_counts = build_star_schema(df, star_dir)

    report: dict[str, Any] = {
        "raw_rows": raw_rows,
        "cleaned_rows": len(df),
        "duplicates_removed": duplicates_removed,
        "discounts_repaired": discounts_repaired,
        **cat_stats,
        **demo_stats,
        **date_stats,
        "remaining_null_cells": int(export_df.isna().sum().sum()),
        "date_range": {
            "min_order_date": str(export_df["Order_Date"].min()),
            "max_order_date": str(export_df["Order_Date"].max()),
        },
        "summary_kpis": {
            "total_sales": round(float(df["Sales"].sum()), 2),
            "total_profit": round(float(df["Profit"].sum()), 2),
            "total_orders": int(df["Transaction_ID"].nunique()),
            "unique_customers": int(df["Customer_ID"].nunique()),
            "avg_order_value": round(float(df["Sales"].mean()), 2),
            "profit_margin_pct": round(float((df["Profit"].sum() / df["Sales"].sum()) * 100), 2),
            "return_rate_pct": round(float(df["Is_Returned"].mean() * 100), 2),
        },
        "star_schema": star_counts,
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return df, report


if __name__ == "__main__":
    _, audit = run_cleaning_pipeline()
    print(json.dumps(audit, indent=2))
