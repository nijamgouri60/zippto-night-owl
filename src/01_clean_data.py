import sys
import json
from pathlib import Path
import duckdb
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

OUT_DIR = Path("data/processed")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Load cost_sheet.json and assert parameters match SQL constants
cost_sheet = json.loads(Path("data/raw/cost_sheet.json").read_text(encoding="utf-8"))
assert cost_sheet["gross_margin_on_goods"] == 0.22
assert cost_sheet["packaging_cost_per_order"] == 7.0
assert cost_sheet["night_store_cost_per_store_per_night_inr"] == 2300.0

con = duckdb.connect(str(OUT_DIR / "zippto.duckdb"))
sql_text = Path("sql/01_cleaning.sql").read_text(encoding="utf-8")
con.execute(sql_text)

# Build M1 waterfall audit table
waterfall = con.execute("""
    SELECT 1 AS step, 'Raw rows (orders.csv)' AS description, COUNT(*) AS rows_remaining, 0 AS rows_removed FROM raw_orders
    UNION ALL
    SELECT 2, 'UTC timestamps converted to IST (Q11, flagged not dropped)', COUNT(*), (SELECT COUNT(*) FROM orders_standardized WHERE is_utc_raw) FROM orders_standardized
    UNION ALL
    SELECT 3, 'City variants mapped to 4 canonical names (flagged not dropped)', COUNT(*), (SELECT COUNT(*) FROM orders_standardized WHERE city_raw <> city_clean) FROM orders_standardized
    UNION ALL
    SELECT 4, 'After deduplicating on order_id (Q10 removed)', COUNT(*), (SELECT COUNT(*) FROM raw_orders) - COUNT(*) FROM orders_dedup
    UNION ALL
    SELECT 5, 'After removing test orders (is_test = TRUE)', COUNT(*), (SELECT COUNT(*) FROM orders_dedup) - COUNT(*) FROM orders_no_test
    UNION ALL
    SELECT 6, 'After separating REFUNDED rows into refunds_clean', COUNT(*), (SELECT COUNT(*) FROM refunds_clean) FROM (SELECT * FROM orders_no_test WHERE status <> 'REFUNDED')
    UNION ALL
    SELECT 7, 'Final cleaned DELIVERED orders (excl. CANCELLED) (Q1)', COUNT(*), (SELECT COUNT(*) FROM cancelled_clean) FROM orders_delivered_clean
    ORDER BY step
""").fetchdf()

print("=== M1 DATA QUALITY WATERFALL ===")
print(waterfall.to_string(index=False))

# Detailed breakdown assertions
checks = con.execute("""
    SELECT
        (SELECT COUNT(*) FROM orders_standardized WHERE ts_ist IS NULL) AS null_ts,
        (SELECT COUNT(*) FROM orders_standardized WHERE city_clean IS NULL) AS null_city,
        (SELECT COUNT(*) FROM refunds_clean WHERE order_ts_ist IS NULL) AS orphan_refunds,
        (SELECT COUNT(*) FROM orders_delivered_clean WHERE delivered_minutes IS NULL) AS null_deliv_min,
        (SELECT COUNT(*) FROM orders_delivered_clean WHERE gmv < 0) AS neg_gmv_delivered,
        (SELECT COUNT(*) FROM store_nights) AS total_store_nights,
        (SELECT SUM(CASE WHEN night_orders = 0 THEN 1 ELSE 0 END) FROM store_nights) AS zero_order_sn,
        (SELECT SUM(store_night_cost) FROM store_nights) AS sn_cost_calendar,
        (SELECT SUM(night_store_cost_share) FROM orders_delivered_clean WHERE is_post_launch AND is_night) AS sn_cost_allocated
""").fetchdf()

print("\n=== INTEGRITY ASSERTIONS ===")
print(checks.to_string(index=False))
assert checks.loc[0, "null_ts"] == 0
assert checks.loc[0, "null_city"] == 0
assert checks.loc[0, "orphan_refunds"] == 0
assert checks.loc[0, "null_deliv_min"] == 0
assert checks.loc[0, "neg_gmv_delivered"] == 0
assert abs(checks.loc[0, "sn_cost_calendar"] - checks.loc[0, "sn_cost_allocated"]) < 1e-6

# Breakdown of duplicates removed by status
dup_breakdown = con.execute("""
    WITH ranked AS (
        SELECT status, is_test,
               ROW_NUMBER() OVER (
                   PARTITION BY order_id
                   ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END, created_at_raw
               ) AS rn
        FROM orders_standardized
    )
    SELECT status, is_test, COUNT(*) AS dup_rows_removed
    FROM ranked
    WHERE rn > 1
    GROUP BY status, is_test
    ORDER BY status, is_test
""").fetchdf()
print("\n=== DUPLICATE ROWS REMOVED BREAKDOWN ===")
print(dup_breakdown.to_string(index=False))

# Export canonical Parquet tables + waterfall CSV
for tbl in ["orders_delivered_clean", "refunds_clean", "cancelled_clean", "store_nights", "dim_experiment", "dim_stores"]:
    out_path = (OUT_DIR / f"{tbl}.parquet").as_posix()
    con.execute(f"COPY {tbl} TO '{out_path}' (FORMAT PARQUET)")

waterfall.to_csv(OUT_DIR / "m1_waterfall.csv", index=False)
print("\nSaved Parquet tables + zippto.duckdb + m1_waterfall.csv to data/processed/")
con.close()