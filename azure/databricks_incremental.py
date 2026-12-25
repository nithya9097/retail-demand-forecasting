# Databricks notebook source
# Replay-safe batch ingestion. Run one immutable batch at a time.
import re
from delta.tables import DeltaTable
from pyspark.sql import functions as F

for name in ("raw_csv", "delta_base", "batch_id"):
    dbutils.widgets.text(name, "")
raw_csv = dbutils.widgets.get("raw_csv").strip()
base = dbutils.widgets.get("delta_base").rstrip("/")
batch_id = dbutils.widgets.get("batch_id").strip()
if not raw_csv or not base or not re.fullmatch(r"[A-Za-z0-9_-]+", batch_id):
    raise ValueError("Provide raw_csv, delta_base and a safe batch_id")

raw = spark.read.option("header", "true").option("mode", "FAILFAST").csv(raw_csv)
required = {"date", "product_id", "product_name", "units_sold"}
if set(raw.columns) != required:
    raise ValueError("Input header must contain exactly date, product_id, product_name, units_sold")
raw_count = raw.count()
if raw_count == 0:
    raise ValueError("Empty input batch")

incoming = raw.select("date", "product_id", "product_name", "units_sold").withColumn("batch_id", F.lit(batch_id))
bronze_path = base + "/bronze"
if DeltaTable.isDeltaTable(spark, bronze_path):
    incoming.write.format("delta").mode("overwrite").option("replaceWhere", f"batch_id = '{batch_id}'").save(bronze_path)
else:
    incoming.write.format("delta").partitionBy("batch_id").mode("overwrite").save(bronze_path)

parsed = incoming.select(
    F.col("date").alias("raw_date"), F.col("units_sold").alias("raw_units_sold"),
    F.expr("try_cast(`date` as date)").alias("date"),
    F.trim("product_id").alias("product_id"), F.trim("product_name").alias("product_name"),
    F.expr("try_cast(units_sold as double)").alias("units_sold"), "batch_id")
valid = F.coalesce(F.col("date").isNotNull() & (F.col("product_id") != "") & (F.col("product_name") != "") & F.col("units_sold").isNotNull() & ~F.isnan("units_sold") & (F.col("units_sold") >= 0) & (F.col("units_sold") < float("inf")), F.lit(False))
invalid = parsed.filter(~valid)
invalid_count = invalid.count()
reject_path = base + "/quarantine"
if DeltaTable.isDeltaTable(spark, reject_path):
    invalid.write.format("delta").mode("overwrite").option("replaceWhere", f"batch_id = '{batch_id}'").save(reject_path)
else:
    invalid.write.format("delta").partitionBy("batch_id").mode("overwrite").save(reject_path)

valid_rows = parsed.filter(valid).select("date", "product_id", "product_name", "units_sold")
clean = valid_rows.dropDuplicates()
duplicate_count = valid_rows.count() - clean.count()
if clean.limit(1).count() == 0:
    raise ValueError("No valid rows in batch; inspect quarantine")
if clean.groupBy("date", "product_id").count().filter("count > 1").limit(1).count():
    raise ValueError("Conflicting rows for one product-day in batch; inspect bronze")

silver_path = base + "/silver"
silver_exists = DeltaTable.isDeltaTable(spark, silver_path)
existing = spark.read.format("delta").load(silver_path) if silver_exists else clean.limit(0)
conflicts = clean.alias("n").join(existing.alias("e"), ["date", "product_id"], "inner").filter((F.col("n.product_name") != F.col("e.product_name")) | (F.col("n.units_sold") != F.col("e.units_sold")))
if conflicts.limit(1).count():
    raise ValueError("Existing product-day differs; resolve correction explicitly before retry")
fresh = clean.join(existing.select("date", "product_id"), ["date", "product_id"], "left_anti")
candidate = existing.unionByName(fresh)
spans = candidate.groupBy("product_id").agg(F.count("*").alias("rows"), F.min("date").alias("first"), F.max("date").alias("last"))
if spans.filter(F.col("rows") != F.datediff("last", "first") + 1).limit(1).count():
    raise ValueError("Missing daily observations; do not forecast until gaps are resolved")
if silver_exists:
    DeltaTable.forPath(spark, silver_path).alias("t").merge(fresh.alias("s"), "t.date = s.date AND t.product_id = s.product_id").whenNotMatchedInsertAll().execute()
else:
    candidate.write.format("delta").mode("overwrite").save(silver_path)

# Merge the whole silver snapshot so a retry repairs an interrupted gold write.
silver = spark.read.format("delta").load(silver_path)
gold_path = base + "/gold_sales"
if DeltaTable.isDeltaTable(spark, gold_path):
    DeltaTable.forPath(spark, gold_path).alias("t").merge(silver.alias("s"), "t.date = s.date AND t.product_id = s.product_id").whenMatchedUpdateAll().whenNotMatchedInsertAll().execute()
else:
    silver.write.format("delta").mode("overwrite").save(gold_path)

audit = spark.createDataFrame([(batch_id, raw_count, invalid_count, duplicate_count, fresh.count())], "batch_id string, raw_rows long, invalid_rows long, duplicate_rows long, new_rows_this_attempt long").withColumn("processed_at", F.current_timestamp())
audit_path = base + "/audit"
if DeltaTable.isDeltaTable(spark, audit_path):
    DeltaTable.forPath(spark, audit_path).alias("t").merge(audit.alias("s"), "t.batch_id = s.batch_id").whenMatchedUpdateAll().whenNotMatchedInsertAll().execute()
else:
    audit.write.format("delta").mode("overwrite").save(audit_path)
print("Batch complete:", batch_id, "raw:", raw_count, "invalid:", invalid_count, "duplicates:", duplicate_count)
