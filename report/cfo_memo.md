# Zippto Night Owl — CFO Decision Memo

**To:** CFO & Executive Leadership | **From:** Data Analytics | **Date:** 23 December 2026 | **Period:** 16 weeks (8 pre-launch + 8 post-launch, 316,981 delivered orders)

## Recommendation
**Stop blanket `free_delivery` immediately, keep Bengaluru and Mumbai open at a ₹25 delivery fee, sunset `NIGHT15`, and pause (or run a constrained 2-store pilot in) Hyderabad and Gurugram.** Under W5–W8 steady-state rates, this turns the 4-week night P&L from **−₹3,34,827** to **+₹41,628** (+₹34,672 on the full W1–W8 control run rate) — a **~₹3.7–3.8L swing every 4 weeks**.

## Headline Snapshot (Post-Launch, 29,343 Night Orders)
- **Night Share & Economics:** 16.89% of post-launch orders (`29,343 / 173,726`). Unit CM is **−₹21.52/order** (total **−₹6,31,513**, city sum −₹6,31,514 due to rounding) vs **+₹97.17** daytime. Variable CM before fixed store cost (`₹2,300/store-night`, 896 store-nights = `₹20,60,800`) is **+₹48.71/order**.
- **Basket, SLA & Quality:** Night AOV is **₹475.08** (vs ₹575.30 day); repeat rate is **85.72%** (`7,687 / 8,968`). On-time looks higher at night (**80.31%** vs **66.58%** day), but night uses a **15-min SLA** vs **10-min day** (actual avg: `12.51 min` vs `9.12 min`). Night refunds run **2.72% of GMV** (`1.5×` day's `1.81%`).

## Three Evidence-Backed Reasons
1. **Free delivery lift is novelty decay, not durable acquisition.** The 8-week headline lift of **+14.85%** (`0.7467` vs `0.6501` night orders/assigned user; 95% bootstrap CI **[10.20%, 19.78%]**, Welch `p = 1.66e-10`) declined **−4.26 pp/week** (`p = 0.0022`, `R² = 0.814`), collapsing from **+36.57% (W1)** to **−0.03% (W8)**. `control` held steady (`+9.8 orders/wk`, `p = 0.2281`) while `free_delivery` dropped (`−61.4/wk`, `p = 0.0017`). Conversion was flat (**21.53% vs 21.18%**, `p = 0.377`); variable CM/assigned user fell **−30.96%** (`₹40.30 → ₹27.82`).
2. **Two cities clear breakeven at ₹25; two stay deeply negative.**
   - **Bengaluru:** `42.80` W5–W8 orders/store-night vs `37.98` breakeven → **+₹32,694 / 4w** (`+₹75,430 / 8w` on W1–W8 rates).
   - **Mumbai:** `37.30` vs `36.05` breakeven → **+₹8,934 / 4w** (`−₹6,086 / 8w` on W1–W8 rates — monitor closely).
   - **Hyderabad:** `21.68` vs `35.88` breakeven → **−₹1,01,925 / 4w**.
   - **Gurugram:** `21.13` vs `37.48` breakeven → **−₹1,12,380 / 4w**.
3. **`NIGHT15` erodes margin without lifting basket size.** `5,317` night orders used `NIGHT15` (`₹59.82` avg discount), yet AOV was lower (`₹472.33` vs `₹475.68`), cutting variable CM by `₹13.80/order` (`₹69,977` drag at the 22% take-rate share; `₹3,18,078` face value).

## 4-Week Scenario Comparison (Launch Weeks 9–12)
| Scenario | Active Stores | Projected 4w Orders | Fixed Cost (4w) | Projected 4w CM |
| --- | :---: | :---: | :---: | :---: |
| Status quo 50/50 (linear trend W1–W8) | 16 | 13,433 | ₹10,30,400 | **−₹3,76,087** |
| Status quo 50/50 (W5–W8 flat run rate) | 16 | 14,280 | ₹10,30,400 | **−₹3,34,827** |
| Revert all 4 cities to ₹25 (W1–W8 run rate) | 16 | 13,654 | ₹10,30,400 | **−₹1,84,014** |
| **Keep BLR + MUM @ ₹25 (W1–W8 run rate)** | **8** | **8,886** | **₹5,15,200** | **+₹34,672** |
| **Keep BLR + MUM @ ₹25 (W5–W8 steady state)** | **8** | *(steady state)* | **₹5,15,200** | **+₹41,628** |

## 30-Day Execution Plan & Guardrails
- **Week 1:** Revert `free_delivery` cohort to `₹25` fee and sunset `NIGHT15`. Track daily orders/store-night vs breakeven (`38` BLR, `36` MUM).
- **Weeks 2–4:** Pause night operations in Hyderabad and Gurugram (or run a 4-week **2-store consolidation pilot** rather than assuming full retention across wider radii).
- **Quality Fix:** Audit night refund root causes (`2.72%` vs `1.81%` day; order-level refund adjustment shifts night CM from `−₹21.52` to `−₹24.36/order`).

## Data Integrity & Key Caveats
- **Data traps neutralized:** Converted `102,224` UTC rows to IST (skipping misses `5,467` night orders, `−18.6%`); joined refunds at order level rather than `refund_ts_ist` (naive timestamps overstate night refunded GMV by `+36.4%`); removed `3,702` duplicates.
- **No daytime cannibalization detected:** Randomized DiD shows `+0.0392` day orders/user (`95% CI [−0.0109, 0.0893]`, `p = 0.1252`). Observational adopter DiD (`−0.0530`, `p = 0.0889`) is subject to selection bias.
- **Limitations:** Minor covariate imbalance in signup day offset (`+2.95` days, `p = 0.0088`, ~1.5% relative difference); 2-store consolidation scenarios assume full demand retention and would likely realize lower profit once radius/ETA drop-off occurs; forecast assumes stable post-W8 baseline demand and `₹2,300` store-night cost.
