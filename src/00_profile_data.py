import sys
from pathlib import Path
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DATA_DIR = Path("data/raw")

print("=== 1. FILES IN data/raw ===")
for f in sorted(DATA_DIR.iterdir()):
    print(f" - {f.name}")

for fname in ["cost_sheet.json", "README.md", "questions.md"]:
    p = DATA_DIR / fname
    if p.exists():
        print(f"\n=== {fname} ===")
        print(p.read_text(encoding="utf-8"))

print("\n=== STORES ===")
stores = pd.read_csv(DATA_DIR / "stores.csv")
print(stores.to_string(index=False))

print("\n=== RIDER COST BY HOUR ===")
print(pd.read_csv(DATA_DIR / "cost_rider_by_hour.csv").to_string(index=False))

print("\n=== ORDERS PROFILE ===")
orders = pd.read_csv(DATA_DIR / "orders.csv", low_memory=False)
print("Raw shape:", orders.shape)
print("Columns & dtypes:\n", orders.dtypes.to_string())
print("\nSample rows:\n", orders.head(3).to_string())

for col in ["city", "status", "source_system", "is_test", "promo_code"]:
    if col in orders.columns:
        print(f"\n--- {col} ---")
        print(orders[col].value_counts(dropna=False).head(30).to_string())

print("\n--- Timestamp / UTC Check ---")
ts_str = orders["created_at"].astype("string")
ends_z = ts_str.str.endswith("Z", na=False)
has_offset = ts_str.str.contains(r"\+00:00|UTC", case=False, na=False)
print("Ends with 'Z':", int(ends_z.sum()))
print("Contains '+00:00' or 'UTC':", int(has_offset.sum()))
if "source_system" in orders.columns:
    print("\nsource_system vs ends_with_Z:")
    print(pd.crosstab(orders["source_system"].fillna("NULL"), ends_z, margins=True).to_string())
    for src, grp in orders.groupby(orders["source_system"].fillna("NULL")):
        print(f"Sample created_at for {src}:", grp["created_at"].head(3).tolist())

print("\n--- Refunds / Numeric Sanity ---")
gmv = pd.to_numeric(orders["gmv"], errors="coerce")
print(pd.crosstab(orders["status"].fillna("NULL"), gmv < 0, margins=True).to_string())
for num_col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
    if num_col in orders.columns:
        s = pd.to_numeric(orders[num_col], errors="coerce")
        print(f"{num_col}: min={s.min()}, max={s.max()}, nulls={int(s.isna().sum())}, neg={int((s < 0).sum())}")

print("\n--- Duplicates ---")
print("Exact full-row duplicates:", int(orders.duplicated().sum()))
print("Duplicate order_id (all rows):", int(orders["order_id"].duplicated().sum()))
non_ref = orders[orders["status"] != "REFUNDED"]
print("Exact duplicates (excl. REFUNDED):", int(non_ref.duplicated().sum()))
print("Duplicate order_id (excl. REFUNDED):", int(non_ref["order_id"].duplicated().sum()))

dup_ids = non_ref.loc[non_ref["order_id"].duplicated(keep=False), "order_id"].head(2).tolist()
if dup_ids:
    print("\nSample duplicate order_id rows (excl. REFUNDED):")
    print(non_ref[non_ref["order_id"].isin(dup_ids)].sort_values("order_id").to_string())

print("\n--- Refund ID Link Check ---")
ref_rows = orders[orders["status"] == "REFUNDED"]
ref_ids = set(ref_rows["order_id"])
deliv_ids = set(orders[orders["status"] == "DELIVERED"]["order_id"])
print("Total REFUNDED rows:", len(ref_rows), "| Unique refund order_ids:", len(ref_ids))
print("Refund order_ids matching a DELIVERED order_id:", len(ref_ids & deliv_ids))
print("Refund order_ids NOT in DELIVERED:", len(ref_ids - deliv_ids))

print("\n--- Missing values in orders.csv ---")
print(orders.isna().sum()[orders.isna().sum() > 0].to_string())

print("\n=== CUSTOMERS, RIDERS & EXPERIMENT ===")
for fname in ["customers.csv", "experiment_assignment.csv", "riders.csv"]:
    df = pd.read_csv(DATA_DIR / fname)
    print(f"\n{fname}: {df.shape} | cols={list(df.columns)} | dup_rows={int(df.duplicated().sum())}")
    if "city" in df.columns:
        print("cities:", df["city"].value_counts(dropna=False).to_dict())
    if "experiment_group" in df.columns:
        print(df["experiment_group"].value_counts(dropna=False).to_string())
        print("unique customer_id:", df["customer_id"].nunique())
        print("assigned_at min/max:", df["assigned_at"].min(), "->", df["assigned_at"].max())
