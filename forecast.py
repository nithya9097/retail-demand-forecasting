"""Train one simple time-series regression per product and forecast 7 days."""
import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error

ROOT = Path(__file__).resolve().parent
DB = ROOT / "data" / "processed" / "retail.db"
OUT = ROOT / "outputs"
HORIZON = 7
HOLDOUT = 28
FEATURES = ["day_index", "sin_year", "cos_year", "is_weekend", "lag_7", "mean_7"]

def feature_row(date, origin, history):
    elapsed = (date - origin).days
    return [elapsed, np.sin(2*np.pi*elapsed/365.25),
            np.cos(2*np.pi*elapsed/365.25), int(date.dayofweek >= 5),
            history[-7], float(np.mean(history[-7:]))]

def train_model(series):
    origin = series.index[0]
    values = series.tolist()
    x, y = [], []
    for i in range(7, len(series)):
        x.append(feature_row(series.index[i], origin, values[:i]))
        y.append(values[i])
    model = LinearRegression()
    model.fit(pd.DataFrame(x, columns=FEATURES), y)
    return model

def predict_days(model, known, days=HORIZON):
    history = known.tolist()
    predictions = []
    for step in range(1, days + 1):
        date = known.index[-1] + pd.Timedelta(days=step)
        row = feature_row(date, known.index[0], history)
        value = max(0.0, float(model.predict(pd.DataFrame([row], columns=FEATURES))[0]))
        predictions.append(value)
        history.append(value)  # Future predictions, not future actual sales.
    return np.array(predictions)

def evaluate(series):
    """Four rolling 7-day tests, always using only observations available then."""
    actual, predictions, baseline, dates = [], [], [], []
    for offset in range(HOLDOUT, 0, -HORIZON):
        split = len(series) - offset
        train = series.iloc[:split]
        test = series.iloc[split:split + HORIZON]
        model = train_model(train)
        predicted = predict_days(model, train, len(test))
        actual.extend(test.tolist())
        dates.extend(test.index)
        predictions.extend(predicted)
        baseline.extend(train.iloc[-HORIZON:].tolist()[:len(test)])
    mae = mean_absolute_error(actual, predictions)
    baseline_mae = mean_absolute_error(actual, baseline)
    metrics = {"model_mae": round(float(mae), 3),
               "baseline_mae": round(float(baseline_mae), 3),
               "model_rmse": round(float(np.sqrt(mean_squared_error(actual, predictions))), 3),
               "test_days": len(actual)}
    return metrics, pd.DataFrame({"date": dates, "actual": actual,
                "model": np.round(predictions, 2), "baseline": baseline})

def run_forecast():
    with sqlite3.connect(DB) as conn:
        sales = pd.read_sql_query("SELECT * FROM daily_sales ORDER BY product_id,date", conn,
                                  parse_dates=["date"])
    OUT.mkdir(parents=True, exist_ok=True)
    forecast_rows, evaluations, scores = [], [], {}
    for product_id, group in sales.groupby("product_id"):
        series = group.set_index("date")["units_sold"].sort_index().astype(float)
        if len(series) < 90:
            raise ValueError(f"Need at least 90 days for {product_id}.")
        name = group["product_name"].iloc[-1]
        validation, _ = evaluate(series.iloc[:-HOLDOUT])
        use_model = validation["model_mae"] <= validation["baseline_mae"]
        metrics, comparison = evaluate(series)
        comparison["product_id"] = product_id
        evaluations.append(comparison)
        scores[product_id] = {"name": name, **metrics, "validation": validation}
        predictions = (predict_days(train_model(series), series)
                       if use_model else series.iloc[-HORIZON:].to_numpy())
        future = pd.date_range(series.index[-1] + pd.Timedelta(days=1), periods=HORIZON)
        for date, demand in zip(future, predictions):
            forecast_rows.append({"date": date.strftime("%Y-%m-%d"), "product_id": product_id,
                "product_name": name, "predicted_units": max(0, int(round(demand))),
                "method": "Linear regression" if use_model else "Last-week baseline"})
    forecasts = pd.DataFrame(forecast_rows)
    forecasts.to_csv(OUT / "forecast.csv", index=False)
    pd.concat(evaluations, ignore_index=True).to_csv(OUT / "backtest.csv", index=False)
    (OUT / "metrics.json").write_text(json.dumps(scores, indent=2))
    print("Forecast complete:", len(forecasts), "product-day predictions.")
    return forecasts

if __name__ == "__main__":
    run_forecast()
