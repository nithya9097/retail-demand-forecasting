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
        self.assertTrue(all(m["validation"]["test_days"] == 28 for m in metrics.values()))
        self.assertTrue(all((g["method"].iloc[0].lower() == "linear regression") == (metrics[p]["validation"]["model_mae"] <= metrics[p]["validation"]["baseline_mae"]) for p, g in forecast.groupby("product_id")))
        self.assertNotIn("SYNTHETIC DEMO DATA", (OUT / "dashboard.html").read_text())
        self.assertIn("EDUCATIONAL DEMO", (OUT/"dashboard.html").read_text())
        pid = next(iter(metrics))
        sales = pd.read_csv(OUT.parent / "data" / "processed" / "clean_sales.csv", parse_dates=["date"])
        series = sales.loc[sales.product_id == pid].set_index("date")["units_sold"].sort_index().astype(float)
        
        validation, validation_rows = evaluate(series.iloc[:-28])
        self.assertEqual(validation, metrics[pid]["validation"])
        self.assertLess(validation_rows.date.max(), series.index[-28])
    def test_validation_edges(self):
        raw = pd.DataFrame({"date": ["2025-01-01"] * 3, "product_id": ["P"] * 3, "product_name": ["Tea"] * 3, "units_sold": [5, float("inf"), float("-inf")]})
        cleaned, quality = clean_sales(raw); self.assertEqual(quality["invalid_rows"], 2); self.assertEqual(len(cleaned), 1)
        self.assertRaisesRegex(ValueError, "Conflicting", clean_sales, pd.concat([raw.iloc[[0]], raw.iloc[[0]].assign(units_sold=6)]))
        self.assertRaisesRegex(ValueError, "Conflicting", clean_sales, pd.concat([raw.iloc[[0]], raw.iloc[[0]].assign(product_name="Coffee")]))
if __name__ == "__main__":
    unittest.main()
