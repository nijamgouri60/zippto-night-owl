import sys
from pathlib import Path
import duckdb

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DB_PATH = Path("data/processed/zippto.duckdb")
OUT_DIR = Path("data/processed")
con = duckdb.connect(str(DB_PATH), read_only=True)

by_hour = con.execute("""
    WITH store_cost_total AS (
        SELECT SUM(store_night_cost) AS total_night_store_cost FROM store_nights
    )
    SELECT
        o.hour_band,
        COUNT(*) AS orders,
        ROUND(AVG(o.gmv), 2) AS avg_gmv,
        ROUND(AVG(o.discount), 2) AS avg_discount,
        ROUND(AVG(o.delivery_fee), 2) AS avg_deliv_fee,
        ROUND(AVG(o.net_revenue), 2) AS avg_net_rev,
        ROUND(AVG(o.rider_cost), 2) AS avg_rider_cost,
        ROUND(AVG(o.packaging_cost), 2) AS avg_pkg_cost,
        ROUND(CASE WHEN o.hour_band = '00-04' THEN MAX(s.total_night_store_cost) / COUNT(*) ELSE 0.0 END, 2) AS avg_store_cost,
        ROUND(
            AVG(o.net_revenue) - AVG(o.rider_cost) - AVG(o.packaging_cost)
            - CASE WHEN o.hour_band = '00-04' THEN MAX(s.total_night_store_cost) / COUNT(*) ELSE 0.0 END,
            2
        ) AS cm_per_order,
        ROUND(SUM(o.net_revenue - o.rider_cost - o.packaging_cost - o.night_store_cost_share), 0) AS total_cm_inr
    FROM orders_delivered_clean o
    CROSS JOIN store_cost_total s
    WHERE o.is_post_launch = TRUE
    GROUP BY o.hour_band
    ORDER BY o.hour_band
""").fetchdf()
print("=== M2: UNIT ECONOMICS BY HOUR BAND (POST-LAUNCH) ===")
print(by_hour.to_string(index=False))

by_city = con.execute("""
    SELECT
        city_clean,
        CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
        COUNT(*) AS orders,
        ROUND(AVG(gmv), 2) AS avg_gmv,
        ROUND(AVG(discount), 2) AS avg_discount,
        ROUND(AVG(delivery_fee), 2) AS avg_deliv_fee,
        ROUND(AVG(net_revenue), 2) AS avg_net_rev,
        ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
        ROUND(AVG(packaging_cost), 2) AS avg_pkg_cost,
        ROUND(AVG(night_store_cost_share), 2) AS avg_store_cost,
        ROUND(AVG(net_revenue - rider_cost - packaging_cost - night_store_cost_share), 2) AS cm_per_order,
        ROUND(SUM(net_revenue - rider_cost - packaging_cost - night_store_cost_share), 0) AS total_cm_inr,
        ROUND(SUM(net_revenue - rider_cost - packaging_cost), 0) AS total_cm_before_store_cost
    FROM orders_delivered_clean
    WHERE is_post_launch = TRUE
    GROUP BY city_clean, is_night
    ORDER BY is_night DESC, cm_per_order ASC
""").fetchdf()
print("\n=== M2: UNIT ECONOMICS BY CITY x PERIOD (POST-LAUNCH) ===")
print(by_city.to_string(index=False))

by_exp_night = con.execute("""
    SELECT
        experiment_group,
        COUNT(*) AS night_orders,
        ROUND(AVG(gmv), 2) AS avg_gmv,
        ROUND(AVG(discount), 2) AS avg_discount,
        ROUND(AVG(delivery_fee), 2) AS avg_deliv_fee,
        ROUND(AVG(net_revenue), 2) AS avg_net_rev,
        ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
        ROUND(AVG(packaging_cost), 2) AS avg_pkg_cost,
        ROUND(AVG(night_store_cost_share), 2) AS avg_store_cost,
        ROUND(AVG(net_revenue - rider_cost - packaging_cost - night_store_cost_share), 2) AS cm_per_order,
        ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS cm_var_per_order,
        ROUND(SUM(net_revenue - rider_cost - packaging_cost - night_store_cost_share), 0) AS total_cm_inr
    FROM orders_delivered_clean
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY experiment_group
    ORDER BY experiment_group DESC
""").fetchdf()
print("\n=== M2: NIGHT UNIT ECONOMICS BY EXPERIMENT GROUP (POST-LAUNCH) ===")
print(by_exp_night.to_string(index=False))

by_week_night = con.execute("""
    SELECT
        launch_week,
        COUNT(*) AS night_orders,
        ROUND(COUNT(*)::DOUBLE / (16 * 7), 1) AS orders_per_store_night,
        ROUND(AVG(gmv), 2) AS avg_gmv,
        ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS cm_before_store,
        ROUND(AVG(night_store_cost_share), 2) AS avg_store_cost,
        ROUND(AVG(net_revenue - rider_cost - packaging_cost - night_store_cost_share), 2) AS cm_per_order,
        ROUND(SUM(net_revenue - rider_cost - packaging_cost - night_store_cost_share), 0) AS total_cm_inr
    FROM orders_delivered_clean
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY launch_week
    ORDER BY launch_week
""").fetchdf()
print("\n=== M2: WEEKLY NIGHT UNIT ECONOMICS (LAUNCH WEEKS 1-8) ===")
print(by_week_night.to_string(index=False))

by_city_exp = con.execute("""
    SELECT
        city_clean,
        experiment_group,
        COUNT(*) AS night_orders,
        ROUND(AVG(gmv), 2) AS avg_gmv,
        ROUND(AVG(discount), 2) AS avg_discount,
        ROUND(AVG(delivery_fee), 2) AS avg_deliv_fee,
        ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS cm_var_per_order,
        ROUND(AVG(net_revenue - rider_cost - packaging_cost - night_store_cost_share), 2) AS cm_full_per_order
    FROM orders_delivered_clean
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY city_clean, experiment_group
    ORDER BY city_clean, experiment_group DESC
""").fetchdf()
print("\n=== M2: NIGHT UNIT ECONOMICS BY CITY x EXPERIMENT GROUP ===")
print(by_city_exp.to_string(index=False))

promo_night = con.execute("""
    SELECT
        COALESCE(promo_code, 'NONE') AS promo_code,
        COUNT(*) AS orders,
        ROUND(AVG(gmv), 2) AS avg_gmv,
        ROUND(AVG(discount), 2) AS avg_discount,
        ROUND(AVG(delivery_fee), 2) AS avg_deliv_fee,
        ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS cm_var_per_order,
        ROUND(AVG(net_revenue - rider_cost - packaging_cost - night_store_cost_share), 2) AS cm_full_per_order
    FROM orders_delivered_clean
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY 1
    ORDER BY orders DESC
""").fetchdf()
print("\n=== M2: PROMO CODE BREAKDOWN (NIGHT, POST-LAUNCH) ===")
print(promo_night.to_string(index=False))

by_hour.to_csv(OUT_DIR / "m2_by_hour.csv", index=False)
by_city.to_csv(OUT_DIR / "m2_by_city.csv", index=False)
by_exp_night.to_csv(OUT_DIR / "m2_by_exp_night.csv", index=False)
by_week_night.to_csv(OUT_DIR / "m2_by_week_night.csv", index=False)
con.close()
print("\nSaved M2 CSV outputs to data/processed/")