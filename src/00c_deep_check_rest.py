import sys
import pandas as pd
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DATA_DIR = Path("data/raw")
orders = pd.read_csv(DATA_DIR / "orders.csv", low_memory=False)
stores = pd.read_csv(DATA_DIR / "stores.csv")
customers = pd.read_csv(DATA_DIR / "customers.csv")
riders = pd.read_csv(DATA_DIR / "riders.csv")
exp = pd.read_csv(DATA_DIR / "experiment_assignment.csv")

# Parse IST timestamps
is_utc = orders["created_at"].astype("string").str.endswith("Z", na=False)
ts_ist = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns]")
ts_ist.loc[is_utc] = (
    pd.to_datetime(orders.loc[is_utc, "created_at"], utc=True)
      .dt.tz_convert("Asia/Kolkata")
      .dt.tz_localize(None)
      .astype("datetime64[ns]")
)
ts_ist.loc[~is_utc] = pd.to_datetime(orders.loc[~is_utc, "created_at"])
orders["ts_ist"] = ts_ist
orders["base_order_id"] = orders["order_id"].str.replace(r"-R$", "", regex=True)

city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
orders["city_clean"] = orders["city"].str.strip().str.lower().map(city_map)

print("=== 1. DUPLICATES BREAKDOWN ===")
dup_groups = orders[orders["order_id"].duplicated(keep=False)]
print("Unique order_ids appearing >1 time:", dup_groups["order_id"].nunique())
print("Total extra rows by order_id (keep=first):", int(orders["order_id"].duplicated().sum()))
grp_check = dup_groups.groupby("order_id").agg(
    n_rows=("order_id", "size"),
    n_status=("status", "nunique"),
    n_gmv=("gmv", "nunique"),
    n_cust=("customer_id", "nunique"),
    n_ts_ist=("ts_ist", "nunique"),
    n_city_raw=("city", "nunique"),
    n_city_clean=("city_clean", "nunique"),
    n_src=("source_system", "nunique"),
    n_test=("is_test", "nunique"),
)
print("Duplicate order_ids with >1 distinct value per field:")
for c in grp_check.columns[1:]:
    print(f"  {c}: {int((grp_check[c] > 1).sum())}")
print("Group size counts:", grp_check["n_rows"].value_counts().to_dict())
print("Duplicate extra rows by status:")
print(orders.loc[orders["order_id"].duplicated(keep="first"), "status"].value_counts().to_string())
print("Duplicate extra rows by is_test:")
print(orders.loc[orders["order_id"].duplicated(keep="first"), "is_test"].value_counts().to_string())
if (grp_check["n_ts_ist"] > 1).any():
    sid = grp_check[grp_check["n_ts_ist"] > 1].index[0]
    print("Sample diff ts_ist:\n", orders[orders["order_id"] == sid][["order_id","created_at","ts_ist","source_system","status","gmv"]].to_string())

print("\n=== 2. TEST ORDERS CHECK ===")
print(pd.crosstab(orders["status"], orders["is_test"], margins=True).to_string())
print("order_id starts with 'T' vs is_test:")
print(pd.crosstab(orders["order_id"].str.startswith("T"), orders["is_test"], margins=True).to_string())

print("\n=== 3. REFUND LINKAGE & TIMING ===")
dedup = orders.drop_duplicates(subset=["order_id"], keep="first").copy()
dedup["hour_ist"] = dedup["ts_ist"].dt.hour
dedup["date_ist"] = dedup["ts_ist"].dt.date
dedup["is_night"] = dedup["hour_ist"] < 4
dedup["post_launch"] = dedup["ts_ist"] >= pd.Timestamp("2026-09-28 00:00:00")

deliv_d = dedup[dedup["status"] == "DELIVERED"]
ref_d = dedup[dedup["status"] == "REFUNDED"]
rm = ref_d.merge(
    deliv_d[["order_id", "ts_ist", "gmv", "discount", "delivery_fee", "is_night", "post_launch", "is_test", "city_clean"]],
    left_on="base_order_id", right_on="order_id", suffixes=("_ref", "_ord"), how="left"
)
print("Unique REFUNDED rows:", len(rm), "| Unmatched to DELIVERED:", int(rm["order_id_ord"].isna().sum()))
print("Refund matched to is_test=True order:", int(rm["is_test_ord"].sum()))
print("Refund gmv vs order gmv ratio (min/median/max):",
      round((-rm["gmv_ref"] / rm["gmv_ord"]).min(), 4),
      round((-rm["gmv_ref"] / rm["gmv_ord"]).median(), 4),
      round((-rm["gmv_ref"] / rm["gmv_ord"]).max(), 4))
print("Exact full refunds (abs(ref)==ord):", int(((-rm["gmv_ref"]).round(2) == rm["gmv_ord"].round(2)).sum()))
print("Refund discount!=0:", int((rm["discount_ref"] != 0).sum()), "| delivery_fee!=0:", int((rm["delivery_fee_ref"] != 0).sum()))
diff_hrs = (rm["ts_ist_ref"] - rm["ts_ist_ord"]).dt.total_seconds() / 3600
print("Refund lag hours (min/median/max):", round(diff_hrs.min(), 2), round(diff_hrs.median(), 2), round(diff_hrs.max(), 2))
print("is_night mismatch (ref ts vs ord ts):", int((rm["is_night_ref"] != rm["is_night_ord"]).sum()))
print("post_launch mismatch (ref ts vs ord ts):", int((rm["post_launch_ref"] != rm["post_launch_ord"]).sum()))
print("city_clean mismatch (ref vs ord):", int((rm["city_clean_ref"] != rm["city_clean_ord"]).sum()))
print("Refunds (by ORIGINAL order post_launch x is_night):")
print(pd.crosstab(rm["post_launch_ord"], rm["is_night_ord"], margins=True).to_string())

print("\n=== 4. CITY CONSISTENCY CHECK ===")
o_s = orders.merge(stores[["store_id", "city"]], on="store_id", suffixes=("", "_store"))
print("Order city_clean != store city:", int((o_s["city_clean"] != o_s["city_store"]).sum()))
o_c = orders.merge(customers[["customer_id", "city"]], on="customer_id", suffixes=("", "_cust"))
print("Order city_clean != customer city:", int((o_c["city_clean"] != o_c["city_cust"]).sum()))
o_r = orders.merge(riders[["rider_id", "city"]], on="rider_id", suffixes=("", "_rider"))
print("Order city_clean != rider city:", int((o_r["city_clean"] != o_r["city_rider"]).sum()))

print("\n=== 5. DATES, NIGHTS & BOUNDARY CHECK ===")
clean = dedup[~dedup["is_test"]].merge(stores[["store_id", "night_enabled"]], on="store_id")
clean_deliv = clean[clean["status"] == "DELIVERED"].copy()
print("All non-test DELIVERED orders (16 wks):", len(clean_deliv))
print("Date range (IST):", clean_deliv["date_ist"].min(), "->", clean_deliv["date_ist"].max())
print("Total distinct dates:", clean_deliv["date_ist"].nunique())
print("Post-launch distinct dates:", clean_deliv.loc[clean_deliv["post_launch"], "date_ist"].nunique())
print("First 2 & last 3 dates (total delivered orders, night delivered orders):")
by_d = clean_deliv.groupby("date_ist").agg(total=("order_id", "size"), night=("is_night", "sum"))
print(pd.concat([by_d.head(2), by_d.tail(3)]).to_string())
print("\nPost-launch boundary check (hour 0..5 on 2026-11-22 and 2026-11-23):")
end_sub = clean_deliv[clean_deliv["date_ist"].astype(str) >= "2026-11-22"]
print(pd.crosstab(end_sub["date_ist"], end_sub["hour_ist"]).to_string())
print("\nNight delivery check on 2026-09-27 vs 2026-09-28:")
mid_sub = clean_deliv[clean_deliv["date_ist"].astype(str).isin(["2026-09-27", "2026-09-28", "2026-09-29"])]
print(pd.crosstab(mid_sub["date_ist"], mid_sub["is_night"], margins=True).to_string())
print("\nDelivered orders by (post_launch, is_night):")
print(pd.crosstab(clean_deliv["post_launch"], clean_deliv["is_night"], margins=True).to_string())
print("\nPost-launch night delivered orders by night_enabled:")
print(clean_deliv[(clean_deliv["post_launch"]) & (clean_deliv["is_night"])]["night_enabled"].value_counts(dropna=False).to_dict())
print("Post-launch night delivered orders per city x store_id:")
print(clean_deliv[(clean_deliv["post_launch"]) & (clean_deliv["is_night"])].groupby(["city_clean", "store_id", "night_enabled"]).size().to_string())

print("\n=== 6. STORE-NIGHTS & ZERO-ORDER CHECK ===")
ne_stores = sorted(stores.loc[stores["night_enabled"], "store_id"].unique())
post_dates = sorted(clean_deliv.loc[clean_deliv["post_launch"], "date_ist"].unique())
active_sn = clean_deliv[(clean_deliv["post_launch"]) & (clean_deliv["is_night"])].groupby(["store_id", "date_ist"]).size()
print(f"Night-enabled stores: {len(ne_stores)} | Post-launch dates: {len(post_dates)}")
for d_label, d_list in [("All post_dates", post_dates), ("2026-09-28..2026-11-22 (56 nights)", [d for d in post_dates if str(d) <= "2026-11-22"])]:
    act_in = sum((s, d) in active_sn.index for s in ne_stores for d in d_list)
    print(f"  {d_label}: total_sn={len(ne_stores)*len(d_list)}, active={act_in}, zero={len(ne_stores)*len(d_list)-act_in}")

print("\n=== 7. ON-TIME, FEES, PROMOS & EXPERIMENT ===")
dp = clean_deliv[clean_deliv["post_launch"]].merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
print("Null delivered_minutes in DELIVERED:", int(clean_deliv["delivered_minutes"].isna().sum()))
print("Unmatched experiment_group:", int(dp["experiment_group"].isna().sum()))
print("Exact delivered == promised (post-launch):", int((dp["delivered_minutes"] == dp["promised_minutes"]).sum()))
print("Exact hour 04:00:00 (post-launch):", int(((dp["ts_ist"].dt.hour == 4) & (dp["ts_ist"].dt.minute == 0) & (dp["ts_ist"].dt.second == 0)).sum()))
print("\nDelivery fee by (is_night, experiment_group):")
print(dp.groupby(["is_night", "experiment_group"])["delivery_fee"].agg(["count", "mean", "min", "max"]).to_string())
print("\nPromo code vs discount (post-launch):")
print(dp.groupby(dp["promo_code"].fillna("NONE"))["discount"].agg(["count", "mean", "min", "max"]).to_string())
print("\nPre-launch distinct hours:", sorted(clean_deliv.loc[~clean_deliv["post_launch"], "hour_ist"].unique().tolist()))
print("Post-launch distinct hours:", sorted(clean_deliv.loc[clean_deliv["post_launch"], "hour_ist"].unique().tolist()))
