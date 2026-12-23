import sys
from pathlib import Path
import duckdb
import pandas as pd
from scipy import stats

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

APP_DIR = Path("data/app_data")
DB_PATH = Path("data/processed/zippto.duckdb")

wp = pd.read_csv(APP_DIR / "m4_weekly_exp.csv")
sl_t = stats.linregress(wp["launch_week"], wp["orders_treat"])
sl_c = stats.linregress(wp["launch_week"], wp["orders_ctrl"])
print("=== 1. SEPARATE WEEKLY DEMAND SLOPES (W1-W8) ===")
print(f"free_delivery orders/wk slope: {sl_t.slope:+.1f} (p={sl_t.pvalue:.4f}, R2={sl_t.rvalue**2:.3f}) | W1={wp.iloc[0]['orders_treat']:.0f} -> W8={wp.iloc[-1]['orders_treat']:.0f}")
print(f"control       orders/wk slope: {sl_c.slope:+.1f} (p={sl_c.pvalue:.4f}, R2={sl_c.rvalue**2:.3f}) | W1={wp.iloc[0]['orders_ctrl']:.0f} -> W8={wp.iloc[-1]['orders_ctrl']:.0f}")

con = duckdb.connect(str(DB_PATH), read_only=True)
city_wk = con.execute("""
    WITH a AS (
        SELECT c.city, e.experiment_group, COUNT(*) AS assigned
        FROM dim_experiment e JOIN dim_customers c ON e.customer_id = c.customer_id
        GROUP BY c.city, e.experiment_group
    ),
    o AS (
        SELECT city_clean AS city, experiment_group, launch_week,
               COUNT(*) AS night_orders,
               SUM(net_revenue - rider_cost - packaging_cost) AS var_cm_sum
        FROM orders_delivered_clean
        WHERE is_post_launch = TRUE AND is_night = TRUE
        GROUP BY 1, 2, 3
    )
    SELECT o.city, o.launch_week, o.experiment_group, o.night_orders, o.var_cm_sum, a.assigned
    FROM o JOIN a ON o.city = a.city AND o.experiment_group = a.experiment_group
    ORDER BY o.city, o.launch_week, o.experiment_group DESC
""").fetchdf()
con.close()

# Early vs Late vs W8 lift by city
rows = []
for city, g in city_wk.groupby("city"):
    def get_lift(wks):
        s = g[g["launch_week"].isin(wks)]
        t = s[s["experiment_group"] == "free_delivery"]
        c = s[s["experiment_group"] == "control"]
        rt = t["night_orders"].sum() / t["assigned"].iloc[0]
        rc = c["night_orders"].sum() / c["assigned"].iloc[0]
        return 100.0 * (rt - rc) / rc, rt, rc

    l14, _, _ = get_lift([1,2,3,4])
    l58, rt58, rc58 = get_lift([5,6,7,8])
    l8, _, _ = get_lift([8])

    # W5-W8 steady-state counterfactual @ Rs 25 (4 stores vs 2 stores)
    s58 = g[g["launch_week"].isin([5,6,7,8])]
    c58 = s58[s58["experiment_group"] == "control"]
    tot_users = g.groupby("experiment_group")["assigned"].first().sum()
    vcm_c = c58["var_cm_sum"].sum() / c58["night_orders"].sum()
    ord_4w_rs25 = tot_users * rc58
    sn_4w_4stores = 4 * 28
    sn_4w_2stores = 2 * 28
    rows.append({
        "city": city,
        "lift_w1_4_pct": round(l14, 2),
        "lift_w5_8_pct": round(l58, 2),
        "lift_w8_pct": round(l8, 2),
        "ss_ord_sn_rs25_4st": round(ord_4w_rs25 / sn_4w_4stores, 2),
        "be_ord_sn_rs25": round(2300.0 / vcm_c, 2),
        "ss_cm_4w_4st_rs25": round(ord_4w_rs25 * vcm_c - sn_4w_4stores * 2300.0, 0),
        "ss_cm_4w_2st_rs25_ideal": round(ord_4w_rs25 * vcm_c - sn_4w_2stores * 2300.0, 0),
    })

ss_df = pd.DataFrame(rows).sort_values("ss_cm_4w_4st_rs25", ascending=False)
print("\n=== 2. CITY DECAY & STEADY-STATE (W5-W8) 4-WEEK COUNTERFACTUAL ===")
print(ss_df.to_string(index=False))
print("(Note: 2-store consolidation assumes 100% demand retention — real retention would be lower due to radius/ETA limits.)")

city_wk.to_csv(APP_DIR / "m4_city_weekly_decay.csv", index=False)
ss_df.to_csv(APP_DIR / "m4_steadystate_cf.csv", index=False)
print("\nSaved m4_city_weekly_decay.csv and m4_steadystate_cf.csv to data/app_data/")