"""Interactive Retail Sales Performance Dashboard (Streamlit + Plotly).

Run from PyCharm or terminal:
    streamlit run app.py
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.config import (
    CLEANED_DATA_PATH,
    CLEANING_REPORT_PATH,
    RAW_DATA_PATH,
    SQLITE_DB_PATH,
    STAR_SCHEMA_DIR,
)
from src.data_cleaning import run_cleaning_pipeline
from src.sql_analytics import load_star_schema_to_sqlite, run_analytical_queries

st.set_page_config(
    page_title="Sales Performance Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

PALETTE = ["#1E3A8A", "#0D9488", "#F59E0B", "#E11D48", "#6366F1", "#10B981"]

st.markdown(
    """
    <style>
        .main {background-color: #F8FAFC;}
        .kpi-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 16px 18px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        }
        .kpi-label {
            font-size: 0.80rem;
            font-weight: 600;
            color: #64748B;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-bottom: 6px;
        }
        .kpi-value {
            font-size: 1.55rem;
            font-weight: 700;
            color: #0F172A;
            line-height: 1.2;
        }
        .kpi-sub {
            font-size: 0.78rem;
            color: #0D9488;
            font-weight: 600;
            margin-top: 6px;
        }
        .kpi-sub-warn {
            font-size: 0.78rem;
            color: #E11D48;
            font-weight: 600;
            margin-top: 6px;
        }
        div[data-testid="stTabs"] button {
            font-weight: 600;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def format_inr(value: float) -> str:
    """Format currency cleanly in Indian Rupee notation (Cr / L / K)."""
    abs_val = abs(value)
    if abs_val >= 1e7:
        return f"₹{value / 1e7:,.2f} Cr"
    if abs_val >= 1e5:
        return f"₹{value / 1e5:,.2f} L"
    return f"₹{value:,.0f}"


def ensure_pipeline_ready(force: bool = False) -> tuple[pd.DataFrame, dict]:
    """Run ETL if cleaned artifacts are missing or refresh is requested."""
    needs_run = (
        force
        or not CLEANED_DATA_PATH.exists()
        or not CLEANING_REPORT_PATH.exists()
        or not (STAR_SCHEMA_DIR / "fact_sales.csv").exists()
        or not SQLITE_DB_PATH.exists()
    )
    if needs_run:
        if not RAW_DATA_PATH.exists():
            st.error(f"Raw dataset not found at: {RAW_DATA_PATH}")
            st.stop()
        _, report = run_cleaning_pipeline()
        load_star_schema_to_sqlite()
    else:
        report = json.loads(CLEANING_REPORT_PATH.read_text(encoding="utf-8"))

    df = pd.read_csv(CLEANED_DATA_PATH, parse_dates=["Order_Date", "Delivery_Date"])
    return df, report


@st.cache_data(show_spinner=False)
def load_dashboard_data() -> tuple[pd.DataFrame, dict, dict[str, pd.DataFrame]]:
    df, report = ensure_pipeline_ready(force=False)
    sql_results = run_analytical_queries()
    return df, report, sql_results


def render_kpi_card(col, label: str, value: str, subtitle: str, warn: bool = False) -> None:
    sub_class = "kpi-sub-warn" if warn else "kpi-sub"
    col.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="{sub_class}">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def build_excel_export(filtered_df: pd.DataFrame) -> bytes:
    """Generate an executive multi-sheet Excel workbook in memory."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        regional = (
            filtered_df.groupby("Region", as_index=False)
            .agg(
                Orders=("Transaction_ID", "nunique"),
                Sales=("Sales", "sum"),
                Profit=("Profit", "sum"),
                Return_Rate_Pct=("Is_Returned", lambda s: round(s.mean() * 100, 2)),
            )
            .sort_values("Sales", ascending=False)
        )
        regional.to_excel(writer, sheet_name="Regional_Summary", index=False)

        category = (
            filtered_df.groupby("Product_Category", as_index=False)
            .agg(
                Orders=("Transaction_ID", "nunique"),
                Units=("Quantity", "sum"),
                Sales=("Sales", "sum"),
                Profit=("Profit", "sum"),
            )
            .sort_values("Sales", ascending=False)
        )
        category.to_excel(writer, sheet_name="Category_Summary", index=False)
        filtered_df.head(2000).to_excel(writer, sheet_name="Transactions_Sample", index=False)
    return buf.getvalue()


def main() -> None:
    df, report, sql_results = load_dashboard_data()

    # --- Sidebar Filters ---
    with st.sidebar:
        st.title("🎛️ Dashboard Filters")
        if st.button("🔄 Re-run ETL Pipeline", use_container_width=True):
            st.cache_data.clear()
            ensure_pipeline_ready(force=True)
            st.rerun()

        years = sorted(df["Order_Year"].unique().tolist())
        selected_years = st.multiselect("Order Year", years, default=years)

        min_date = df["Order_Date"].min().date()
        max_date = df["Order_Date"].max().date()
        date_range = st.date_input(
            "Order Date Range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
        )

        regions = sorted(df["Region"].unique().tolist())
        selected_regions = st.multiselect("Region", regions, default=regions)

        categories = sorted(df["Product_Category"].unique().tolist())
        selected_categories = st.multiselect("Product Category", categories, default=categories)

        segments = sorted(df["Customer_Segment"].unique().tolist())
        selected_segments = st.multiselect("Customer Segment", segments, default=segments)

        payments = sorted(df["Payment_Method"].unique().tolist())
        selected_payments = st.multiselect("Payment Method", payments, default=payments)

    start_date, end_date = (
        date_range if isinstance(date_range, tuple) and len(date_range) == 2 else (min_date, max_date)
    )

    filtered = df[
        df["Order_Year"].isin(selected_years)
        & (df["Order_Date"].dt.date >= start_date)
        & (df["Order_Date"].dt.date <= end_date)
        & df["Region"].isin(selected_regions)
        & df["Product_Category"].isin(selected_categories)
        & df["Customer_Segment"].isin(selected_segments)
        & df["Payment_Method"].isin(selected_payments)
    ].copy()

    # --- Header ---
    st.title("📊 Retail Sales Performance Dashboard")
    st.caption(
        "End-to-End Analytics • Pandas ETL Cleaning • Oracle Star-Schema SQL • Interactive Executive KPIs"
    )

    if filtered.empty:
        st.warning("No transactions match the selected filters. Adjust sidebar slicers.")
        st.stop()

    # --- Row 1: Executive KPI Cards ---
    total_sales = float(filtered["Sales"].sum())
    total_profit = float(filtered["Profit"].sum())
    total_orders = int(filtered["Transaction_ID"].nunique())
    unique_customers = int(filtered["Customer_ID"].nunique())
    total_units = int(filtered["Quantity"].sum())
    aov = total_sales / total_orders if total_orders else 0.0
    margin_pct = (total_profit / total_sales * 100) if total_sales else 0.0
    return_rate = float(filtered["Is_Returned"].mean() * 100)
    returned_orders = int(filtered["Is_Returned"].sum())
    avg_rating = float(filtered["Customer_Rating"].mean())
    avg_delivery = float(filtered["Delivery_Days"].mean())

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    render_kpi_card(k1, "Total Revenue", format_inr(total_sales), f"₹{total_sales:,.0f} net sales")
    render_kpi_card(k2, "Total Profit", format_inr(total_profit), f"{margin_pct:.2f}% profit margin")
    render_kpi_card(k3, "Total Orders", f"{total_orders:,}", f"{total_units:,} units sold")
    render_kpi_card(k4, "Avg Order Value", f"₹{aov:,.0f}", f"{unique_customers:,} unique customers")
    render_kpi_card(
        k5,
        "Return Rate",
        f"{return_rate:.2f}%",
        f"{returned_orders:,} returned orders",
        warn=return_rate > 12.0,
    )
    render_kpi_card(
        k6,
        "Customer Rating",
        f"{avg_rating:.2f} / 5.0",
        f"Avg delivery: {avg_delivery:.1f} days",
    )

    st.markdown("---")

    # --- Tabs ---
    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "📈 Trends & Regional Performance",
            "🛍️ Products, Segments & Operations",
            "🗄️ SQL Analytics & Data Quality",
            "📄 Data Explorer & Export",
        ]
    )

    with tab1:
        monthly = (
            filtered.groupby("Order_Month", as_index=False)
            .agg(
                Sales=("Sales", "sum"),
                Profit=("Profit", "sum"),
                Orders=("Transaction_ID", "nunique"),
            )
            .sort_values("Order_Month")
        )
        monthly["Rolling_3M_Sales"] = monthly["Sales"].rolling(3, min_periods=1).mean()

        col_trend, col_reg_share = st.columns([2, 1])

        with col_trend:
            fig_trend = go.Figure()
            fig_trend.add_trace(
                go.Bar(
                    x=monthly["Order_Month"],
                    y=monthly["Sales"],
                    name="Monthly Revenue",
                    marker_color="#1E3A8A",
                    opacity=0.85,
                )
            )
            fig_trend.add_trace(
                go.Scatter(
                    x=monthly["Order_Month"],
                    y=monthly["Profit"],
                    name="Monthly Profit",
                    mode="lines+markers",
                    line=dict(color="#0D9488", width=3),
                )
            )
            fig_trend.add_trace(
                go.Scatter(
                    x=monthly["Order_Month"],
                    y=monthly["Rolling_3M_Sales"],
                    name="3M Rolling Avg Revenue",
                    mode="lines",
                    line=dict(color="#F59E0B", width=2, dash="dash"),
                )
            )
            fig_trend.update_layout(
                title="Monthly Revenue, Profit & 3-Month Rolling Trend",
                xaxis_title="Order Month",
                yaxis_title="Amount (₹)",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                height=410,
                template="plotly_white",
            )
            st.plotly_chart(fig_trend, use_container_width=True)

        with col_reg_share:
            reg_df = (
                filtered.groupby("Region", as_index=False)
                .agg(Sales=("Sales", "sum"), Profit=("Profit", "sum"), Orders=("Transaction_ID", "nunique"))
                .sort_values("Sales", ascending=False)
            )
            fig_donut = px.pie(
                reg_df,
                names="Region",
                values="Sales",
                hole=0.52,
                color_discrete_sequence=PALETTE,
                title="Revenue Share by Region",
            )
            fig_donut.update_traces(textposition="inside", textinfo="percent+label")
            fig_donut.update_layout(height=410, template="plotly_white", showlegend=False)
            st.plotly_chart(fig_donut, use_container_width=True)

        col_reg_bar, col_state = st.columns(2)

        with col_reg_bar:
            reg_melt = reg_df.melt(
                id_vars="Region", value_vars=["Sales", "Profit"], var_name="Metric", value_name="Amount"
            )
            fig_reg = px.bar(
                reg_melt,
                x="Region",
                y="Amount",
                color="Metric",
                barmode="group",
                color_discrete_map={"Sales": "#1E3A8A", "Profit": "#0D9488"},
                title="Regional Revenue vs Profit Comparison",
            )
            fig_reg.update_layout(height=380, template="plotly_white", yaxis_title="Amount (₹)")
            st.plotly_chart(fig_reg, use_container_width=True)

        with col_state:
            state_df = (
                filtered.groupby(["State", "Region"], as_index=False)
                .agg(Sales=("Sales", "sum"), Profit=("Profit", "sum"))
                .sort_values("Sales", ascending=False)
                .head(10)
            )
            state_df["Margin_Pct"] = (state_df["Profit"] / state_df["Sales"] * 100).round(1)
            fig_state = px.bar(
                state_df.sort_values("Sales", ascending=True),
                x="Sales",
                y="State",
                color="Region",
                orientation="h",
                text=state_df.sort_values("Sales", ascending=True)["Margin_Pct"].map(lambda m: f"{m}% margin"),
                color_discrete_sequence=PALETTE,
                title="Top 10 States by Total Revenue",
            )
            fig_state.update_layout(height=380, template="plotly_white", xaxis_title="Sales (₹)")
            st.plotly_chart(fig_state, use_container_width=True)

    with tab2:
        c1, c2 = st.columns(2)

        with c1:
            cat_df = (
                filtered.groupby("Product_Category", as_index=False)
                .agg(
                    Sales=("Sales", "sum"),
                    Profit=("Profit", "sum"),
                    Orders=("Transaction_ID", "nunique"),
                )
                .sort_values("Sales", ascending=False)
            )
            cat_df["Margin_Pct"] = (cat_df["Profit"] / cat_df["Sales"] * 100).round(2)
            fig_cat = px.bar(
                cat_df,
                x="Product_Category",
                y="Sales",
                color="Margin_Pct",
                color_continuous_scale="Tealgrn",
                text=cat_df["Sales"].map(format_inr),
                title="Category Revenue & Profit Margin %",
            )
            fig_cat.update_traces(textposition="outside")
            fig_cat.update_layout(height=390, template="plotly_white", yaxis_title="Sales (₹)")
            st.plotly_chart(fig_cat, use_container_width=True)

        with c2:
            prod_df = (
                filtered.groupby(["Product", "Product_Category"], as_index=False)
                .agg(Sales=("Sales", "sum"), Profit=("Profit", "sum"))
                .sort_values("Sales", ascending=False)
                .head(10)
            )
            fig_prod = px.bar(
                prod_df.sort_values("Sales", ascending=True),
                x="Sales",
                y="Product",
                color="Product_Category",
                orientation="h",
                color_discrete_sequence=PALETTE,
                title="Top 10 Products by Revenue",
            )
            fig_prod.update_layout(height=390, template="plotly_white", xaxis_title="Sales (₹)")
            st.plotly_chart(fig_prod, use_container_width=True)

        c3, c4 = st.columns(2)
        with c3:
            seg_age = (
                filtered.groupby(["Customer_Segment", "Age_Group"], as_index=False)
                .agg(Sales=("Sales", "sum"), Orders=("Transaction_ID", "nunique"))
            )
            fig_seg = px.bar(
                seg_age,
                x="Age_Group",
                y="Sales",
                color="Customer_Segment",
                barmode="group",
                color_discrete_sequence=PALETTE,
                title="Revenue by Customer Segment & Age Group",
            )
            fig_seg.update_layout(height=370, template="plotly_white", yaxis_title="Sales (₹)")
            st.plotly_chart(fig_seg, use_container_width=True)

        with c4:
            pay_df = (
                filtered.groupby("Payment_Method", as_index=False)
                .agg(
                    Orders=("Transaction_ID", "nunique"),
                    Sales=("Sales", "sum"),
                    Return_Rate=("Is_Returned", lambda s: round(s.mean() * 100, 2)),
                )
                .sort_values("Sales", ascending=False)
            )
            fig_pay = px.bar(
                pay_df,
                x="Payment_Method",
                y="Sales",
                color="Return_Rate",
                color_continuous_scale="RdYlBu_r",
                text=pay_df["Orders"].map(lambda o: f"{o:,} orders"),
                title="Payment Method Revenue & Return Rate %",
            )
            fig_pay.update_traces(textposition="outside")
            fig_pay.update_layout(height=370, template="plotly_white", yaxis_title="Sales (₹)")
            st.plotly_chart(fig_pay, use_container_width=True)

    with tab3:
        st.subheader("Pandas Data Cleaning & Quality Audit")
        q1, q2, q3, q4, q5 = st.columns(5)
        q1.metric("Raw Rows", f"{report['raw_rows']:,}")
        q2.metric("Cleaned Unique Orders", f"{report['cleaned_rows']:,}")
        q3.metric("Duplicates Removed", f"{report['duplicates_removed']:,}")
        q4.metric("Discounts Repaired", f"{report['discounts_repaired']:,}")
        q5.metric("Remaining Null Cells", f"{report['remaining_null_cells']:,}")

        with st.expander("View Complete Cleaning Audit JSON"):
            st.json(report)

        st.subheader("SQL Star-Schema Analytics (Oracle Equivalent via SQLite)")
        sql_choice = st.selectbox(
            "Select Analytical Query Output",
            options=[
                ("regional_performance", "Regional Sales & Profit Ranking (JOIN + GROUP BY + RANK)"),
                ("monthly_mom_ytd", "Monthly MoM Growth % & YTD Cumulative Sales (LAG + SUM OVER)"),
                ("top_products_per_region", "Top 3 Products per Region (DENSE_RANK PARTITION BY)"),
                ("state_share_window", "State National Revenue Share % (SUM OVER)"),
            ],
            format_func=lambda x: x[1],
        )
        st.dataframe(sql_results[sql_choice[0]], use_container_width=True, hide_index=True)

    with tab4:
        st.subheader("Filtered Sales Transactions")
        d1, d2 = st.columns(2)
        d1.download_button(
            "⬇️ Download Filtered CSV",
            data=filtered.to_csv(index=False).encode("utf-8"),
            file_name="filtered_retail_sales.csv",
            mime="text/csv",
            use_container_width=True,
        )
        d2.download_button(
            "⬇️ Download Executive Excel Report (.xlsx)",
            data=build_excel_export(filtered),
            file_name="sales_performance_executive_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
        st.dataframe(filtered.head(500), use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
