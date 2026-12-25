import unittest
import json
import sqlite3
from pathlib import Path
import pandas as pd
from etl import clean_sales, DB
from forecast import OUT, evaluate

class TestRetailProject(unittest.TestCase):
    def test_clean_sales(self):
        raw = pd.DataFrame({"date":["2025-01-01","2025-01-01","bad","2025-01-02"],
            "product_id":["P1"]*4,"product_name":["Tea"]*4,"units_sold":[8,8,3,9]})
        cleaned, quality = clean_sales(raw)
        self.assertEqual(len(cleaned), 2)
        self.assertEqual(quality["duplicate_rows"], 1)
        self.assertEqual(quality["invalid_rows"], 1)

    def test_outputs(self):
        forecast = pd.read_csv(OUT / "forecast.csv", parse_dates=["date"])
        self.assertEqual(len(forecast), 28)
        self.assertTrue((forecast.predicted_units >= 0).all())
        self.assertTrue((forecast.groupby("product_id").size() == 7).all())
        self.assertFalse(forecast.duplicated(["product_id","date"]).any())
        with sqlite3.connect(DB) as conn:
            latest = pd.Timestamp(conn.execute("SELECT MAX(date) FROM daily_sales").fetchone()[0])
        self.assertGreater(forecast.date.min(), latest)
        metrics = json.loads((OUT / "metrics.json").read_text())
        self.assertTrue(all(m["test_days"] == 28 for m in metrics.values()))
        self.assertIn("SYNTHETIC DEMO DATA", (OUT/"dashboard.html").read_text())

if __name__ == "__main__":
    unittest.main()
