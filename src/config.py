"""Central configuration for paths, cleaning rules, and domain mappings."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
RAW_DATA_PATH = DATA_DIR / "raw" / "retail_customer_sales_dataset.csv"
CLEANED_DIR = DATA_DIR / "cleaned"
CLEANED_DATA_PATH = CLEANED_DIR / "retail_sales_cleaned.csv"
CLEANING_REPORT_PATH = CLEANED_DIR / "cleaning_report.json"

STAR_SCHEMA_DIR = DATA_DIR / "star_schema"
SQLITE_DB_PATH = DATA_DIR / "retail_sales.db"

REGION_MAP = {
    "north": "North",
    "nort": "North",
    "south": "South",
    "sth": "South",
    "east": "East",
    "west": "West",
}

STATE_TO_REGION = {
    "Andhra Pradesh": "South",
    "Bihar": "East",
    "Delhi": "North",
    "Goa": "West",
    "Gujarat": "West",
    "Haryana": "North",
    "Jharkhand": "East",
    "Karnataka": "South",
    "Kerala": "South",
    "Maharashtra": "West",
    "Odisha": "East",
    "Punjab": "North",
    "Rajasthan": "West",
    "Tamil Nadu": "South",
    "Uttar Pradesh": "North",
    "West Bengal": "East",
}

GENDER_MAP = {
    "m": "Male",
    "male": "Male",
    "f": "Female",
    "female": "Female",
}

MIN_VALID_AGE = 18
MAX_VALID_AGE = 90
MIN_VALID_DISCOUNT = 0.0
MAX_VALID_DISCOUNT = 1.0
