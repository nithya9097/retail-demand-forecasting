"""Extract CSV, validate/clean data, load it into SQLite and CSV."""
import json
import sqlite3
from pathlib import Path
import pandas as pd
import numpy as np
ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw" / "retail_sales.csv"
PROCESSED = ROOT / "data" / "processed" / "clean_sales.csv"
DB = ROOT / "data" / "processed" / "retail.db"
QUALITY = ROOT / "outputs" / "data_quality.json"

def clean_sales(raw):
    df = raw.copy()
    initial = len(df)
    required = ["date", "product_id", "product_name", "units_sold"]
    if not set(required).issubset(df.columns):
        raise ValueError("Input CSV is missing required columns.")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["units_sold"] = pd.to_numeric(df["units_sold"], errors="coerce")
    df["product_id"] = df["product_id"].astype("string").str.strip()
    df["product_name"] = df["product_name"].astype("string").str.strip()
    valid = df[required].notna().all(axis=1) & np.isfinite(df["units_sold"]) & (df["units_sold"] >= 0)
    valid &= df["product_id"].ne("").fillna(False) & df["product_name"].ne("").fillna(False)
    df = df.loc[valid, required].copy()
    invalid_rows = initial - len(df)
    # The dataset has one daily total per product, not individual transactions.
    before = len(df)
    df = df.drop_duplicates(subset=required)
    duplicate_rows = before - len(df)
    if df.duplicated(subset=["date", "product_id"]).any():
        raise ValueError("Conflicting rows for a product and date.")
    df = df.sort_values(["product_id", "date"]).reset_index(drop=True)
    if df.empty:
        raise ValueError("No valid records remain.")
    for product, group in df.groupby("product_id"):
        expected = pd.date_range(group.date.min(), group.date.max(), freq="D")
        if len(group) != len(expected):
            raise ValueError(f"Missing daily observations for {product}. Investigate them first.")
    quality = {"raw_rows": initial, "invalid_rows": invalid_rows,
               "duplicate_rows": duplicate_rows, "clean_rows": len(df),
               "products": df["product_id"].nunique()}
    return df, quality

def run_etl():
    raw = pd.read_csv(RAW)
    clean, quality = clean_sales(raw)
    PROCESSED.parent.mkdir(parents=True, exist_ok=True)
    QUALITY.parent.mkdir(parents=True, exist_ok=True)
    clean["date"] = clean["date"].dt.strftime("%Y-%m-%d")
    clean.to_csv(PROCESSED, index=False)
    with sqlite3.connect(DB) as conn:
        # Replace the table on each run so the same batch is never doubled.
        clean.to_sql("daily_sales", conn, if_exists="replace", index=False)
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_sales ON daily_sales(product_id, date)")
    QUALITY.write_text(json.dumps(quality, indent=2))
    print("ETL complete:", quality)
    return clean

if __name__ == "__main__":
    run_etl()
