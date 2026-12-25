# Zippto Night Owl — Midnight-to-4 AM Delivery Analysis

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://iopcemu9s2qesd8yxv8vcq.streamlit.app)

**Live Interactive Dashboard:** https://iopcemu9s2qesd8yxv8vcq.streamlit.app  
**1-Page CFO Memo (PDF):** [`report/zippto_night_owl_cfo_memo.pdf`](report/zippto_night_owl_cfo_memo.pdf) | **Markdown:** [`report/cfo_memo.md`](report/cfo_memo.md)  
**Full Analytical Report (4-page PDF):** [`report/zippto_night_owl_full_report.pdf`](report/zippto_night_owl_full_report.pdf)  
**AI Usage & Verification Log:** [`ai_log.md`](ai_log.md)

## Executive Verdict
**End blanket `free_delivery` immediately, keep Bengaluru and Mumbai open at a ₹25 delivery fee, sunset `NIGHT15`, and pause (or run a capped 2-store consolidation pilot in) Hyderabad and Gurugram.**

Under W5–W8 steady-state rates, that shifts projected 4-week night contribution margin from **−₹3,34,827** (status quo) to **+₹41,628** (**+₹34,672** on the W1–W8 control run rate) — roughly a **₹3.7–3.8L swing every 4 weeks**.

## Headline Findings (16 Weeks · 316,981 Delivered Orders)
| Metric | Result | Context |
| --- | --- | --- |
| Post-launch night orders (00–04 IST) | **29,343** (16.89%) | Out of 173,726 post-launch orders |
| Night contribution margin / order | **−₹21.52** | Total −₹6,31,513 vs +₹97.17 day (Var CM: +₹48.71/ord before ₹20,60,800 fixed store cost) |
| Night AOV (GMV) & repeat rate | **₹475.08** / **85.72%** | Day AOV ₹575.30; 7,687 / 8,968 night users repeated |
| On-time % & refund % GMV | **80.31%** / **2.72%** | 15m night SLA (12.51m avg) vs 10m day (9.12m avg, 66.58%); day refunds 1.81% |
| `free_delivery` lift (8-wk avg vs W8) | **+14.85%** → **−0.03%** | 95% boot CI [10.20%, 19.78%]; novelty decay −4.26 pp/wk (`p = 0.0022`, R² = 0.814) |
| Daytime halo / cannibalization DiD | **+0.0392** day orders/user | Randomized DiD 95% CI [−0.0109, 0.0893], `p = 0.1252` (no significant effect) |

### Key Analytical Takeaways
1. **Novelty decay, not durable growth:** `free_delivery` slid **−61.4 orders/wk** (`p = 0.0017`) while `control` held steady (`+9.8/wk`, `p = 0.2281`). Conversion was flat (21.53% vs 21.18%, `p = 0.377`), while variable CM/assigned user dropped **−30.96%** (₹40.30 → ₹27.82).
2. **City split at ₹25 fee (W5–W8 steady state, 4 stores/city):** Bengaluru (`42.80` vs `37.98` BE → **+₹32,694/4w**) and Mumbai (`37.30` vs `36.05` BE → **+₹8,934/4w**) clear breakeven; Hyderabad (`21.68` vs `35.88` → **−₹1,01,925/4w**) and Gurugram (`21.13` vs `37.48` → **−₹1,12,380/4w**) do not. *(2-store consolidation scenarios assume full demand retention and would likely realize lower profit once radius/ETA drop-off occurs.)*
3. **`NIGHT15` margin drag:** 5,317 night orders used `NIGHT15` (₹59.82 avg discount) with lower AOV (₹472.33 vs ₹475.68), costing ₹69,977 at the 22% cost-sheet formula (₹3,18,078 face value).
4. **Data traps neutralized:** Converted 102,224 UTC rows to IST (skipping drops 5,467 night orders, −18.6%); joined refunds at order level instead of `refund_ts_ist` (naive join overstates night refunded GMV by +36.4%); removed 3,702 duplicate rows.

![Unit Economics Waterfall](report/charts/01_unit_economics_waterfall.png)
![Novelty Decay](report/charts/02_novelty_decay.png)
![City Breakeven](report/charts/03_city_breakeven.png)

## Repository Structure
- `sql/01_cleaning.sql` — DuckDB cleaning pipeline (UTC→IST, dedup, refund separation)
- `sql/12_questions.sql` — SQL answers to Q1–Q12
- `src/00_*.py` — Profiling & diagnostic checks
- `src/01_clean_data.py`, `src/02_unit_economics.py`, `src/03_*.py` — Core ETL, unit economics & Q1–Q12 runner
- `src/04_experiment_and_bonus.py`, `src/04b_deep_readout.py` — SRM/balance checks, Welch/MWU/bootstrap tests, novelty decay, counterfactuals, DiD halo, 4-week forecast, and `data/app_data/` export
- `src/05_generate_report_assets.py` — Generates 5 charts, `cfo_memo.md`, 1-page CFO memo PDF, and 4-page full report PDF
- `data/app_data/` — Compact Parquet/CSV aggregates (18 files, 225.8 KB) powering the deployed dashboard; raw CSVs and local DuckDB remain gitignored
- `dashboard/app.py` — 5-tab interactive Streamlit app with What-If simulator
- `report/` — `q12_results.md`, `cfo_memo.md`, PDFs, and `charts/`

## Reproduce Locally
```bash
git clone https://github.com/nijamgouri60/zippto-night-owl.git
cd zippto-night-owl
pip install -r requirements.txt
streamlit run dashboard/app.py
```

To regenerate PDFs and static charts from `data/app_data/` (after installing `requirements.txt` above):
```bash
pip install matplotlib reportlab
python src/05_generate_report_assets.py
```

*(Full ETL scripts `src/01–04*.py` require placing the raw hackathon CSVs under `data/raw/`, which is gitignored.)*