# Retail Demand Forecasting System
Azure starter upgrade: see azure/RUNBOOK.md for setup, orchestration and Power BI handoff. Cloud execution has not been tested.

A beginner-friendly portfolio project combining **Data Engineering + Data Science**.
The local version runs locally using Python. No Azure account, API key, or paid service is needed.

## Problem
A retailer needs to estimate the next seven days of sales for four products so that it can plan inventory.

This educational demonstration uses a four-series historical M5 retail sales subset, not a live feed. Forecasts are demonstrations; observed sales can differ from demand when items are out of stock. The original synthetic input is preserved as data/raw/retail_sales_synthetic.csv.

## Architecture

```text
Historical M5 subset CSV
       |
       v
Python ETL: validate, remove duplicates, sort
       |
       v
SQLite database + cleaned CSV
       |
       v
Feature engineering + linear regression
       |
       v
Chronological backtest vs last-week baseline
       |
       v
Next 7 days forecasts + metrics
       |
       v
HTML dashboard + CSV results
```

## Quick start (Windows, macOS or Linux)

1. Unzip the file and open the project folder in VS Code.
2. Install Python 3.10+ if it is not already installed.
3. Open a terminal inside the project folder.

```bash
python -m venv .venv
```

Activate it.

- Windows PowerShell: `.venv\Scripts\Activate.ps1`
- macOS/Linux: `source .venv/bin/activate`

If PowerShell blocks activation, use Command Prompt and run `.venv\Scripts\activate.bat`, or run `.venv\Scripts\python.exe -m pip install -r requirements.txt` directly.

```bash
python -m pip install -r requirements.txt
python run_project.py
python -m unittest discover -s tests -v
```

On systems where `python` is not recognized, use `python3` (or `py` on Windows).

Open **outputs/dashboard.html** directly in your browser. A prebuilt dashboard is included so you can inspect results even before installing Python.

## Folder structure

| File | Purpose |
|---|---|
| generate_data.py | Generates two years of simulated daily product sales |
| etl.py | Extracts CSV, validates rows, deduplicates, loads SQLite |
| forecast.py | Creates lag & calendar features, trains, backtests, forecasts |
| dashboard.py | Creates a self-contained HTML dashboard |
| run_project.py | Runs all steps with one command |
| data/raw/retail_sales.csv | Historical M5 subset input |
| data/processed/clean_sales.csv | Cleaned output |
| data/processed/retail.db | SQLite database and unique product/date index |
| outputs/data_quality.json | Row-count audit |
| outputs/forecast.csv | Seven-day forecasts, per product |
| outputs/backtest.csv | Actual vs forecast vs baseline for holdout dates |
| outputs/metrics.json | MAE and RMSE per product |
| outputs/dashboard.html | Offline dashboard with graphs and daily predictions |
| queries.sql | SQL examples for interviews |
| tests/test_project.py | Small automated tests |
| azure/ | Optional Azure migration guide and Databricks starter notebook |

Run the scripts individually in that order if you want to see each step. Running `python generate_data.py` overwrites the current raw CSV with synthetic data; the ordinary runner preserves an existing raw file.

### Input contract

One row per product per calendar day, with `date`, `product_id`, `product_name` and `units_sold`. The ETL removes rows with invalid dates, missing IDs/names, or negative, non-numeric or non-finite units. It collapses exact required-column duplicates and raises on conflicting product/date rows. Aggregate individual transactions to daily totals before use. Missing dates are reported rather than silently filled with zero.

### Data engineering decisions

- SQLite is a lightweight relational database included with Python; no database server is needed.
- The load replaces the daily sales table instead of appending the same records on repeat runs. A unique index protects product/day keys. This is a simple full refresh, not a production incremental load.
- The audit JSON records input, invalid, duplicate and cleaned row counts.
- Forecast CSV is intentionally easy to import into Excel or Power BI.

### Data science decisions

- Predict daily sales with one linear regression model per product.
- Features: time trend, annual seasonal sine/cosine, weekend flag, sales seven days earlier and average sales over the preceding seven days.
- Model selection: choose regression or last-week baseline by MAE on the 28 days before the final 28-day holdout, using four rolling 7-day forecasts. The separate final test reports both methods; earlier test actuals are available at later origins. MAE and RMSE are reported for the regression model.
- Refit on available history, then recursively forecast seven days. Predicted sales are nonnegative and rounded for display.
- The dashboard's target is forecast demand plus an illustrative 10% buffer, not actual purchase quantity. Real replenishment also needs inventory on hand, stockouts, lead time and service level.

## Demonstration results

The table below is from the earlier synthetic sample, not the current M5 run. See outputs/metrics.json and outputs/backtest.csv for the current run's holdout results.

| Product | Model MAE (units) | Last-week baseline MAE |
|---|---:|---:|
| Rice 5 kg | 5.473 | 8.286 |
| Cooking oil 1 L | 4.390 | 4.893 |
| Detergent 1 kg | 3.708 | 5.821 |
| Tea 250 g | 3.466 | 4.893 |

These numbers are from synthetic data, not evidence of real-world business performance. Your results will differ on new data.

## How to explain in an interview

"I built a reproducible batch pipeline which cleans daily sales data, stores it in SQLite and creates a seven-day demand forecast. I used chronological evaluation against a weekly baseline to avoid future data leakage. The output dashboard shows forecasts, model error and an illustrative inventory buffer."

Practice explaining these concepts yourself and modify the project before presenting it as your portfolio work. Be transparent about the historical M5 dataset, assistance used, and which changes you personally made. Do not claim this was deployed on Azure or used by a retailer unless you actually do that work.

## Upgrade path

1. Expand beyond the four-series M5 subset with suitable public or authorized sales data.
2. Replace full refresh with incremental loading and data-quality checks.
3. Schedule the script with Airflow or a local scheduler.
4. Move raw / processed layers to ADLS Gen2; orchestrate ADF and Databricks.
5. Improve forecasting with more realistic features (price, promotions, stockout flags) and compare models.
6. Expand the Power BI report; add logging and model/data drift monitoring.

See [azure/README.md](azure/README.md) for the optional cloud track. Azure resources can cost money; the local project is fully usable without them.
## Historical M5 input

Source: https://zenodo.org/records/10203108 (M5 Forecasting Accuracy files from Kaggle). The subset selects CA_1 series HOBBIES_1_001, HOUSEHOLD_1_001, FOODS_1_001 and FOODS_3_001. The importer joins d_ columns to calendar dates and converts daily unit sales to the project's CSV schema. This is historical, not real-time data.

To reproduce, download calendar.csv and sales_train_validation.csv from the source. Run `python import_m5.py path/to/sales_train_validation.csv path/to/calendar.csv data/raw/retail_sales.csv`, replacing the first two paths with your downloaded files.

## Power BI report

Open `outputs/Retail Demand Forecasting.pbix` in Power BI Desktop. The report uses `outputs/forecast.csv` as a local source. On another computer, use Transform data to change the CSV source path to that computer's copy, then refresh. The report shows a historical M5 forecast, not a live feed or an inventory-based replenishment calculation.