import pandas as pd
import sys
sales_path, calendar_path, output_path = sys.argv[1:4]
ids = [p + "_CA_1_validation" for p in ("HOBBIES_1_001", "HOUSEHOLD_1_001", "FOODS_1_001", "FOODS_3_001")]
chunks = pd.read_csv(sales_path, chunksize=500)
sales = pd.concat([c[c["id"].isin(ids)] for c in chunks], ignore_index=True)
if set(sales["id"]) != set(ids) or len(sales) != len(ids): raise ValueError("Selected series missing or duplicated")
days = [c for c in sales.columns if c.startswith("d_")]
calendar = pd.read_csv(calendar_path, usecols=["d", "date"])
long = sales.melt(id_vars=["id"], value_vars=days, var_name="d", value_name="units_sold")
long = long.merge(calendar, on="d", how="left", validate="many_to_one")
if long.empty or long["date"].isna().any(): raise ValueError("Missing calendar dates")
long["product_id"] = long["id"]; long["product_name"] = long["id"].str.replace("_validation", "", regex=False)
long[["date", "product_id", "product_name", "units_sold"]].to_csv(output_path, index=False)