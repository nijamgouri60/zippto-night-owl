import sys
import pandas as pd
import numpy as np
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DATA_DIR = Path("data/raw")
orders = pd.read_csv(DATA_DIR / "orders.csv", low_memory=False)
stores = pd.read_csv(DATA_DIR / "stores.csv")
customers = pd.read_csv(DATA_DIR / "customers.csv")
riders = pd.read_csv(DATA_DIR / "riders.csv")
exp = pd.read_csv(DATA_DIR / "experiment_assignment.csv")

# Parse IST cleanly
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
print("Timestamp parse nulls:", int(orders["ts_ist"].isna().sum()))
print("ts_ist range:", orders["ts_ist"].min(), "->", orders["ts_ist"].max())

# Canonical city map
city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
orders["city_clean"] = orders["city"].str.strip().str.lower().map(city_map)
print("Unmapped cities:", int(orders["city_clean"].isna().sum()))

print("\n=== 1. REFUNDED ROWS DEEP CHECK ===")
ref = orders[orders["status"] == "REFUNDED"]
can = orders[orders["status"] == "CANCELLED"]
deliv = orders[orders["status"] == "DELIVERED"]
print("Sample REFUNDED rows:")
print(ref.head(8)[["order_id","customer_id","store_id","city","created_at","source_system","gmv","discount","delivery_fee","is_test"]].to_string())
print("REFUNDED order_id prefix counts:", ref["order_id"].str[0].value_counts().to_dict())
print("DELIVERED order_id prefix counts:", deliv["order_id"].str[0].value_counts().to_dict())
print("REFUNDED ids matching CANCELLED ids:", len(set(ref["order_id"]) & set(can["order_id"])))
# Check stripped suffix / numeric ID match
ref_base = set(ref["order_id"].str.replace(r"[-_]?R.*$", "", regex=True))
print("REFUNDED base ids matching DELIVERED:", len(ref_base & set(deliv["order_id"])))
# Check match by (customer_id, abs(gmv))
deliv_keys = set(zip(deliv["customer_id"], deliv["gmv"].round(2)))
ref_keys = list(zip(ref["customer_id"], (-ref["gmv"]).round(2)))
print("REFUNDED rows matching a DELIVERED (customer_id, abs(gmv)):", sum(k in deliv_keys for k in ref_keys))
# Check match by (customer_id, ts_ist)
deliv_ct = set(zip(deliv["customer_id"], deliv["ts_ist"]))
ref_ct = list(zip(ref["customer_id"], ref["ts_ist"]))
print("REFUNDED rows matching a DELIVERED (customer_id, ts_ist):", sum(k in deliv_ct for k in ref_ct))
# Check match by (customer_id, store_id, abs(gmv))
deliv_csg = set(zip(deliv["customer_id"], deliv["store_id"], deliv["gmv"].round(2)))
ref_csg = list(zip(ref["customer_id"], ref["store_id"], (-ref["gmv"]).round(2)))
print("REFUNDED rows matching a DELIVERED (customer, store, abs(gmv)):", sum(k in deliv_csg for k in ref_csg))
# Check match by (customer_id, store_id, ts_ist) with same/diff order_id
deliv_cst = set(zip(deliv["customer_id"], deliv["store_id"], deliv["ts_ist"]))
ref_cst = list(zip(ref["customer_id"], ref["store_id"], ref["ts_ist"]))
print("REFUNDED rows matching a DELIVERED (customer, store, ts_ist):", sum(k in deliv_cst for k in ref_cst))
# Check if refund_id starts with R followed by same number as O...
if ref["order_id"].str.startswith("R").any():
    r_as_o = set("O" + ref["order_id"].str[1:])
    print("R->O mapped ids matching DELIVERED:", len(r_as_o & set(deliv["order_id"])))
# Check order_id sequence distribution vs DELIVERED
print("DELIVERED order_id min/max:", deliv["order_id"].min(), "->", deliv["order_id"].max())
print("REFUNDED order_id min/max:", ref["order_id"].min(), "->", ref["order_id"].max())
print("CANCELLED order_id min/max:", can["order_id"].min(), "->", can["order_id"].max())
print("Sample order_id overlap check with exact ts diff for first 3 matched cust+store+gmv:")
d_idx = deliv.set_index(["customer_id", "store_id", "gmv"])
for _, rr in ref.head(200).iterrows():
    key = (rr["customer_id"], rr["store_id"], round(-rr["gmv"], 2))
    if key in d_idx.index:
        print("  REF:", rr["order_id"], rr["ts_ist"], rr["gmv"])
        print("  DEL:", d_idx.loc[[key]][["order_id","ts_ist","gmv"]].to_dict("records")[:2])
        break

print("\n=== 2. DUPLICATES BREAKDOWN ===")
dup_groups = orders[orders["order_id"].duplicated(keep=False)]
print("Unique order_ids appearing >1 time:", dup_groups["order_id"].nunique())
print("Total extra rows by order_id (keep=first):", int(orders["order_id"].duplicated().sum()))
# Check if any duplicate order_id has differing core fields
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
print("Distribution of group sizes:", grp_check["n_rows"].value_counts().to_dict())
if (grp_check["n_ts_ist"] > 1).any():
    sample_id = grp_check[grp_check["n_ts_ist"] > 1].index[0]
    print("Sample diff ts_ist:", orders[orders["order_id"] == sample_id][["order_id","created_at","ts_ist","source_system","status","gmv"]].to_string())

print("\n=== 3. IS_TEST CROSS-TAB ===")
print(pd.crosstab(orders["status"], orders["is_test"], margins=True).to_string())
print("is_test exact dupes:", int(orders[orders["is_test"]].duplicated().sum()))
print("is_test dup order_ids (all):", int(orders.loc[orders["is_test"], "order_id"].isin(orders.loc[~orders["is_test"], "order_id"]).sum()))
print("is_test dup order_ids within test:", int(orders[orders["is_test"]]["order_id"].duplicated().sum()))

print("\n=== 4. CITY CONSISTENCY CHECK ===")
o_s = orders.merge(stores[["store_id", "city", "night_enabled"]], on="store_id", suffixes=("", "_store"))
print("Order city_clean != store city:", int((o_s["city_clean"] != o_s["city_store"]).sum()))
o_c = orders.merge(customers[["customer_id", "city"]], on="customer_id", suffixes=("", "_cust"))
print("Order city_clean != customer city:", int((o_c["city_clean"] != o_c["city_cust"]).sum()))
o_r = orders.merge(riders[["rider_id", "city"]], on="rider_id", suffixes=("", "_rider"))
print("Order city_clean != rider city:", int((o_r["city_clean"] != o_r["city_rider"]).sum()))

print("\n=== 5. DATES, NIGHT FLAG & STORES ===")
dedup = orders.drop_duplicates(subset=["order_id"]).copy()
dedup = dedup[~dedup["is_test"]].merge(stores[["store_id", "night_enabled"]], on="store_id")
dedup["hour_ist"] = dedup["ts_ist"].dt.hour
dedup["date_ist"] = dedup["ts_ist"].dt.date
dedup["is_night"] = dedup["hour_ist"] < 4
dedup["post_launch"] = dedup["ts_ist"] >= pd.Timestamp("2026-09-28 00:00:00")

print("Date range (IST):", dedup["date_ist"].min(), "->", dedup["date_ist"].max())
print("Total days:", dedup["date_ist"].nunique(), "| Post-launch days:", dedup.loc[dedup["post_launch"], "date_ist"].nunique())
print("Post-launch date range:", dedup.loc[dedup["post_launch"], "date_ist"].min(), "->", dedup.loc[dedup["post_launch"], "date_ist"].max())
print("Post-launch exact 04:00:00 count:", int(((dedup["ts_ist"].dt.hour == 4) & (dedup["ts_ist"].dt.minute == 0) & (dedup["ts_ist"].dt.second == 0)).sum()))
print("\nDelivered orders by (post_launch, is_night, status):")
print(pd.crosstab([dedup["post_launch"], dedup["is_night"]], dedup["status"], margins=True).to_string())
print("\nNight orders (post_launch) by night_enabled:")
print(dedup[(dedup["post_launch"]) & (dedup["is_night"]) & (dedup["status"] == "DELIVERED")]["night_enabled"].value_counts(dropna=False).to_dict())
print("Night orders (pre_launch) total:", int(((~dedup["post_launch"]) & (dedup["is_night"]) & (dedup["status"] == "DELIVERED")).sum()))

# Store-nights with 0 orders
ne_stores = stores.loc[stores["night_enabled"], "store_id"].unique()
post_dates = sorted(dedup.loc[dedup["post_launch"], "date_ist"].unique())
active_sn = dedup[(dedup["post_launch"]) & (dedup["is_night"]) & (dedup["status"] == "DELIVERED")].groupby(["store_id", "date_ist"]).size()
print(f"\nNight-enabled stores: {len(ne_stores)} | Post-launch dates: {len(post_dates)} | Total store-nights: {len(ne_stores)*len(post_dates)}")
print("Store-nights with >=1 DELIVERED night order:", len(active_sn), "| Zero-order store-nights:", len(ne_stores)*len(post_dates) - len(active_sn))

# On-time check & Experiment delivery_fee check
deliv_post = dedup[(dedup["post_launch"]) & (dedup["status"] == "DELIVERED")].merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
print("\nDelivered_minutes vs promised_minutes nulls:", int(deliv_post["delivered_minutes"].isna().sum()))
print("Delivery fee by (is_night, experiment_group):")
print(deliv_post.groupby(["is_night", "experiment_group"])["delivery_fee"].agg(["count", "mean", "min", "max"]).to_string())
print("\nPromo code vs discount (DELIVERED post-launch):")
print(deliv_post.groupby(deliv_post["promo_code"].fillna("NONE"))["discount"].agg(["count", "mean", "min", "max"]).to_string())
print("Refunds post-launch count:", int(((dedup["post_launch"]) & (dedup["status"] == "REFUNDED")).sum()))
print("Refunds pre-launch count:", int(((~dedup["post_launch"]) & (dedup["status"] == "REFUNDED")).sum()))
print("Refunds on night vs day (post-launch):", dedup[(dedup["post_launch"]) & (dedup["status"] == "REFUNDED")]["is_night"].value_counts().to_dict())
print("Unmatched customers in exp:", int(deliv_post["experiment_group"].isna().sum()))
print("Distinct hours in raw data:", sorted(dedup["hour_ist"].unique().tolist()))
