"""Generate submission-ready combined .xlsx and .pdf output files with GitHub link."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.config import BASE_DIR, CLEANED_DATA_PATH, CLEANING_REPORT_PATH, STAR_SCHEMA_DIR
from src.data_cleaning import run_cleaning_pipeline
from src.sql_analytics import load_star_schema_to_sqlite, run_analytical_queries

GITHUB_REPO_URL = "https://github.com/ARPIT287-CODER/hcl_project.git"
SUBMISSIONS_DIR = BASE_DIR / "submissions"


def _style_worksheet(ws) -> None:
    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    # Sample top 100 rows for fast column auto-sizing on large tables
    for col_idx in range(1, ws.max_column + 1):
        max_len = 0
        for row_idx in range(1, min(ws.max_row, 100) + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 12), 48)
    ws.freeze_panes = "A2"


def export_excel_workbook(
    df: pd.DataFrame,
    report: dict,
    sql_results: dict[str, pd.DataFrame],
    out_path: Path,
) -> Path:
    """Combine KPIs, SQL outputs, cleaning audit, and all CSV datasets into one .xlsx file."""
    out_path.parent.mkdir(parents=True, exist_ok=True)

    kpi_rows = [
        {"Metric": "Project Title", "Value": "Project 1: Retail Sales Performance Dashboard"},
        {"Metric": "GitHub Repository", "Value": GITHUB_REPO_URL},
        {"Metric": "Raw Dataset Rows", "Value": report["raw_rows"]},
        {"Metric": "Cleaned Unique Orders", "Value": report["cleaned_rows"]},
        {"Metric": "Duplicate Rows Removed", "Value": report["duplicates_removed"]},
        {
            "Metric": "Date Range",
            "Value": f"{report['date_range']['min_order_date']} to {report['date_range']['max_order_date']}",
        },
        {"Metric": "Total Net Sales (INR)", "Value": report["summary_kpis"]["total_sales"]},
        {"Metric": "Total Profit (INR)", "Value": report["summary_kpis"]["total_profit"]},
        {"Metric": "Profit Margin (%)", "Value": report["summary_kpis"]["profit_margin_pct"]},
        {"Metric": "Average Order Value (INR)", "Value": report["summary_kpis"]["avg_order_value"]},
        {"Metric": "Unique Customers", "Value": report["summary_kpis"]["unique_customers"]},
        {"Metric": "Return Rate (%)", "Value": report["summary_kpis"]["return_rate_pct"]},
    ]
    kpi_df = pd.DataFrame(kpi_rows)

    category_df = (
        df.groupby("Product_Category", as_index=False)
        .agg(
            Total_Orders=("Transaction_ID", "nunique"),
            Units_Sold=("Quantity", "sum"),
            Total_Sales=("Sales", "sum"),
            Total_Profit=("Profit", "sum"),
            Avg_Rating=("Customer_Rating", "mean"),
            Return_Rate_Pct=("Is_Returned", lambda s: round(s.mean() * 100, 2)),
        )
        .sort_values("Total_Sales", ascending=False)
    )
    category_df["Total_Sales"] = category_df["Total_Sales"].round(2)
    category_df["Total_Profit"] = category_df["Total_Profit"].round(2)
    category_df["Avg_Rating"] = category_df["Avg_Rating"].round(2)
    category_df["Profit_Margin_Pct"] = (
        (category_df["Total_Profit"] / category_df["Total_Sales"]) * 100
    ).round(2)

    audit_df = pd.DataFrame(
        [
            {
                "Cleaning_Step": "Duplicate Transaction_IDs Removed",
                "Records_Affected": report["duplicates_removed"],
            },
            {
                "Cleaning_Step": "Mixed Date Formats Standardized & Delivery Dates Imputed",
                "Records_Affected": report["delivery_dates_imputed"],
            },
            {
                "Cleaning_Step": "Region Labels Standardized (via State Mapping)",
                "Records_Affected": report["regions_standardized"],
            },
            {
                "Cleaning_Step": "Gender Labels Standardized",
                "Records_Affected": report["genders_standardized"],
            },
            {
                "Cleaning_Step": "Invalid/Missing Discounts Repaired",
                "Records_Affected": report["discounts_repaired"],
            },
            {
                "Cleaning_Step": "Age Outliers/Nulls Repaired or Imputed",
                "Records_Affected": report["ages_repaired_or_imputed"],
            },
            {
                "Cleaning_Step": "Missing Income Values Imputed",
                "Records_Affected": report["incomes_imputed"],
            },
            {
                "Cleaning_Step": "Missing Customer Ratings Imputed",
                "Records_Affected": report["ratings_imputed"],
            },
            {
                "Cleaning_Step": "Missing Satisfaction Levels Imputed",
                "Records_Affected": report["satisfaction_imputed"],
            },
        ]
    )

    fact_df = pd.read_csv(STAR_SCHEMA_DIR / "fact_sales.csv")
    dim_loc_df = pd.read_csv(STAR_SCHEMA_DIR / "dim_locations.csv")
    dim_prod_df = pd.read_csv(STAR_SCHEMA_DIR / "dim_products.csv")
    dim_cust_df = pd.read_csv(STAR_SCHEMA_DIR / "dim_customers.csv")

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        sheets = {
            "Executive_KPIs": kpi_df,
            "Regional_Performance": sql_results["regional_performance"],
            "Category_Summary": category_df,
            "Monthly_MoM_YTD": sql_results["monthly_mom_ytd"],
            "Top_Products_By_Region": sql_results["top_products_per_region"],
            "State_Performance": sql_results["state_share_window"],
            "Data_Cleaning_Audit": audit_df,
            "Cleaned_Dataset": df,
            "Fact_Sales": fact_df,
            "Dim_Locations": dim_loc_df,
            "Dim_Products": dim_prod_df,
            "Dim_Customers": dim_cust_df,
        }
        for sheet_name, sheet_df in sheets.items():
            sheet_df.to_excel(writer, sheet_name=sheet_name, index=False)
            _style_worksheet(writer.book[sheet_name])

    return out_path


def _df_to_pdf_table(df: pd.DataFrame, max_rows: int = 20) -> Table:
    sub = df.head(max_rows).copy()
    data = [list(sub.columns)] + sub.astype(str).values.tolist()
    tbl = Table(data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("FONTSIZE", (0, 1), (-1, -1), 7.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tbl


def export_pdf_report(
    df: pd.DataFrame,
    report: dict,
    sql_results: dict[str, pd.DataFrame],
    out_path: Path,
) -> Path:
    """Create a polished PDF summary report including the GitHub repo link, ETL, SQL, and KPIs."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=19,
        textColor=colors.HexColor("#1E3A8A"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "SectionH2",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#334155"),
    )
    code_style = ParagraphStyle(
        "CodeBlock",
        parent=styles["Code"],
        fontSize=7.5,
        leading=10,
        backColor=colors.HexColor("#F1F5F9"),
        borderPadding=6,
    )

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
    )

    kpis = report["summary_kpis"]
    story = [
        Paragraph("Project 1: Retail Sales Performance Dashboard", title_style),
        Paragraph(
            "Domain: Retail & E-Commerce | Tools: Python (Pandas, Plotly, Streamlit), Oracle SQL, Power BI",
            body_style,
        ),
        Paragraph(
            f'<b>GitHub Repository:</b> <link href="{GITHUB_REPO_URL}" color="#1E3A8A">{GITHUB_REPO_URL}</link>',
            body_style,
        ),
        Spacer(1, 10),
        Paragraph("1. Executive KPI Summary", h2_style),
        Paragraph(
            f"Cleaned <b>{report['raw_rows']:,}</b> raw rows into <b>{report['cleaned_rows']:,}</b> unique "
            f"transactions ({report['date_range']['min_order_date']} to {report['date_range']['max_order_date']}) "
            f"with <b>{report['remaining_null_cells']}</b> remaining missing values.",
            body_style,
        ),
        Spacer(1, 6),
    ]

    kpi_table_df = pd.DataFrame(
        [
            ["Total Net Sales", f"INR {kpis['total_sales']:,.2f}", "Total Profit", f"INR {kpis['total_profit']:,.2f}"],
            ["Profit Margin", f"{kpis['profit_margin_pct']}%", "Avg Order Value", f"INR {kpis['avg_order_value']:,.2f}"],
            ["Total Orders", f"{kpis['total_orders']:,}", "Unique Customers", f"{kpis['unique_customers']:,}"],
            ["Return Rate", f"{kpis['return_rate_pct']}%", "Star Schema Rows", f"Fact: {report['star_schema']['fact_sales_rows']:,}"],
        ],
        columns=["KPI", "Value", "KPI ", "Value "],
    )
    story.append(_df_to_pdf_table(kpi_table_df))

    story.append(Paragraph("2. Pandas Data Cleaning Audit", h2_style))
    audit_rows = pd.DataFrame(
        [
            ["Duplicates Removed", report["duplicates_removed"], "Discounts Repaired", report["discounts_repaired"]],
            ["Regions Standardized", report["regions_standardized"], "Genders Standardized", report["genders_standardized"]],
            ["Ages Repaired/Imputed", report["ages_repaired_or_imputed"], "Incomes Imputed", report["incomes_imputed"]],
            ["Ratings Imputed", report["ratings_imputed"], "Delivery Dates Imputed", report["delivery_dates_imputed"]],
        ],
        columns=["Cleaning Action", "Count", "Cleaning Action ", "Count "],
    )
    story.append(_df_to_pdf_table(audit_rows))

    story.append(Paragraph("3. Regional Sales & Profit Performance (SQL JOIN + GROUP BY + RANK)", h2_style))
    story.append(_df_to_pdf_table(sql_results["regional_performance"]))

    story.append(Paragraph("4. Top 3 Products per Region (DENSE_RANK Window Function)", h2_style))
    story.append(_df_to_pdf_table(sql_results["top_products_per_region"], max_rows=12))

    story.append(Paragraph("5. Top 10 States by Revenue & National Share %", h2_style))
    story.append(_df_to_pdf_table(sql_results["state_share_window"], max_rows=10))

    story.append(Paragraph("6. Monthly Revenue, MoM Growth % & YTD Cumulative Sales (First 12 Months)", h2_style))
    story.append(_df_to_pdf_table(sql_results["monthly_mom_ytd"], max_rows=12))

    story.append(Paragraph("7. Key Oracle SQL & Power BI DAX Snippets", h2_style))
    oracle_snippet = (
        "-- Top 3 Products per Region in Oracle SQL\n"
        "SELECT region, region_rank, product_category, product, total_sales\n"
        "FROM (\n"
        "  SELECT l.region, p.product_category, p.product, ROUND(SUM(f.sales),2) AS total_sales,\n"
        "         DENSE_RANK() OVER (PARTITION BY l.region ORDER BY SUM(f.sales) DESC) AS region_rank\n"
        "  FROM fact_sales f\n"
        "  JOIN dim_locations l ON f.location_id = l.location_id\n"
        "  JOIN dim_products p  ON f.product_id  = p.product_id\n"
        "  GROUP BY l.region, p.product_category, p.product\n"
        ") WHERE region_rank <= 3;\n\n"
        "// Power BI DAX Measures\n"
        "Total Sales = SUM(fact_sales[Sales])\n"
        "Profit Margin % = DIVIDE([Total Profit], [Total Sales], 0)\n"
        "Return Rate % = DIVIDE(CALCULATE([Total Orders], fact_sales[Is_Returned] = 1), [Total Orders], 0)"
    )
    story.append(Preformatted(oracle_snippet, code_style))

    doc.build(story)
    return out_path


def generate_all_submissions() -> tuple[Path, Path]:
    if not CLEANED_DATA_PATH.exists() or not CLEANING_REPORT_PATH.exists():
        run_cleaning_pipeline()
    load_star_schema_to_sqlite()

    df = pd.read_csv(CLEANED_DATA_PATH)
    report = json.loads(CLEANING_REPORT_PATH.read_text(encoding="utf-8"))
    sql_results = run_analytical_queries()

    xlsx_path = export_excel_workbook(
        df, report, sql_results, SUBMISSIONS_DIR / "Sales_Performance_Complete_Output.xlsx"
    )
    pdf_path = export_pdf_report(
        df, report, sql_results, SUBMISSIONS_DIR / "Sales_Performance_Dashboard_Report.pdf"
    )
    return xlsx_path, pdf_path


if __name__ == "__main__":
    xlsx_out, pdf_out = generate_all_submissions()
    print("Generated Combined Excel:", xlsx_out)
    print("Generated PDF Report:  ", pdf_out)
