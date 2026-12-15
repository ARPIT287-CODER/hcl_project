# Project 1: Sales Performance Dashboard (Retail & E-Commerce)

An end-to-end **Sales Performance Analytics & Executive Dashboard** built for **Retail and E-Commerce** data (`retail_customer_sales_dataset.csv`), covering:
- **Python (`pandas`) Data Cleaning & Star-Schema ETL**
- **Oracle SQL** (Star-schema DDL, Joins, `GROUP BY`, and Window Functions: `LAG`, `RANK`, `DENSE_RANK`, `NTILE`, running totals) + a local **SQLite** mirror for instant verification
- **Interactive Python Dashboard (`Streamlit` + `Plotly`)** ready to run directly in **PyCharm**
- **Power BI Desktop Assets** (DAX measures, executive JSON theme, and step-by-step modeling guide)

---

## Project Structure

```text
Sales_Performance_Dashboard/
├── app.py                              # Interactive Streamlit Sales Performance Dashboard
├── requirements.txt                    # Python dependencies
├── data/
│   ├── raw/
│   │   └── retail_customer_sales_dataset.csv
│   ├── cleaned/
│   │   ├── retail_sales_cleaned.csv    # Cleaned 7,000-row dataset
│   │   └── cleaning_report.json        # Automated data quality audit log
│   └── star_schema/                    # Normalized tables for Oracle SQL & Power BI
│       ├── dim_customers.csv
│       ├── dim_locations.csv
│       ├── dim_products.csv
│       └── fact_sales.csv
├── src/
│   ├── config.py                       # Paths, mappings & validation thresholds
│   ├── data_cleaning.py                # Pandas cleaning pipeline & star-schema builder
│   └── sql_analytics.py                # Local SQLite runner mirroring Oracle SQL queries
├── sql/oracle/
│   ├── 01_create_tables.sql            # Oracle DDL + constraints + indexes
│   ├── 02_joins_and_groupby.sql        # Joins & GROUP BY business KPIs
│   └── 03_window_functions.sql         # MoM growth, YTD cumulative, DENSE_RANK, NTILE
├── powerbi/
│   ├── POWERBI_DASHBOARD_GUIDE.md      # Power BI Desktop setup & visual layout guide
│   ├── dax_measures.dax                # KPI cards, YoY/MoM growth & ranking DAX measures
│   └── theme_retail_executive.json     # Power BI executive color theme
└── tests/
    └── test_pipeline.py                # Pytest verification suite
```

---

## Data Cleaning Highlights (`src/data_cleaning.py`)

Raw dataset: **7,084 rows** -> Cleaned dataset: **7,000 unique transactions** (`0` remaining null cells):
1. **Deduplication**: Removed **84** duplicate `Transaction_ID` rows.
2. **Mixed Date Parsing**: Standardized `Order_Date` and `Delivery_Date` across 4 formats (`YYYY-MM-DD`, `DD-Mon-YYYY`, `DD/MM/YYYY`, `MM-DD-YYYY`) and imputed missing delivery dates using median delivery lag per `Delivery_Mode`.
3. **Categorical Normalization**: Fixed casing/typo anomalies in `Region` (`north`, `Nort`, `Sth`, `WEST`, etc.) using canonical `State -> Region` mapping and normalized `Gender` (`M`, `F`, `male`, `FEMALE`, etc.).
4. **Numeric Repair & Imputation**:
   - Repaired missing and out-of-range `Discount` values (`< 0` or `> 1`) via `1 - Sales / (Quantity * Unit_Price)`.
   - Cleaned invalid `Age` outliers (`< 18` or `> 90`) and imputed missing `Age` and `Income` by `Customer_Segment` median.
   - Imputed missing `Customer_Rating` and `Satisfaction_Level` consistently.
5. **Derived KPIs & Star Schema**: Added `Gross_Sales`, `Discount_Amount`, `Profit_Margin_Pct`, `Delivery_Days`, `Order_Year`, `Order_Quarter`, `Order_Month`, `Age_Group`, and `Is_Returned`, and exported `dim_locations`, `dim_products`, `dim_customers`, and `fact_sales`.

---

## Running in PyCharm (Recommended)

1. Open **PyCharm** -> **File -> Open...** and select the `Sales_Performance_Dashboard` folder.
2. PyCharm will detect `.venv` (or create a Python interpreter from `requirements.txt`: `pip install -r requirements.txt`).
3. Use the pre-configured Run Configurations in the top-right dropdown:
   - **01 - Run Data Cleaning Pipeline**: cleans raw data and builds `data/cleaned/` & `data/star_schema/`.
   - **02 - Run SQL Analytics**: loads the star schema into SQLite and runs KPI, join, and window-function queries.
   - **03 - Launch Sales Dashboard**: starts the interactive Streamlit dashboard in your browser.
   - **04 - Run Pytest Suite**: runs automated validation tests.

### Running via Terminal

```bash
# 1. Activate virtual environment (Windows PowerShell)
.venv\Scripts\Activate.ps1

# 2. Run pandas cleaning & star-schema export
python -m src.data_cleaning

# 3. Run local SQL analytics check
python -m src.sql_analytics

# 4. Launch interactive dashboard
streamlit run app.py

# 5. Run automated tests
pytest -v
```
