-- Open data/processed/retail.db with a SQLite client.
-- 1. Total units by product
SELECT product_id, product_name, SUM(units_sold) AS total_units
FROM daily_sales
GROUP BY product_id, product_name
ORDER BY total_units DESC;

-- 2. Monthly demand trends
SELECT substr(date, 1, 7) AS month, product_id, SUM(units_sold) AS units
FROM daily_sales
GROUP BY month, product_id
ORDER BY month, product_id;

-- 3. Seven-day rolling average
SELECT date, product_id, units_sold,
  AVG(units_sold) OVER (
    PARTITION BY product_id ORDER BY date
    ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
  ) AS rolling_average_7
FROM daily_sales;
