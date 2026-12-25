"""Make a reproducible synthetic daily retail sales dataset."""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw" / "retail_sales.csv"
PRODUCTS = {
    "P001": ("Rice 5 kg", 58, 7),
    "P002": ("Cooking oil 1 L", 43, 5),
    "P003": ("Detergent 1 kg", 34, 4),
    "P004": ("Tea 250 g", 25, 4),
}

def generate():
    rng = np.random.default_rng(2026)
    dates = pd.date_range("2024-01-01", "2025-12-31", freq="D")
    rows = []
    for product_id, (name, average, noise) in PRODUCTS.items():
        for day, date in enumerate(dates):
            weekend = 12 if date.dayofweek in (5, 6) else 0
            seasonal = 5 * np.sin(2 * np.pi * day / 365.25)
            trend = 0.015 * day
            demand = average + weekend + seasonal + trend + rng.normal(0, noise)
            rows.append({"date": date.strftime("%Y-%m-%d"),
                         "product_id": product_id, "product_name": name,
                         "units_sold": max(0, round(demand))})
    # Add intentional issues to demonstrate data cleaning.
    rows.extend(rows[:8])  # duplicates
    rows.append({"date": "not-a-date", "product_id": "P001",
                 "product_name": "Rice 5 kg", "units_sold": 10})
    rows.append({"date": "2025-12-31", "product_id": "P002",
                 "product_name": "Cooking oil 1 L", "units_sold": -5})
    RAW.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(RAW, index=False)
    print(f"Generated {len(rows):,} simulated sales records.")
    return RAW

if __name__ == "__main__":
    generate()
