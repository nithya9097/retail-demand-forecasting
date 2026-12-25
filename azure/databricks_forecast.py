# Databricks notebook source
# Small-data forecasting on the driver; use DBR ML with pandas and scikit-learn.
import math
import sys
import pandas as pd

for name in ("delta_base", "repo_root"):
    dbutils.widgets.text(name, "")
base = dbutils.widgets.get("delta_base").strip().rstrip("/")
repo_root = dbutils.widgets.get("repo_root").strip()
if not base or not repo_root:
    raise ValueError("Provide delta_base and the workspace files repo_root")
sys.path.insert(0, repo_root)
from forecast import HORIZON, evaluate, train_model, predict_days

sales = spark.read.format("delta").load(base + "/gold_sales").select("date", "product_id", "product_name", "units_sold").toPandas()
if sales.empty:
    raise ValueError("Gold sales is empty")
sales["date"] = pd.to_datetime(sales["date"])
forecasts, metrics, comparisons, targets = [], [], [], []
for product_id, group in sales.groupby("product_id"):
    group = group.sort_values("date")
    series = group.set_index("date")["units_sold"].astype(float)
    if len(series) < 90:
        raise ValueError(f"Need at least 90 daily observations for {product_id}")
    if series.index.has_duplicates or len(pd.date_range(series.index.min(), series.index.max())) != len(series):
        raise ValueError(f"Duplicate or missing days for {product_id}")
    product_name = str(group["product_name"].iloc[-1])
    scores, comparison = evaluate(series)
    use_model = scores["model_mae"] <= scores["baseline_mae"]
    method = "linear regression" if use_model else "last-week baseline"
    predicted = predict_days(train_model(series), series) if use_model else series.iloc[-HORIZON:].to_numpy()
    future = pd.date_range(series.index[-1] + pd.Timedelta(days=1), periods=HORIZON)
    values = [max(0, int(round(float(x)))) for x in predicted]
    as_of = series.index[-1].date()
    for day, value in zip(future, values):
        forecasts.append((day.date(), str(product_id), product_name, value, method, as_of))
    metrics.append((str(product_id), product_name, float(scores["model_mae"]), float(scores["baseline_mae"]), float(scores["model_rmse"]), int(scores["test_days"]), method, as_of))
    for row in comparison.itertuples(index=False):
        comparisons.append((str(product_id), pd.Timestamp(row.date).date(), float(row.actual), float(row.model), float(row.baseline), as_of))
    total = sum(values)
    targets.append((str(product_id), product_name, total, int(math.ceil(total * 1.10)), as_of))

# Current snapshots are individually atomic Delta overwrites, not a multi-table transaction.
outputs = [
    ("forecast_current", forecasts, "date date, product_id string, product_name string, predicted_units long, method string, as_of date"),
    ("metrics_current", metrics, "product_id string, product_name string, model_mae double, baseline_mae double, model_rmse double, test_days long, method string, as_of date"),
    ("backtest_current", comparisons, "product_id string, date date, actual double, model double, baseline double, as_of date"),
    ("stock_target_current", targets, "product_id string, product_name string, forecast_units long, target_units long, as_of date"),
]
for path, rows, schema in outputs:
    spark.createDataFrame(rows, schema).write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(base + "/" + path)
print("Forecast snapshots written. Stock target is demand plus 10%, not an order quantity.")
