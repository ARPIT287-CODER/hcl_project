# Power BI Desktop Build Guide — Sales Performance Dashboard

This guide explains how to connect the cleaned star-schema tables (or Oracle Database) into **Power BI Desktop** to build the executive report matching the project focus:
> **Power BI KPI cards, trend and regional charts**

## 1. Load Data (Two Options)

### Option A — From Cleaned Star-Schema CSVs (Fastest)
1. Open **Power BI Desktop** -> **Get Data** -> **Text/CSV**.
2. Load all 4 files from `data/star_schema/`:
   - `fact_sales.csv`
   - `dim_locations.csv`
   - `dim_products.csv`
   - `dim_customers.csv`

### Option B — From Oracle Database
1. Run `sql/oracle/01_create_tables.sql` in Oracle SQL Developer / SQL*Plus.
2. Import the 4 star-schema CSVs into the Oracle tables.
3. In Power BI Desktop -> **Get Data** -> **Oracle database**, connect and select `FACT_SALES`, `DIM_LOCATIONS`, `DIM_PRODUCTS`, `DIM_CUSTOMERS`.

## 2. Create Star-Schema Relationships (Model View)
Verify or create these **Many-to-One (`*:1`, Single cross-filter)** relationships:
- `fact_sales[Location_ID]` -> `dim_locations[Location_ID]`
- `fact_sales[Product_ID]` -> `dim_products[Product_ID]`
- `fact_sales[Customer_ID]` -> `dim_customers[Customer_ID]`

Also create a **Calendar** table in Power BI (**Modeling -> New Table**):
```dax
Calendar =
ADDCOLUMNS (
    CALENDAR ( MIN ( fact_sales[Order_Date] ), MAX ( fact_sales[Order_Date] ) ),
    "Year", YEAR ( [Date] ),
    "Quarter", "Q" & QUARTER ( [Date] ),
    "Month Number", MONTH ( [Date] ),
    "Month", FORMAT ( [Date], "MMM YYYY" ),
    "YearMonth", FORMAT ( [Date], "YYYY-MM" )
)
```
Link `fact_sales[Order_Date]` -> `Calendar[Date]` and mark `Calendar` as the Date Table.

## 3. Apply Theme & DAX Measures
1. Go to **View -> Themes -> Browse for themes** and select `powerbi/theme_retail_executive.json`.
2. Create a `_Measures` table (**Enter Data**) and paste the formulas from `powerbi/dax_measures.dax`.

## 4. Recommended Report Layout
- **Header Slicers**: `Calendar[Year]`, `dim_locations[Region]`, `dim_products[Product_Category]`, `fact_sales[Customer_Segment]`
- **Row 1 (KPI Cards)**: `Total Sales`, `Total Profit`, `Profit Margin %`, `Total Orders`, `Average Order Value`, `Return Rate %`
- **Row 2 (Trends & Regional)**:
  - **Line + Clustered Column Chart**: `Calendar[YearMonth]` vs `Total Sales` & `Total Profit`
  - **Filled Map / Clustered Bar Chart**: `dim_locations[Region]` & `dim_locations[State]` vs `Total Sales` & `Regional Sales Share %`
- **Row 3 (Category, Segment & Top Products)**:
  - **Donut / Treemap**: `dim_products[Product_Category]` vs `Total Sales`
  - **Clustered Bar**: Top 10 `dim_products[Product]` by `Total Sales`
  - **Matrix / Table**: `Region`, `Product_Category`, `Total Orders`, `Total Sales`, `Profit Margin %`, `Return Rate %`
