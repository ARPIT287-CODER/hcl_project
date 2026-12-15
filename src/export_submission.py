"""Generate a single all-in-one PDF report (with charts, tables, SQL, DAX, and GitHub link)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.config import BASE_DIR, CLEANED_DATA_PATH, CLEANING_REPORT_PATH
from src.data_cleaning import run_cleaning_pipeline
from src.sql_analytics import load_star_schema_to_sqlite, run_analytical_queries

GITHUB_REPO_URL = "https://github.com/ARPIT287-CODER/hcl_project.git"
SUBMISSIONS_DIR = BASE_DIR / "submissions"
ORACLE_SQL_DIR = BASE_DIR / "sql" / "oracle"
DAX_PATH = BASE_DIR / "powerbi" / "dax_measures.dax"


def _df_to_pdf_table(df: pd.DataFrame, max_rows: int = 30, font_size: float = 7.5) -> Table:
    sub = df.head(max_rows).copy()
    data = [list(sub.columns)] + sub.astype(str).values.tolist()
    tbl = Table(data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), font_size + 0.5),
                ("FONTSIZE", (0, 1), (-1, -1), font_size),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    return tbl


def _build_bar_chart_drawing(
    title: str,
    labels: list[str],
    series_a: list[float],
    series_b: list[float],
    width: float = 470,
    height: float = 185,
) -> Drawing:
    drawing = Drawing(width, height)
    drawing.add(String(10, height - 14, title, fontName="Helvetica-Bold", fontSize=10, fillColor=colors.HexColor("#0F172A")))

    chart = VerticalBarChart()
    chart.x = 55
    chart.y = 30
    chart.width = width - 75
    chart.height = height - 60
    chart.data = [series_a, series_b]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontSize = 7.5
    chart.valueAxis.labels.fontSize = 7.5
    chart.valueAxis.valueMin = 0
    chart.bars[0].fillColor = colors.HexColor("#1E3A8A")
    chart.bars[1].fillColor = colors.HexColor("#0D9488")
    chart.barSpacing = 2
    chart.groupSpacing = 10
    drawing.add(chart)

    # Simple legend
    drawing.add(String(width - 175, height - 14, "■ Sales (L)   ■ Profit (L)", fontName="Helvetica-Bold", fontSize=8, fillColor=colors.HexColor("#1E3A8A")))
    return drawing


def _build_monthly_line_drawing(monthly_df: pd.DataFrame, width: float = 470, height: float = 175) -> Drawing:
    drawing = Drawing(width, height)
    drawing.add(String(10, height - 14, "Monthly Revenue Trend (INR Lakhs, 2023-2024)", fontName="Helvetica-Bold", fontSize=10, fillColor=colors.HexColor("#0F172A")))

    sales_lakhs = [round(float(v) / 1e5, 2) for v in monthly_df["monthly_sales"].tolist()]
    profit_lakhs = [round(float(v) / 1e5, 2) for v in monthly_df["monthly_profit"].tolist()]
    pts_sales = [(i + 1, val) for i, val in enumerate(sales_lakhs)]
    pts_profit = [(i + 1, val) for i, val in enumerate(profit_lakhs)]

    lp = LinePlot()
    lp.x = 50
    lp.y = 28
    lp.width = width - 70
    lp.height = height - 55
    lp.data = [pts_sales, pts_profit]
    lp.lines[0].strokeColor = colors.HexColor("#1E3A8A")
    lp.lines[0].strokeWidth = 2
    lp.lines[1].strokeColor = colors.HexColor("#0D9488")
    lp.lines[1].strokeWidth = 2
    lp.xValueAxis.valueMin = 1
    lp.xValueAxis.valueMax = len(sales_lakhs)
    lp.xValueAxis.labels.fontSize = 7
    lp.yValueAxis.valueMin = 0
    lp.yValueAxis.labels.fontSize = 7
    drawing.add(lp)
    drawing.add(String(width - 175, height - 14, "— Sales (L)   — Profit (L)", fontName="Helvetica-Bold", fontSize=8, fillColor=colors.HexColor("#0D9488")))
    return drawing


def export_combined_pdf(out_path: Path) -> Path:
    """Build one complete all-in-one PDF containing KPIs, charts, audit, SQL, DAX, and data."""
    if not CLEANED_DATA_PATH.exists() or not CLEANING_REPORT_PATH.exists():
        run_cleaning_pipeline()
    load_star_schema_to_sqlite()

    df = pd.read_csv(CLEANED_DATA_PATH)
    report = json.loads(CLEANING_REPORT_PATH.read_text(encoding="utf-8"))
    sql_results = run_analytical_queries()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=20,
        textColor=colors.HexColor("#1E3A8A"),
        spaceAfter=4,
    )
    h2_style = ParagraphStyle(
        "SectionH2",
        parent=styles["Heading2"],
        fontSize=12.5,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=12,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=9.2,
        leading=13.5,
        textColor=colors.HexColor("#334155"),
    )
    code_style = ParagraphStyle(
        "CodeBlock",
        parent=styles["Code"],
        fontSize=6.8,
        leading=9.2,
        backColor=colors.HexColor("#F1F5F9"),
        borderPadding=5,
    )

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )

    kpis = report["summary_kpis"]
    story = [
        Paragraph("Project 1: Retail Sales Performance Dashboard", title_style),
        Paragraph(
            "<b>Complete Combined Project Report</b> | Domain: Retail &amp; E-Commerce | "
            "Stack: Python (Pandas, Plotly, Streamlit), Oracle SQL, Power BI, Pytest",
            body_style,
        ),
        Spacer(1, 4),
        Paragraph(
            f'<b>GitHub Repository:</b> <link href="{GITHUB_REPO_URL}" color="#1E3A8A"><u>{GITHUB_REPO_URL}</u></link>',
            body_style,
        ),
        Spacer(1, 8),
        Paragraph("1. Executive KPI Summary", h2_style),
        Paragraph(
            f"Processed <b>{report['raw_rows']:,}</b> raw retail transactions into <b>{report['cleaned_rows']:,}</b> "
            f"clean unique orders ({report['date_range']['min_order_date']} to {report['date_range']['max_order_date']}) "
            f"with <b>{report['remaining_null_cells']}</b> missing cells and a normalized 4-table star schema.",
            body_style,
        ),
        Spacer(1, 5),
    ]

    kpi_table_df = pd.DataFrame(
        [
            ["Total Net Sales", f"INR {kpis['total_sales']:,.2f}", "Total Profit", f"INR {kpis['total_profit']:,.2f}"],
            ["Profit Margin %", f"{kpis['profit_margin_pct']}%", "Average Order Value", f"INR {kpis['avg_order_value']:,.2f}"],
            ["Total Orders", f"{kpis['total_orders']:,}", "Unique Customers", f"{kpis['unique_customers']:,}"],
            ["Return Rate %", f"{kpis['return_rate_pct']}%", "Total Units Sold", f"{int(df['Quantity'].sum()):,}"],
        ],
        columns=["KPI Metric", "Value", "KPI Metric ", "Value "],
    )
    story.append(_df_to_pdf_table(kpi_table_df))

    story.append(Paragraph("2. Pandas Data Cleaning & Star-Schema ETL Audit", h2_style))
    audit_rows = pd.DataFrame(
        [
            ["Duplicate Transaction_IDs Removed", report["duplicates_removed"], "Invalid/Missing Discounts Repaired", report["discounts_repaired"]],
            ["Region Typos/Casing Standardized", report["regions_standardized"], "Gender Labels Standardized", report["genders_standardized"]],
            ["Age Outliers/Nulls Repaired", report["ages_repaired_or_imputed"], "Missing Incomes Imputed", report["incomes_imputed"]],
            ["Missing Ratings Imputed", report["ratings_imputed"], "Mixed/Missing Delivery Dates Fixed", report["delivery_dates_imputed"]],
            ["DIM_LOCATIONS Rows", report["star_schema"]["dim_locations_rows"], "DIM_PRODUCTS Rows", report["star_schema"]["dim_products_rows"]],
            ["DIM_CUSTOMERS Rows", report["star_schema"]["dim_customers_rows"], "FACT_SALES Rows", report["star_schema"]["fact_sales_rows"]],
        ],
        columns=["ETL / Audit Step", "Count", "ETL / Audit Step ", "Count "],
    )
    story.append(_df_to_pdf_table(audit_rows))

    # Charts
    story.append(Paragraph("3. Executive Visual Performance Charts", h2_style))
    reg_df = sql_results["regional_performance"]
    story.append(
        _build_bar_chart_drawing(
            "Regional Sales vs Profit (INR Lakhs)",
            reg_df["Region"].tolist(),
            [round(v / 1e5, 1) for v in reg_df["total_sales"]],
            [round(v / 1e5, 1) for v in reg_df["total_profit"]],
        )
    )
    story.append(Spacer(1, 6))

    cat_df = (
        df.groupby("Product_Category", as_index=False)
        .agg(
            Orders=("Transaction_ID", "nunique"),
            Units=("Quantity", "sum"),
            Sales=("Sales", "sum"),
            Profit=("Profit", "sum"),
            Return_Rate=("Is_Returned", lambda s: round(s.mean() * 100, 2)),
        )
        .sort_values("Sales", ascending=False)
    )
    cat_df["Sales"] = cat_df["Sales"].round(2)
    cat_df["Profit"] = cat_df["Profit"].round(2)
    cat_df["Margin_Pct"] = ((cat_df["Profit"] / cat_df["Sales"]) * 100).round(2)

    story.append(
        _build_bar_chart_drawing(
            "Product Category Sales vs Profit (INR Lakhs)",
            cat_df["Product_Category"].tolist(),
            [round(v / 1e5, 1) for v in cat_df["Sales"]],
            [round(v / 1e5, 1) for v in cat_df["Profit"]],
        )
    )
    story.append(Spacer(1, 6))
    story.append(_build_monthly_line_drawing(sql_results["monthly_mom_ytd"]))

    story.append(PageBreak())
    story.append(Paragraph("4. Regional & Category Analytical Breakdown", h2_style))
    story.append(_df_to_pdf_table(reg_df))
    story.append(Spacer(1, 8))
    story.append(_df_to_pdf_table(cat_df))

    story.append(Paragraph("5. Top 3 Products per Region (DENSE_RANK Window Function)", h2_style))
    story.append(_df_to_pdf_table(sql_results["top_products_per_region"], max_rows=12))

    story.append(Paragraph("6. All 16 States Performance & National Revenue Share %", h2_style))
    story.append(_df_to_pdf_table(sql_results["state_share_window"], max_rows=20))

    story.append(PageBreak())
    story.append(Paragraph("7. Monthly Revenue, MoM Growth % & YTD Cumulative Sales (All 24 Months)", h2_style))
    story.append(_df_to_pdf_table(sql_results["monthly_mom_ytd"], max_rows=24))

    pay_df = (
        df.groupby(["Customer_Segment", "Payment_Method"], as_index=False)
        .agg(
            Orders=("Transaction_ID", "nunique"),
            Sales=("Sales", "sum"),
            Profit=("Profit", "sum"),
            Return_Rate_Pct=("Is_Returned", lambda s: round(s.mean() * 100, 2)),
        )
        .sort_values(["Customer_Segment", "Sales"], ascending=[True, False])
    )
    pay_df["Sales"] = pay_df["Sales"].round(2)
    pay_df["Profit"] = pay_df["Profit"].round(2)
    story.append(Paragraph("8. Customer Segment & Payment Method Breakdown", h2_style))
    story.append(_df_to_pdf_table(pay_df, max_rows=20))

    story.append(PageBreak())
    story.append(Paragraph("9. Oracle SQL Scripts (Star Schema DDL, Joins, GROUP BY & Window Functions)", h2_style))
    for sql_file in sorted(ORACLE_SQL_DIR.glob("*.sql")):
        story.append(Paragraph(f"<b>{sql_file.name}</b>", body_style))
        story.append(Preformatted(sql_file.read_text(encoding="utf-8"), code_style))
        story.append(Spacer(1, 6))

    story.append(PageBreak())
    story.append(Paragraph("10. Power BI DAX Measures", h2_style))
    story.append(Preformatted(DAX_PATH.read_text(encoding="utf-8"), code_style))

    story.append(Paragraph("11. Cleaned Dataset Sample (Top 25 Rows of 7,000)", h2_style))
    sample_cols = [
        "Transaction_ID",
        "Order_Date",
        "Region",
        "State",
        "Customer_Segment",
        "Product_Category",
        "Product",
        "Quantity",
        "Sales",
        "Profit",
        "Returned",
    ]
    story.append(_df_to_pdf_table(df[sample_cols], max_rows=25, font_size=6.5))

    doc.build(story)
    return out_path


if __name__ == "__main__":
    pdf_out = export_combined_pdf(SUBMISSIONS_DIR / "Sales_Performance_Dashboard_Complete_Report.pdf")
    print("Generated Combined PDF:", pdf_out)
