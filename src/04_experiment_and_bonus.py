import sys
import shutil
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
from scipy import stats

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DB_PATH = Path("data/processed/zippto.duckdb")
PROC_DIR = Path("data/processed")
APP_DIR = Path("data/app_data")
APP_DIR.mkdir(parents=True, exist_ok=True)

con = duckdb.connect(str(DB_PATH), read_only=True)

# 1. Customer-level panel (all 42,000 assigned users)
cust = con.execute("""
    SELECT
        e.customer_id,
        e.experiment_group,
        c.city,
        DATEDIFF('day', (SELECT MIN(signup_date) FROM dim_customers), c.signup_date) AS signup_day,
        COUNT(o.order_id) FILTER (WHERE o.is_post_launch = FALSE) AS pre_orders,
        COUNT(o.order_id) FILTER (WHERE o.is_post_launch = TRUE AND o.is_night = FALSE) AS post_day_orders,
        COUNT(o.order_id) FILTER (WHERE o.is_post_launch = TRUE AND o.is_night = TRUE) AS post_night_orders,
        COALESCE(SUM(o.net_revenue - o.rider_cost - o.packaging_cost) FILTER (WHERE o.is_post_launch = TRUE AND o.is_night = TRUE), 0.0) AS post_night_var_cm,
        COALESCE(SUM(o.gmv) FILTER (WHERE o.is_post_launch = TRUE AND o.is_night = TRUE), 0.0) AS post_night_gmv
    FROM dim_experiment e
    JOIN dim_customers c ON e.customer_id = c.customer_id
    LEFT JOIN orders_delivered_clean o ON e.customer_id = o.customer_id
    GROUP BY e.customer_id, e.experiment_group, c.city, c.signup_date
""").fetchdf()

def welch_ci(x, y):
    nx, ny = len(x), len(y)
    mx, my = float(np.mean(x)), float(np.mean(y))
    vx, vy = float(np.var(x, ddof=1)), float(np.var(y, ddof=1))
    diff = mx - my
    se = np.sqrt(vx / nx + vy / ny)
    df = (vx / nx + vy / ny) ** 2 / ((vx / nx) ** 2 / (nx - 1) + (vy / ny) ** 2 / (ny - 1))
    t_crit = stats.t.ppf(0.975, df)
    t_stat, p_val = stats.ttest_ind(x, y, equal_var=False)
    return diff, diff - t_crit * se, diff + t_crit * se, float(t_stat), float(p_val)

treat = cust[cust["experiment_group"] == "free_delivery"]
ctrl = cust[cust["experiment_group"] == "control"]

# 2. SRM check
n_t, n_c = len(treat), len(ctrl)
srm_chi2, srm_p = stats.chisquare([n_t, n_c])
city_ct = pd.crosstab(cust["city"], cust["experiment_group"])
city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

print("=== M4.1: SRM & PRE-LAUNCH BALANCE CHECK ===")
print(f"SRM (50/50 split): free_delivery={n_t}, control={n_c}, chi2={srm_chi2:.4f}, p={srm_p:.4f}")
print(f"City balance chi2={city_chi2:.4f}, p={city_p:.4f}")

pre_ord = con.execute("""
    SELECT experiment_group, gmv, CAST(is_on_time AS DOUBLE) AS on_time, discount
    FROM orders_delivered_clean
    WHERE is_post_launch = FALSE
""").fetchdf()
po_t = pre_ord[pre_ord["experiment_group"] == "free_delivery"]
po_c = pre_ord[pre_ord["experiment_group"] == "control"]

balance_rows = []
for name, xt, xc in [
    ("Signup day offset (days)", treat["signup_day"].values, ctrl["signup_day"].values),
    ("Pre-launch day orders / user", treat["pre_orders"].values, ctrl["pre_orders"].values),
    ("Pre-launch AOV (Rs)", po_t["gmv"].values, po_c["gmv"].values),
    ("Pre-launch on-time rate", po_t["on_time"].values, po_c["on_time"].values),
    ("Pre-launch avg discount (Rs)", po_t["discount"].values, po_c["discount"].values),
]:
    diff, lo, hi, t_stat, p_val = welch_ci(xt, xc)
    balance_rows.append({
        "metric": name,
        "free_delivery_mean": round(float(np.mean(xt)), 4),
        "control_mean": round(float(np.mean(xc)), 4),
        "diff": round(diff, 4),
        "p_value": round(p_val, 4),
    })

bal_df = pd.DataFrame(balance_rows)
print(bal_df.to_string(index=False))

# 3. Primary Experiment Readout (Night orders / assigned user)
y_t = treat["post_night_orders"].values.astype(float)
y_c = ctrl["post_night_orders"].values.astype(float)
diff_ord, ci_lo, ci_hi, t_ord, p_ord = welch_ci(y_t, y_c)
mwu_stat, mwu_p = stats.mannwhitneyu(y_t, y_c, alternative="two-sided")
pct_lift = 100.0 * diff_ord / float(np.mean(y_c))

rng = np.random.default_rng(42)
n_boot = 2000
boot_diffs = np.empty(n_boot)
boot_lifts = np.empty(n_boot)
chunk = 50
for start in range(0, n_boot, chunk):
    k = min(chunk, n_boot - start)
    mt = y_t[rng.integers(0, n_t, size=(k, n_t))].mean(axis=1)
    mc = y_c[rng.integers(0, n_c, size=(k, n_c))].mean(axis=1)
    boot_diffs[start:start + k] = mt - mc
    boot_lifts[start:start + k] = 100.0 * (mt - mc) / mc

b_diff_lo, b_diff_hi = np.percentile(boot_diffs, [2.5, 97.5])
b_lift_lo, b_lift_hi = np.percentile(boot_lifts, [2.5, 97.5])

# Conversion rate (orders >= 1) two-proportion z-test
c_t = int((y_t >= 1).sum())
c_c = int((y_c >= 1).sum())
p_t_conv, p_c_conv = c_t / n_t, c_c / n_c
p_pool = (c_t + c_c) / (n_t + n_c)
se_conv = np.sqrt(p_pool * (1 - p_pool) * (1 / n_t + 1 / n_c))
z_conv = (p_t_conv - p_c_conv) / se_conv
p_conv = 2 * (1 - stats.norm.cdf(abs(z_conv)))

v_t = treat["post_night_var_cm"].values
v_c = ctrl["post_night_var_cm"].values
diff_v, vlo, vhi, t_v, p_v = welch_ci(v_t, v_c)

i_t = y_t[y_t >= 1]
i_c = y_c[y_c >= 1]
diff_i, ilo, ihi, t_i, p_i = welch_ci(i_t, i_c)

night_guard = con.execute("""
    SELECT
        experiment_group,
        COUNT(*) AS night_orders,
        ROUND(AVG(gmv), 2) AS aov_gmv,
        ROUND(AVG(discount), 2) AS avg_discount,
        ROUND(AVG(delivery_fee), 2) AS avg_deliv_fee,
        ROUND(100.0 * AVG(CAST(is_on_time AS DOUBLE)), 2) AS on_time_pct,
        ROUND(AVG(delivered_minutes), 2) AS avg_deliv_min,
        ROUND(100.0 * ABS(SUM(refund_gmv)) / SUM(gmv), 2) AS refund_rate_gmv_pct,
        ROUND(100.0 * COUNT(*) FILTER (WHERE promo_code = 'NIGHT15') / COUNT(*), 2) AS night15_pct,
        ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS var_cm_per_order
    FROM orders_delivered_clean
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY experiment_group
    ORDER BY experiment_group DESC
""").fetchdf()

exp_summary = pd.DataFrame([
    {"metric": "Night orders / assigned user (primary)", "free_delivery": round(y_t.mean(), 4), "control": round(y_c.mean(), 4),
     "diff": round(diff_ord, 4), "pct_lift": round(pct_lift, 2),
     "ci_95_diff": f"[{b_diff_lo:.4f}, {b_diff_hi:.4f}] (boot)", "ci_95_lift_pct": f"[{b_lift_lo:.2f}%, {b_lift_hi:.2f}%]",
     "p_value": f"{p_ord:.2e} (Welch) / {mwu_p:.2e} (MWU)"},
    {"metric": "Night user conversion (orders >= 1)", "free_delivery": round(p_t_conv * 100, 2), "control": round(p_c_conv * 100, 2),
     "diff": round((p_t_conv - p_c_conv) * 100, 2), "pct_lift": round(100 * (p_t_conv - p_c_conv) / p_c_conv, 2),
     "ci_95_diff": "z=" + f"{z_conv:.2f}", "ci_95_lift_pct": "N/A", "p_value": f"{p_conv:.2e} (z-test)"},
    {"metric": "Night orders / night-active customer", "free_delivery": round(i_t.mean(), 4), "control": round(i_c.mean(), 4),
     "diff": round(diff_i, 4), "pct_lift": round(100 * diff_i / i_c.mean(), 2),
     "ci_95_diff": f"[{ilo:.4f}, {ihi:.4f}]", "ci_95_lift_pct": "N/A", "p_value": f"{p_i:.2e} (Welch)"},
    {"metric": "Night var CM / assigned user (Rs)", "free_delivery": round(v_t.mean(), 2), "control": round(v_c.mean(), 2),
     "diff": round(diff_v, 2), "pct_lift": round(100 * diff_v / v_c.mean(), 2),
     "ci_95_diff": f"[{vlo:.2f}, {vhi:.2f}]", "ci_95_lift_pct": "N/A", "p_value": f"{p_v:.2e} (Welch)"},
])

print("\n=== M4.2: PRIMARY & SECONDARY EXPERIMENT RESULTS ===")
print(exp_summary.to_string(index=False))
print(f"Welch 95% CI on diff: [{ci_lo:.4f}, {ci_hi:.4f}] | t={t_ord:.3f} | MWU p={mwu_p:.2e}")
print("\n=== M4.3: NIGHT ORDER-LEVEL GUARDRAILS ===")
print(night_guard.to_string(index=False))

# 4. Weekly novelty / decay check (explicitly indexed by group name to avoid alphabetical swap)
weekly_exp = con.execute("""
    WITH grp_n AS (
        SELECT experiment_group, COUNT(*) AS assigned_users FROM dim_experiment GROUP BY experiment_group
    )
    SELECT
        o.launch_week,
        o.experiment_group,
        COUNT(*) AS night_orders,
        g.assigned_users,
        COUNT(*)::DOUBLE / g.assigned_users AS orders_per_user,
        SUM(o.net_revenue - o.rider_cost - o.packaging_cost) AS var_cm_sum
    FROM orders_delivered_clean o
    JOIN grp_n g ON o.experiment_group = g.experiment_group
    WHERE o.is_post_launch = TRUE AND o.is_night = TRUE
    GROUP BY o.launch_week, o.experiment_group, g.assigned_users
    ORDER BY o.launch_week, o.experiment_group DESC
""").fetchdf()

piv = weekly_exp.pivot(
    index="launch_week",
    columns="experiment_group",
    values=["night_orders", "orders_per_user", "var_cm_sum"]
)
wp = pd.DataFrame({
    "launch_week": piv.index.astype(int),
    "orders_treat": piv[("night_orders", "free_delivery")].values,
    "orders_ctrl": piv[("night_orders", "control")].values,
    "rate_treat": piv[("orders_per_user", "free_delivery")].values,
    "rate_ctrl": piv[("orders_per_user", "control")].values,
    "var_cm_treat": piv[("var_cm_sum", "free_delivery")].values,
    "var_cm_ctrl": piv[("var_cm_sum", "control")].values,
})
wp["total_night_orders"] = wp["orders_treat"] + wp["orders_ctrl"]
wp["orders_per_store_night"] = (wp["total_night_orders"] / (16 * 7)).round(2)
wp["lift_pct"] = (100.0 * (wp["rate_treat"] - wp["rate_ctrl"]) / wp["rate_ctrl"]).round(2)
wp["total_var_cm"] = (wp["var_cm_treat"] + wp["var_cm_ctrl"]).round(0)
wp["total_full_cm"] = (wp["total_var_cm"] - 16 * 7 * 2300.0).round(0)

sl_ord = stats.linregress(wp["launch_week"], wp["total_night_orders"])
sl_lift = stats.linregress(wp["launch_week"], wp["lift_pct"])
print("\n=== M4.4: WEEKLY NOVELTY / DECAY TREND ===")
print(wp[["launch_week", "orders_treat", "orders_ctrl", "total_night_orders", "orders_per_store_night", "lift_pct", "total_full_cm"]].to_string(index=False))
print(f"Slope total night orders/wk: {sl_ord.slope:.1f} (p={sl_ord.pvalue:.4f}, R2={sl_ord.rvalue**2:.3f})")
print(f"Slope lift %/wk: {sl_lift.slope:.2f} pp (p={sl_lift.pvalue:.4f}, R2={sl_lift.rvalue**2:.3f})")

# Sanity assert against Q12 overall totals
assert int(wp["orders_treat"].sum()) == 15754
assert int(wp["orders_ctrl"].sum()) == 13589

for lbl, wks in [("Weeks 1-4", [1,2,3,4]), ("Weeks 5-8", [5,6,7,8])]:
    sub = wp[wp["launch_week"].isin(wks)]
    ot, oc = sub["orders_treat"].sum(), sub["orders_ctrl"].sum()
    print(f"  {lbl}: treat_rate={ot/n_t:.4f}, ctrl_rate={oc/n_c:.4f}, lift={100*((ot/n_t)-(oc/n_c))/(oc/n_c):.2f}%")

# 5. City-level Counterfactuals & Breakeven Orders/Store-Night
city_exp = con.execute("""
    WITH a AS (
        SELECT c.city, e.experiment_group, COUNT(*) AS assigned
        FROM dim_experiment e JOIN dim_customers c ON e.customer_id = c.customer_id
        GROUP BY c.city, e.experiment_group
    ),
    o AS (
        SELECT
            city_clean AS city,
            experiment_group,
            COUNT(*) AS night_orders,
            SUM(net_revenue - rider_cost - packaging_cost) AS var_cm_sum,
            SUM(discount) FILTER (WHERE promo_code = 'NIGHT15') AS night15_disc_sum,
            COUNT(*) FILTER (WHERE promo_code = 'NIGHT15') AS night15_orders
        FROM orders_delivered_clean
        WHERE is_post_launch = TRUE AND is_night = TRUE
        GROUP BY city_clean, experiment_group
    ),
    sc AS (
        SELECT city, SUM(store_night_cost) AS fixed_cost, COUNT(*) AS store_nights
        FROM store_nights GROUP BY city
    )
    SELECT a.city, a.experiment_group, a.assigned,
           COALESCE(o.night_orders, 0) AS night_orders,
           COALESCE(o.var_cm_sum, 0.0) AS var_cm_sum,
           COALESCE(o.night15_disc_sum, 0.0) AS night15_disc_sum,
           COALESCE(o.night15_orders, 0) AS night15_orders,
           sc.fixed_cost, sc.store_nights
    FROM a
    LEFT JOIN o ON a.city = o.city AND a.experiment_group = o.experiment_group
    JOIN sc ON a.city = sc.city
    ORDER BY a.city, a.experiment_group DESC
""").fetchdf()

cf_rows = []
for city, grp in city_exp.groupby("city"):
    t = grp[grp["experiment_group"] == "free_delivery"].iloc[0]
    c = grp[grp["experiment_group"] == "control"].iloc[0]
    tot_users = t["assigned"] + c["assigned"]
    fixed = c["fixed_cost"]
    sn = c["store_nights"]
    rate_t = t["night_orders"] / t["assigned"]
    rate_c = c["night_orders"] / c["assigned"]
    vcm_t = t["var_cm_sum"] / t["night_orders"]
    vcm_c = c["var_cm_sum"] / c["night_orders"]

    act_orders = t["night_orders"] + c["night_orders"]
    act_cm = t["var_cm_sum"] + c["var_cm_sum"] - fixed

    rev_orders = tot_users * rate_c
    rev_cm = rev_orders * vcm_c - fixed

    fd_orders = tot_users * rate_t
    fd_cm = fd_orders * vcm_t - fixed

    n15_save_22 = 0.22 * (t["night15_disc_sum"] + c["night15_disc_sum"])
    n15_save_100 = t["night15_disc_sum"] + c["night15_disc_sum"]

    cf_rows.append({
        "city": city,
        "lift_pct": round(100 * (rate_t - rate_c) / rate_c, 2),
        "actual_orders_sn": round(act_orders / sn, 2),
        "actual_cm_8w": round(act_cm, 0),
        "be_orders_sn_rs25": round(2300.0 / vcm_c, 2),
        "be_orders_sn_free": round(2300.0 / vcm_t, 2),
        "revert_rs25_orders_sn": round(rev_orders / sn, 2),
        "revert_rs25_cm_8w": round(rev_cm, 0),
        "revert_rs25_cm_per_ord": round(rev_cm / rev_orders, 2),
        "free_100_cm_8w": round(fd_cm, 0),
        "night15_rev_impact_22pct": round(n15_save_22, 0),
        "night15_disc_face_value": round(n15_save_100, 0),
    })

cf_df = pd.DataFrame(cf_rows).sort_values("revert_rs25_cm_8w", ascending=False)
print("\n=== M4.5: CITY COUNTERFACTUALS & BREAKEVEN (8 POST-LAUNCH WEEKS) ===")
print(cf_df.to_string(index=False))
print("\nTotal Actual 8w CM:", round(cf_df["actual_cm_8w"].sum(), 0))
print("Total Revert-All-to-Rs25 8w CM:", round(cf_df["revert_rs25_cm_8w"].sum(), 0))
blg_mum = cf_df[cf_df["city"].isin(["Bengaluru", "Mumbai"])]["revert_rs25_cm_8w"].sum()
print("Selective Strategy (Keep Bengaluru+Mumbai @ Rs25, Pause Gurugram+Hyderabad) 8w CM:", round(blg_mum, 0))
print("Total NIGHT15 drag @ 22% cost-sheet formula:", round(cf_df["night15_rev_impact_22pct"].sum(), 0),
      "| Face value (if 100% Zippto-funded):", round(cf_df["night15_disc_face_value"].sum(), 0))

# 6. Bonus: Daytime Halo DiD (Randomized + Observational)
cust["delta_day"] = cust["post_day_orders"] - cust["pre_orders"]
cust["is_night_adopter"] = cust["post_night_orders"] >= 1

did_rows = []
for label, grp_a, grp_b, name_a, name_b in [
    ("Randomized DiD: free_delivery vs control (day orders/user)", cust[cust["experiment_group"] == "free_delivery"], cust[cust["experiment_group"] == "control"], "free_delivery", "control"),
    ("Observational DiD: night adopters vs non-adopters (selection caveat!)",
     cust[cust["is_night_adopter"]], cust[~cust["is_night_adopter"]], "night_adopter", "non_adopter"),
]:
    diff_d, dlo, dhi, t_d, p_d = welch_ci(grp_a["delta_day"].values, grp_b["delta_day"].values)
    did_rows.append({
        "test": label,
        "group_a": name_a,
        "pre_a": round(grp_a["pre_orders"].mean(), 4),
        "post_a": round(grp_a["post_day_orders"].mean(), 4),
        "delta_a": round(grp_a["delta_day"].mean(), 4),
        "group_b": name_b,
        "pre_b": round(grp_b["pre_orders"].mean(), 4),
        "post_b": round(grp_b["post_day_orders"].mean(), 4),
        "delta_b": round(grp_b["delta_day"].mean(), 4),
        "did_effect": round(diff_d, 4),
        "ci_95": f"[{dlo:.4f}, {dhi:.4f}]",
        "p_value": round(p_d, 4),
    })

did_df = pd.DataFrame(did_rows)
print("\n=== BONUS 1: DAYTIME HALO / CANNIBALIZATION DiD (56d PRE vs 56d POST) ===")
print(did_df.to_string(index=False))

# 7. Bonus: 4-Week Forecast (Launch Weeks 9-12)
future_wks = np.array([9, 10, 11, 12])
lin_orders_4w = (sl_ord.intercept + sl_ord.slope * future_wks).sum()
flat_w5_8_orders_4w = wp[wp["launch_week"] >= 5]["total_night_orders"].mean() * 4
avg_vcm_all = (wp["var_cm_treat"].sum() + wp["var_cm_ctrl"].sum()) / wp["total_night_orders"].sum()
fixed_4w_all = 16 * 28 * 2300.0
fixed_4w_top2 = 8 * 28 * 2300.0

forecast_df = pd.DataFrame([
    {"scenario": "Status quo 50/50 (linear trend W1-8)", "weeks_9_12_orders": round(lin_orders_4w, 0),
     "fixed_store_cost_4w": round(fixed_4w_all, 0), "projected_cm_4w": round(lin_orders_4w * avg_vcm_all - fixed_4w_all, 0)},
    {"scenario": "Status quo 50/50 (W5-8 flat run rate)", "weeks_9_12_orders": round(flat_w5_8_orders_4w, 0),
     "fixed_store_cost_4w": round(fixed_4w_all, 0), "projected_cm_4w": round(flat_w5_8_orders_4w * avg_vcm_all - fixed_4w_all, 0)},
    {"scenario": "All 4 cities @ Rs25 (4w run rate)", "weeks_9_12_orders": round(cf_df["revert_rs25_orders_sn"].sum() * 4 * 28, 0),
     "fixed_store_cost_4w": round(fixed_4w_all, 0), "projected_cm_4w": round(cf_df["revert_rs25_cm_8w"].sum() / 2, 0)},
    {"scenario": "Bengaluru + Mumbai @ Rs25 only (pause GUR/HYD)", "weeks_9_12_orders": round(cf_df[cf_df["city"].isin(["Bengaluru", "Mumbai"])]["revert_rs25_orders_sn"].sum() * 4 * 28, 0),
     "fixed_store_cost_4w": round(fixed_4w_top2, 0), "projected_cm_4w": round(blg_mum / 2, 0)},
])
print("\n=== BONUS 2: 4-WEEK FORECAST (LAUNCH WEEKS 9-12) ===")
print(forecast_df.to_string(index=False))

# 8. Export compact app_data/ for Streamlit Cloud
daily_slice = con.execute("""
    SELECT
        order_date_ist,
        launch_week,
        week_num,
        is_post_launch,
        city_clean,
        experiment_group,
        is_night,
        hour_band,
        COUNT(*) AS orders,
        SUM(gmv) AS gross_gmv,
        SUM(refund_gmv) AS refund_gmv,
        SUM(discount) AS discount,
        SUM(delivery_fee) AS delivery_fee,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders,
        SUM(delivered_minutes) AS delivered_min_sum,
        SUM(promised_minutes) AS promised_min_sum,
        SUM(CASE WHEN is_refunded THEN 1 ELSE 0 END) AS refunded_orders,
        SUM(CASE WHEN promo_code = 'NIGHT15' THEN 1 ELSE 0 END) AS night15_orders
    FROM orders_delivered_clean
    GROUP BY 1,2,3,4,5,6,7,8
    ORDER BY 1,5,6,8
""").fetchdf()

night_repeat_dist = con.execute("""
    WITH c AS (
        SELECT city_clean, experiment_group, customer_id, COUNT(*) AS night_orders
        FROM orders_delivered_clean
        WHERE is_post_launch = TRUE AND is_night = TRUE
        GROUP BY 1,2,3
    )
    SELECT city_clean, experiment_group, night_orders, COUNT(*) AS customers
    FROM c
    GROUP BY 1,2,3
    ORDER BY 1,2,3
""").fetchdf()

store_nights_df = con.execute("SELECT store_id, city, night_date, night_orders, store_night_cost FROM store_nights").fetchdf()
assigned_city_exp = con.execute("""
    SELECT c.city AS city_clean, e.experiment_group, COUNT(*) AS assigned_users
    FROM dim_experiment e JOIN dim_customers c ON e.customer_id = c.customer_id
    GROUP BY 1,2 ORDER BY 1,2
""").fetchdf()

daily_slice.to_parquet(APP_DIR / "daily_slice.parquet", index=False)
store_nights_df.to_parquet(APP_DIR / "store_nights.parquet", index=False)
night_repeat_dist.to_parquet(APP_DIR / "night_repeat_dist.parquet", index=False)
assigned_city_exp.to_parquet(APP_DIR / "assigned_city_exp.parquet", index=False)

wf = pd.read_csv(PROC_DIR / "m1_waterfall.csv")
wf = wf.rename(columns={"rows_removed": "rows_affected"})
wf["action"] = [
    "baseline",
    "converted in place (not dropped)",
    "standardized in place (not dropped)",
    "removed",
    "removed",
    "separated to refunds_clean",
    "excluded (cancelled_clean)",
]
wf = wf[["step", "action", "description", "rows_remaining", "rows_affected"]]
wf.to_csv(APP_DIR / "m1_waterfall.csv", index=False)

bal_df.to_csv(APP_DIR / "m4_balance_check.csv", index=False)
exp_summary.to_csv(APP_DIR / "m4_exp_summary.csv", index=False)
night_guard.to_csv(APP_DIR / "m4_night_guardrails.csv", index=False)
wp.to_csv(APP_DIR / "m4_weekly_exp.csv", index=False)
cf_df.to_csv(APP_DIR / "m4_city_counterfactual.csv", index=False)
did_df.to_csv(APP_DIR / "m4_did_halo.csv", index=False)
forecast_df.to_csv(APP_DIR / "m4_forecast.csv", index=False)

for fname in ["m2_by_hour.csv", "m2_by_city.csv", "m2_by_exp_night.csv", "m2_by_week_night.csv"]:
    shutil.copy2(PROC_DIR / fname, APP_DIR / fname)

# Hard parity checks
assert int(daily_slice["orders"].sum()) == 316981
post_ds = daily_slice[daily_slice["is_post_launch"]]
assert int(post_ds.loc[post_ds["is_night"], "orders"].sum()) == 29343
assert abs(float(store_nights_df["store_night_cost"].sum()) - 2060800.0) < 1e-6

total_kb = sum(f.stat().st_size for f in APP_DIR.iterdir()) / 1024
print(f"\nExported data/app_data/ ({len(list(APP_DIR.iterdir()))} files, {total_kb:.1f} KB total) — parity assertions PASSED.")
con.close()