# Databricks notebook source
# Optional starter; requires a configured Azure Databricks workspace.
# Import this file as a notebook. Do not run this file in the local project.
from pyspark.sql import functions as F

dbutils.widgets.text("raw_csv", "")
dbutils.widgets.text("delta_base", "")
raw_csv = dbutils.widgets.get("raw_csv")
base = dbutils.widgets.get("delta_base").rstrip("/")
if not raw_csv or not base:
    raise ValueError("Provide your authorized storage CSV and Delta output paths.")

# Bronze: store original fields.
raw = spark.read.option("header", True).csv(raw_csv)
raw.write.format("delta").mode("overwrite").save(base + "/bronze")

# Silver: cast fields, reject invalid rows and duplicate product-day totals.
clean = (raw.select(
    F.to_date("date", "yyyy-MM-dd").alias("date"),
    F.trim("product_id").alias("product_id"),
    F.trim("product_name").alias("product_name"),
    F.col("units_sold").cast("double").alias("units_sold"))
    .dropna()
    .filter((F.col("units_sold") >= 0) & (F.col("product_id") != "") &
            (F.col("product_name") != ""))
    .dropDuplicates(["date", "product_id"]))
clean.write.format("delta").mode("overwrite").save(base + "/silver")

# Gold: one daily total per product, ready for downstream forecast features.
gold = clean.groupBy("date", "product_id", "product_name").agg(
    F.sum("units_sold").alias("units_sold"))
gold.write.format("delta").mode("overwrite").save(base + "/gold")
print("Gold rows:", gold.count())
