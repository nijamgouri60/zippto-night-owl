# Zippto Night Owl — Midnight-to-4 AM Delivery Analysis

India AI Open (Round 2) · Data Analyst (Gen AI) Build Round.

Evaluating whether Zippto's midnight-to-4 AM delivery launch (starting 28 Sep 2026 IST across 4 cities) builds profitable habit or burns cash, using a single-source-of-truth **DuckDB + Python + Streamlit** pipeline.

## M1 Snapshot (Cleaned Dataset)
- Raw rows: `340,249`
- UTC timestamps converted to IST (Q11): `102,224`
- City variants canonicalized: `102,359`
- Duplicate `order_id` rows removed (Q10): `3,702`
- Test orders removed (`is_test = TRUE`): `900`
- Refund rows separated & linked via `-R` suffix: `10,005`
- Cancelled orders excluded: `8,661`
- Final cleaned `DELIVERED` orders (Q1): `316,981`

## Structure
- `sql/01_cleaning.sql` — M1 cleaning & reconciliation pipeline (DuckDB SQL)
- `src/00_profile_data.py`, `src/00b_deep_check.py`, `src/00c_deep_check_rest.py` — Raw profiling & edge-case checks
- `src/01_clean_data.py` — Executes cleaning SQL, runs integrity assertions, exports Parquet tables
- `dashboard/` — Live Streamlit dashboard *(upcoming)*
- `report/` — CFO memo (1 page) + full report & charts *(upcoming)*

## Run Locally

    pip install -r requirements.txt
    python src/01_clean_data.py