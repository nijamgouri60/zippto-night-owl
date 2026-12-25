import re
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import findfont, FontProperties
from matplotlib.ft2font import FT2Font
from scipy import stats

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, HRFlowable
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "data" / "app_data"
OUT_DIR = ROOT / "report"
CHART_DIR = OUT_DIR / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)

def setup_fonts():
    reg_path = findfont(FontProperties(family="DejaVu Sans", weight="normal"))
    bold_path = findfont(FontProperties(family="DejaVu Sans", weight="bold"))
    has_inr = 0x20B9 in FT2Font(reg_path).get_charmap()
    try:
        pdfmetrics.registerFont(TTFont("DV", reg_path))
        pdfmetrics.registerFont(TTFont("DV-Bold", bold_path))
        font_reg, font_bold = "DV", "DV-Bold"
    except Exception:
        font_reg, font_bold = "Helvetica", "Helvetica-Bold"
        has_inr = False
    rs = "\u20b9" if has_inr else "Rs "
    return font_reg, font_bold, rs

FONT_REG, FONT_BOLD, RS = setup_fonts()

def fmt_rs(val, decimals=0):
    sign = "\u2212" if val < 0 else ""
    v = abs(val)
    if decimals > 0:
        return f"{sign}{RS}{v:,.{decimals}f}"
    return f"{sign}{RS}{v:,.0f}"

def fmt_rs_signed(val, decimals=0):
    sign = "+" if val > 0 else ("\u2212" if val < 0 else "")
    v = abs(val)
    if decimals > 0:
        return f"{sign}{RS}{v:,.{decimals}f}"
    return f"{sign}{RS}{v:,.0f}"

def count_pdf_pages(path):
    raw = Path(path).read_bytes()
    return len(re.findall(rb"/Type\s*/Page(?![sA-Za-z])", raw))

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.8,
    "ytick.labelsize": 8.8,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
})

NAVY = "#1B2A4A"
BLUE = "#2E6F9E"
TEAL = "#1F8A70"
RED = "#C84B31"
AMBER = "#D98A2B"
SLATE = "#64748B"
LIGHT_BG = "#F1F5F9"
CALLOUT_BG = "#EFF6FF"

daily = pd.read_parquet(APP_DIR / "daily_slice.parquet")
store_nights = pd.read_parquet(APP_DIR / "store_nights.parquet")
repeat_dist = pd.read_parquet(APP_DIR / "night_repeat_dist.parquet")

wf = pd.read_csv(APP_DIR / "m1_waterfall.csv")
m2_hour = pd.read_csv(APP_DIR / "m2_by_hour.csv")
m2_city = pd.read_csv(APP_DIR / "m2_by_city.csv")
bal = pd.read_csv(APP_DIR / "m4_balance_check.csv")
exp_sum = pd.read_csv(APP_DIR / "m4_exp_summary.csv")
guard = pd.read_csv(APP_DIR / "m4_night_guardrails.csv")
wk_exp = pd.read_csv(APP_DIR / "m4_weekly_exp.csv")
city_cf = pd.read_csv(APP_DIR / "m4_city_counterfactual.csv")
did = pd.read_csv(APP_DIR / "m4_did_halo.csv")
forecast = pd.read_csv(APP_DIR / "m4_forecast.csv")
ss_cf = pd.read_csv(APP_DIR / "m4_steadystate_cf.csv")

post = daily[daily["is_post_launch"]].copy()
post_night = post[post["is_night"]]
post_day = post[~post["is_night"]]

tot_16w_orders = int(daily["orders"].sum())
tot_post_orders = int(post["orders"].sum())
n_orders = int(post_night["orders"].sum())
n_share_pct = 100.0 * n_orders / tot_post_orders

n_aov = post_night["gross_gmv"].sum() / n_orders
n_refund_gmv = -post_night["refund_gmv"].sum()
n_refund_pct = 100.0 * n_refund_gmv / post_night["gross_gmv"].sum()
n_refund_ord = int(post_night["refunded_orders"].sum())

store_cost_tot = float(store_nights["store_night_cost"].sum())
zero_store_nights = int((store_nights["night_orders"] == 0).sum())
n_net_rev = post_night["net_revenue"].sum()
n_rider = post_night["rider_cost"].sum()
n_pkg = post_night["packaging_cost"].sum()
n_var_cm_ord = (n_net_rev - n_rider - n_pkg) / n_orders
n_store_ord = store_cost_tot / n_orders
n_full_cm = n_net_rev - n_rider - n_pkg - store_cost_tot
n_cm_ord = n_full_cm / n_orders

rep_tot = int(repeat_dist["customers"].sum())
rep_yes = int(repeat_dist.loc[repeat_dist["night_orders"] >= 2, "customers"].sum())
rep_rate = 100.0 * rep_yes / rep_tot

assert tot_16w_orders == 316981
assert n_orders == 29343
assert abs(store_cost_tot - 2060800.0) < 1e-6

sl_lift = stats.linregress(wk_exp["launch_week"], wk_exp["lift_pct"])

blg_mum_ss4w = float(ss_cf[ss_cf["city"].isin(["Bengaluru", "Mumbai"])]["ss_cm_4w_4st_rs25"].sum())
sq_w58_4w = float(forecast.loc[forecast["scenario"].str.contains("W5-8 flat"), "projected_cm_4w"].iloc[0])
sq_lin_4w = float(forecast.loc[forecast["scenario"].str.contains("linear trend"), "projected_cm_4w"].iloc[0])
all4_rs25_4w = float(forecast.loc[forecast["scenario"].str.contains("All 4 cities"), "projected_cm_4w"].iloc[0])
sel_w18_4w = float(forecast.loc[forecast["scenario"].str.contains("Bengaluru \\+ Mumbai"), "projected_cm_4w"].iloc[0])

# Chart 1: Unit Economics Waterfall
fig, ax = plt.subplots(figsize=(6.8, 3.8))
labels = ["Net\nRevenue", "Rider\nCost", "Packaging\nCost", "Night Store\nCost", "Contribution\nMargin"]
vals = [n_net_rev / n_orders, -n_rider / n_orders, -n_pkg / n_orders, -n_store_ord, n_cm_ord]
bottoms = [0.0, vals[0] + vals[1], vals[0] + vals[1] + vals[2], vals[0] + vals[1] + vals[2] + vals[3], min(0.0, vals[4])]
heights = [abs(v) for v in vals]
bar_colors = [TEAL, RED, RED, "#9B2226", NAVY if vals[4] >= 0 else "#9B2226"]
ax.bar(labels, heights, bottom=bottoms, color=bar_colors, width=0.58, zorder=3)
ax.axhline(0, color="#334155", linewidth=1.0, zorder=2)
running = [vals[0], vals[0] + vals[1], vals[0] + vals[1] + vals[2], vals[0] + vals[1] + vals[2] + vals[3]]
for i, r in enumerate(running):
    ax.plot([i + 0.29, i + 0.71], [r, r], color="#94A3B8", linestyle="--", linewidth=0.9, zorder=1)
for i, (b, h, v) in enumerate(zip(bottoms, heights, vals)):
    y_txt = (b + h + 3.0) if v >= 0 else (b - 4.0)
    va = "bottom" if v >= 0 else "top"
    ax.text(i, y_txt, fmt_rs_signed(v, 2) if 0 < i < 4 else fmt_rs(v, 2),
            ha="center", va=va, fontsize=8.8, fontweight="bold", color="#1E293B")
ax.set_ylim(-42, 136)
ax.set_ylabel(f"{RS} per Night Order")
ax.set_title(f"Night Orders Are +{RS}{n_var_cm_ord:.2f} Variable CM, Then Store Cost Flips Them Negative",
             loc="left", pad=10, color=NAVY)
ax.grid(axis="y", color="#E2E8F0", linewidth=0.7, zorder=0)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.text(0.01, -0.02, f"Source: 29,343 post-launch night orders (W1\u2013W8). Fixed store cost = {fmt_rs(store_cost_tot)} across 896 store-nights.",
         fontsize=7.3, color=SLATE)
fig.savefig(CHART_DIR / "01_unit_economics_waterfall.png", dpi=300, bbox_inches="tight")
plt.close(fig)

# Chart 2: Novelty Decay (2-panel)
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.35), gridspec_kw={"wspace": 0.24})
wks = wk_exp["launch_week"].values
ax1.plot(wks, wk_exp["orders_treat"], marker="o", linewidth=2.2, color=RED, label="free_delivery (slope \u221261.4/wk)")
ax1.plot(wks, wk_exp["orders_ctrl"], marker="s", linewidth=2.2, color=BLUE, label=f"control @ {RS}25 (slope +9.8/wk)")
ax1.set_xticks(wks)
ax1.set_xlabel("Launch Week")
ax1.set_ylabel("Night Orders")
ax1.set_ylim(1450, 2450)
ax1.set_title("Free Delivery Fell to Control Level by Week 8", loc="left", fontsize=10.5, color=NAVY)
ax1.legend(frameon=False, fontsize=8.0, loc="upper right")
ax1.grid(axis="y", color="#E2E8F0", linewidth=0.7)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)

lifts = wk_exp["lift_pct"].values
bcols = [RED if v < 0 else BLUE for v in lifts]
ax2.bar(wks, lifts, color=bcols, width=0.62, zorder=3)
ax2.plot(wks, sl_lift.intercept + sl_lift.slope * wks, color="#0F172A", linestyle="--", linewidth=1.6,
         label=f"Trend: {sl_lift.slope:+.2f} pp/wk (R\u00b2={sl_lift.rvalue**2:.2f})")
ax2.axhline(0, color="#334155", linewidth=0.9, zorder=2)
for x, v in zip(wks, lifts):
    ax2.text(x, v + (1.2 if v >= 0 else -1.6), f"{v:+.1f}%", ha="center",
             va="bottom" if v >= 0 else "top", fontsize=7.6, fontweight="bold", color="#1E293B")
ax2.set_xticks(wks)
ax2.set_xlabel("Launch Week")
ax2.set_ylabel("Lift vs Control (%)")
ax2.set_ylim(-8, 45)
ax2.set_title("Weekly Lift Collapsed (+36.6% W1 \u2192 \u22120.03% W8)", loc="left", fontsize=10.5, color=NAVY)
ax2.legend(frameon=False, fontsize=8.0, loc="upper right")
ax2.grid(axis="y", color="#E2E8F0", linewidth=0.7, zorder=0)
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)
fig.savefig(CHART_DIR / "02_novelty_decay.png", dpi=300, bbox_inches="tight")
plt.close(fig)

# Chart 3: City Breakeven vs Actual & Steady-State
m_cf = city_cf.merge(ss_cf[["city", "ss_ord_sn_rs25_4st"]], on="city")
city_order = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
m_cf["sort_k"] = m_cf["city"].map({c: i for i, c in enumerate(city_order)})
m_cf = m_cf.sort_values("sort_k")

fig, ax = plt.subplots(figsize=(6.8, 3.8))
x = np.arange(len(m_cf))
w = 0.34
ax.bar(x - w/2, m_cf["actual_orders_sn"], width=w, color="#94A3B8", label="Actual 50/50 (W1\u2013W8)", zorder=3)
b2 = ax.bar(x + w/2, m_cf["ss_ord_sn_rs25_4st"], width=w, color=BLUE, label=f"Steady-State @ {RS}25 (W5\u2013W8)", zorder=3)
ax.plot(x, m_cf["be_orders_sn_rs25"], marker="D", markersize=6.5, linewidth=1.6, linestyle=":", color=TEAL,
        label=f"Breakeven @ {RS}25 Fee", zorder=4)
ax.plot(x, m_cf["be_orders_sn_free"], marker="o", markersize=5.5, linewidth=1.6, linestyle=":", color=RED,
        label="Breakeven @ Free Delivery", zorder=4)
for bar in b2:
    h = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2, h + 1.0, f"{h:.1f}", ha="center", va="bottom",
            fontsize=8.0, fontweight="bold", color=NAVY)
ax.set_xticks(x)
ax.set_xticklabels(m_cf["city"].tolist())
ax.set_ylabel("Orders per Store-Night")
ax.set_ylim(0, 74)
ax.set_title(f"Only Bengaluru & Mumbai Clear Breakeven at {RS}25 Fee", loc="left", pad=10, color=NAVY)
ax.legend(frameon=False, fontsize=7.8, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.01))
ax.grid(axis="y", color="#E2E8F0", linewidth=0.7, zorder=0)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.text(0.01, -0.02, f"Source: Store-night cost {RS}2,300/night (4 dark stores/city). City W5\u2013W8 breakeven at {RS}25 is ~35.9\u201338.0 orders/store-night.",
         fontsize=7.3, color=SLATE)
fig.savefig(CHART_DIR / "03_city_breakeven.png", dpi=300, bbox_inches="tight")
plt.close(fig)

# Chart 4: 4-Week Forecast Scenarios
fc_plot = pd.concat([
    forecast[["scenario", "projected_cm_4w"]],
    pd.DataFrame([{"scenario": f"BLR + MUM @ {RS}25 (W5\u2013W8 steady state)", "projected_cm_4w": blg_mum_ss4w}])
], ignore_index=True)
fc_plot["scenario"] = fc_plot["scenario"].str.replace("Rs25", f"{RS}25", regex=False)
fc_plot["scenario"] = fc_plot["scenario"].str.replace("Bengaluru + Mumbai", "BLR + MUM", regex=False)
fc_plot = fc_plot.sort_values("projected_cm_4w", ascending=True)

fig, ax = plt.subplots(figsize=(7.6, 3.6))
colors_fc = [TEAL if v >= 0 else RED for v in fc_plot["projected_cm_4w"]]
ax.barh(fc_plot["scenario"], fc_plot["projected_cm_4w"], color=colors_fc, height=0.58, zorder=3)
ax.axvline(0, color="#334155", linewidth=1.0, zorder=2)
for i, v in enumerate(fc_plot["projected_cm_4w"]):
    pad = 8000 if v >= 0 else -8000
    ha = "left" if v >= 0 else "right"
    ax.text(v + pad, i, fmt_rs_signed(v, 0), va="center", ha=ha, fontsize=8.3, fontweight="bold", color="#1E293B")
ax.set_xlim(-475000, 145000)
ax.set_xlabel(f"Projected 4-Week Contribution Margin ({RS})")
ax.set_title("Only Selective City Rollout Turns Night Owl Profitable", loc="left", pad=10, color=NAVY)
ax.grid(axis="x", color="#E2E8F0", linewidth=0.7, zorder=0)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.savefig(CHART_DIR / "04_forecast_scenarios.png", dpi=300, bbox_inches="tight")
plt.close(fig)

# Chart 5: Lift Decay by City
ss_ord = ss_cf.copy()
ss_ord["sort_k"] = ss_ord["city"].map({c: i for i, c in enumerate(city_order)})
ss_ord = ss_ord.sort_values("sort_k")

fig, ax = plt.subplots(figsize=(6.8, 3.5))
x = np.arange(len(ss_ord))
w = 0.26
ax.bar(x - w, ss_ord["lift_w1_4_pct"], width=w, color=BLUE, label="Weeks 1\u20134", zorder=3)
ax.bar(x, ss_ord["lift_w5_8_pct"], width=w, color=AMBER, label="Weeks 5\u20138", zorder=3)
ax.bar(x + w, ss_ord["lift_w8_pct"], width=w, color=RED, label="Week 8", zorder=3)
ax.axhline(0, color="#334155", linewidth=0.9, zorder=2)
ax.set_xticks(x)
ax.set_xticklabels(ss_ord["city"].tolist())
ax.set_ylabel("Free-Delivery Lift vs Control (%)")
ax.set_title("Novelty Decay Appears in Every City by Week 8", loc="left", pad=10, color=NAVY)
ax.legend(frameon=False, fontsize=8.3, loc="upper right")
ax.grid(axis="y", color="#E2E8F0", linewidth=0.7, zorder=0)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.savefig(CHART_DIR / "05_city_lift_decay.png", dpi=300, bbox_inches="tight")
plt.close(fig)

print("Generated 5 PNG charts in report/charts/")

# Write report/cfo_memo.md
memo_md = f"""# Zippto Night Owl \u2014 CFO Decision Memo

**To:** CFO & Executive Leadership | **From:** Data Analytics | **Date:** 23 December 2026 | **Period:** 16 weeks (8 pre-launch + 8 post-launch, 316,981 delivered orders)

## Recommendation
**Stop blanket `free_delivery` immediately, keep Bengaluru and Mumbai open at a \u20b925 delivery fee, sunset `NIGHT15`, and pause (or run a constrained 2-store pilot in) Hyderabad and Gurugram.** Under W5\u2013W8 steady-state rates, this turns the 4-week night P&L from **\u2212\u20b93,34,827** to **+\u20b941,628** (+\u20b934,672 on the full W1\u2013W8 control run rate) \u2014 a **~\u20b93.7\u20133.8L swing every 4 weeks**.

## Headline Snapshot (Post-Launch, 29,343 Night Orders)
- **Night Share & Economics:** 16.89% of post-launch orders (`29,343 / 173,726`). Unit CM is **\u2212\u20b921.52/order** (total **\u2212\u20b96,31,513**, city sum \u2212\u20b96,31,514 due to rounding) vs **+\u20b997.17** daytime. Variable CM before fixed store cost (`\u20b92,300/store-night`, 896 store-nights = `\u20b920,60,800`) is **+\u20b948.71/order**.
- **Basket, SLA & Quality:** Night AOV is **\u20b9475.08** (vs \u20b9575.30 day); repeat rate is **85.72%** (`7,687 / 8,968`). On-time looks higher at night (**80.31%** vs **66.58%** day), but night uses a **15-min SLA** vs **10-min day** (actual avg: `12.51 min` vs `9.12 min`). Night refunds run **2.72% of GMV** (`1.5\u00d7` day's `1.81%`).

## Three Evidence-Backed Reasons
1. **Free delivery lift is novelty decay, not durable acquisition.** The 8-week headline lift of **+14.85%** (`0.7467` vs `0.6501` night orders/assigned user; 95% bootstrap CI **[10.20%, 19.78%]**, Welch `p = 1.66e-10`) declined **\u22124.26 pp/week** (`p = 0.0022`, `R\u00b2 = 0.814`), collapsing from **+36.57% (W1)** to **\u22120.03% (W8)**. `control` held steady (`+9.8 orders/wk`, `p = 0.2281`) while `free_delivery` dropped (`\u221261.4/wk`, `p = 0.0017`). Conversion was flat (**21.53% vs 21.18%**, `p = 0.377`); variable CM/assigned user fell **\u221230.96%** (`\u20b940.30 \u2192 \u20b927.82`).
2. **Two cities clear breakeven at \u20b925; two stay deeply negative.**
   - **Bengaluru:** `42.80` W5\u2013W8 orders/store-night vs `37.98` breakeven \u2192 **+\u20b932,694 / 4w** (`+\u20b975,430 / 8w` on W1\u2013W8 rates).
   - **Mumbai:** `37.30` vs `36.05` breakeven \u2192 **+\u20b98,934 / 4w** (`\u2212\u20b96,086 / 8w` on W1\u2013W8 rates \u2014 monitor closely).
   - **Hyderabad:** `21.68` vs `35.88` breakeven \u2192 **\u2212\u20b91,01,925 / 4w**.
   - **Gurugram:** `21.13` vs `37.48` breakeven \u2192 **\u2212\u20b91,12,380 / 4w**.
3. **`NIGHT15` erodes margin without lifting basket size.** `5,317` night orders used `NIGHT15` (`\u20b959.82` avg discount), yet AOV was lower (`\u20b9472.33` vs `\u20b9475.68`), cutting variable CM by `\u20b913.80/order` (`\u20b969,977` drag at the 22% take-rate share; `\u20b93,18,078` face value).

## 4-Week Scenario Comparison (Launch Weeks 9\u201312)
| Scenario | Active Stores | Projected 4w Orders | Fixed Cost (4w) | Projected 4w CM |
| --- | :---: | :---: | :---: | :---: |
| Status quo 50/50 (linear trend W1\u2013W8) | 16 | 13,433 | \u20b910,30,400 | **\u2212\u20b93,76,087** |
| Status quo 50/50 (W5\u2013W8 flat run rate) | 16 | 14,280 | \u20b910,30,400 | **\u2212\u20b93,34,827** |
| Revert all 4 cities to \u20b925 (W1\u2013W8 run rate) | 16 | 13,654 | \u20b910,30,400 | **\u2212\u20b91,84,014** |
| **Keep BLR + MUM @ \u20b925 (W1\u2013W8 run rate)** | **8** | **8,886** | **\u20b95,15,200** | **+\u20b934,672** |
| **Keep BLR + MUM @ \u20b925 (W5\u2013W8 steady state)** | **8** | *(steady state)* | **\u20b95,15,200** | **+\u20b941,628** |

## 30-Day Execution Plan & Guardrails
- **Week 1:** Revert `free_delivery` cohort to `\u20b925` fee and sunset `NIGHT15`. Track daily orders/store-night vs breakeven (`38` BLR, `36` MUM).
- **Weeks 2\u20134:** Pause night operations in Hyderabad and Gurugram (or run a 4-week **2-store consolidation pilot** rather than assuming full retention across wider radii).
- **Quality Fix:** Audit night refund root causes (`2.72%` vs `1.81%` day; order-level refund adjustment shifts night CM from `\u2212\u20b921.52` to `\u2212\u20b924.36/order`).

## Data Integrity & Key Caveats
- **Data traps neutralized:** Converted `102,224` UTC rows to IST (skipping misses `5,467` night orders, `\u221218.6%`); joined refunds at order level rather than `refund_ts_ist` (naive timestamps overstate night refunded GMV by `+36.4%`); removed `3,702` duplicates.
- **No daytime cannibalization detected:** Randomized DiD shows `+0.0392` day orders/user (`95% CI [\u22120.0109, 0.0893]`, `p = 0.1252`). Observational adopter DiD (`\u22120.0530`, `p = 0.0889`) is subject to selection bias.
- **Limitations:** Minor covariate imbalance in signup day offset (`+2.95` days, `p = 0.0088`, ~1.5% relative difference); 2-store consolidation scenarios assume full demand retention and would likely realize lower profit once radius/ETA drop-off occurs; forecast assumes stable post-W8 baseline demand and `\u20b92,300` store-night cost.
"""
(OUT_DIR / "cfo_memo.md").write_text(memo_md, encoding="utf-8")
print("Wrote report/cfo_memo.md")

# 1-Page CFO Memo PDF
def build_cfo_memo_pdf(pdf_path):
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=30,
        rightMargin=30,
        topMargin=22,
        bottomMargin=20,
        title="Zippto Night Owl \u2014 CFO Decision Memo",
    )
    W = A4[0] - 60

    s_title = ParagraphStyle("t", fontName=FONT_BOLD, fontSize=15.5, leading=18.5, textColor=colors.white)
    s_sub = ParagraphStyle("sub", fontName=FONT_REG, fontSize=8.0, leading=10.5, textColor=colors.HexColor("#CBD5E1"))
    s_verdict = ParagraphStyle("vd", fontName=FONT_REG, fontSize=8.3, leading=11.5, textColor=colors.HexColor("#0F172A"))
    s_kpi_lbl = ParagraphStyle("kl", fontName=FONT_REG, fontSize=6.8, leading=8.5, textColor=colors.HexColor("#475569"), alignment=1)
    s_kpi_val = ParagraphStyle("kv", fontName=FONT_BOLD, fontSize=11.5, leading=13.5, textColor=colors.HexColor(NAVY), alignment=1)
    s_kpi_sub = ParagraphStyle("ks", fontName=FONT_REG, fontSize=6.6, leading=8.0, textColor=colors.HexColor("#64748B"), alignment=1)
    s_h = ParagraphStyle("h", fontName=FONT_BOLD, fontSize=9.2, leading=11.5, textColor=colors.HexColor(NAVY), spaceBefore=2, spaceAfter=2)
    s_body = ParagraphStyle("b", fontName=FONT_REG, fontSize=7.75, leading=10.3, textColor=colors.HexColor("#1E293B"))
    s_th = ParagraphStyle("th", fontName=FONT_BOLD, fontSize=7.2, leading=8.8, textColor=colors.white, alignment=1)
    s_td = ParagraphStyle("td", fontName=FONT_REG, fontSize=7.1, leading=8.6, textColor=colors.HexColor("#1E293B"), alignment=1)
    s_tdl = ParagraphStyle("tdl", fontName=FONT_REG, fontSize=7.1, leading=8.6, textColor=colors.HexColor("#1E293B"), alignment=0)
    s_tdb = ParagraphStyle("tdb", fontName=FONT_BOLD, fontSize=7.1, leading=8.6, textColor=colors.HexColor("#0F172A"), alignment=1)
    s_foot = ParagraphStyle("ft", fontName=FONT_REG, fontSize=6.6, leading=8.2, textColor=colors.HexColor("#64748B"))

    story = []
    hdr = Table(
        [[Paragraph("ZIPPTO NIGHT OWL \u2014 CFO DECISION MEMO", s_title),
          Paragraph("Midnight-to-4 AM Launch Review<br/>23 Dec 2026 | 16w Data (316,981 Delivered)", s_sub)]],
        colWidths=[W * 0.64, W * 0.36],
    )
    hdr.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(NAVY)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    story.append(hdr)
    story.append(Spacer(1, 7))

    vd = Table(
        [[Paragraph(
            f"<b>DECISION:</b> End blanket <b>free_delivery</b> immediately. Keep <b>Bengaluru + Mumbai open at {RS}25 delivery fee</b>, "
            f"sunset <b>NIGHT15</b>, and pause (or pilot 2-store consolidation in) <b>Hyderabad + Gurugram</b>. "
            f"Expected 4-week night CM swings from <b>\u2212{RS}3,34,827</b> (W5\u2013W8 status quo) to "
            f"<b>+{RS}34,672 to +{RS}41,628</b> \u2014 a ~{RS}3.7\u20133.8L improvement every 4 weeks.",
            s_verdict,
        )]],
        colWidths=[W],
    )
    vd.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(CALLOUT_BG)),
        ("LINEBEFORE", (0, 0), (0, -1), 3.5, colors.HexColor(BLUE)),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#BFDBFE")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(vd)
    story.append(Spacer(1, 7))

    kpis = [
        ("NIGHT CM / ORDER", fmt_rs(n_cm_ord, 2), f"Total {fmt_rs(n_full_cm)} (vs +{RS}97.17 day)"),
        ("NIGHT ORDERS", f"{n_orders:,}", f"{n_share_pct:.2f}% share | AOV {fmt_rs(n_aov, 2)}"),
        ("W8 FREE-DELIVERY LIFT", "\u22120.03%", "+36.57% W1 \u2192 \u22124.26 pp/wk decay"),
        ("REPEAT & REFUND RATE", f"{rep_rate:.2f}%", f"Refund {n_refund_pct:.2f}% GMV (1.5\u00d7 day)"),
    ]
    kpi_row = [
        Table([[Paragraph(lbl, s_kpi_lbl)], [Paragraph(val, s_kpi_val)], [Paragraph(sub, s_kpi_sub)]],
              colWidths=[(W - 18) / 4])
        for lbl, val, sub in kpis
    ]
    kt = Table([kpi_row], colWidths=[W / 4] * 4)
    kt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(LIGHT_BG)),
        ("GRID", (0, 0), (-1, -1), 1.5, colors.white),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(kt)
    story.append(Spacer(1, 8))

    ch_tbl = Table(
        [[Image(str(CHART_DIR / "01_unit_economics_waterfall.png"), width=260, height=145),
          Image(str(CHART_DIR / "03_city_breakeven.png"), width=260, height=145)]],
        colWidths=[W / 2, W / 2],
    )
    ch_tbl.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(ch_tbl)
    story.append(Spacer(1, 7))

    story.append(Paragraph("Why This Decision", s_h))
    bullets = [
        f"<b>1. Free-delivery lift was novelty decay, not durable growth:</b> The 8-week average lift of <b>+14.85%</b> (0.7467 vs 0.6501 orders/user; 95% boot CI [10.20%, 19.78%], Welch p=1.66e-10) fell sharply as free_delivery slid <b>\u221261.4 orders/wk</b> (p=0.0017) while control held steady (+9.8/wk, p=0.2281). Conversion was flat (21.53% vs 21.18%, p=0.377); variable CM/assigned user dropped <b>\u221230.96%</b> ({RS}40.30 \u2192 {RS}27.82).",
        f"<b>2. Store economics split sharply by city:</b> Fixed store-night cost ({RS}2,300/night; {RS}20,60,800 total across 896 store-nights incl. zero-order nights) requires ~36\u201338 orders/store-night at {RS}25 fee (vs ~60\u201363 at free delivery). Only Bengaluru (42.80 W5\u2013W8) and Mumbai (37.30) clear it; Hyderabad (21.68) and Gurugram (21.13) sit far below.",
        f"<b>3. NIGHT15 promo destroys margin without lifting baskets:</b> 5,317 night orders applied NIGHT15 (avg discount {RS}59.82) with no AOV gain ({RS}472.33 vs {RS}475.68 without promo), cutting variable CM by {RS}13.80/order ({RS}69,977 drag at the 22% take-rate share; {RS}3,18,078 face value). Night on-time (80.31% vs 66.58% day) reflects a looser 15-min SLA vs 10-min day (actual avg 12.51m vs 9.12m).",
    ]
    for b in bullets:
        story.append(Paragraph(b, s_body))
        story.append(Spacer(1, 2.5))
    story.append(Spacer(1, 4))

    story.append(Paragraph(f"City Counterfactual &amp; Action Matrix (4 Dark Stores/City, {RS}25 Fee)", s_h))
    ss_map = ss_cf.set_index("city")
    cf_map = city_cf.set_index("city")
    tbl_data = [[
        Paragraph("City", s_th),
        Paragraph("W1\u2013W8 Actual CM", s_th),
        Paragraph(f"W5\u2013W8 Ord / SN<br/>@ {RS}25 Fee", s_th),
        Paragraph(f"Breakeven<br/>@ {RS}25 Fee", s_th),
        Paragraph(f"4w Steady-State<br/>CM @ {RS}25", s_th),
        Paragraph("2-Store Ideal*<br/>(4w, 100% ret.)", s_th),
        Paragraph("Recommended Action", s_th),
    ]]
    actions = {
        "Bengaluru": f"Keep 4 stores @ {RS}25",
        "Mumbai": f"Keep 4 stores @ {RS}25 (monitor)",
        "Hyderabad": "Pause (or 2-store pilot)",
        "Gurugram": "Pause (or 2-store pilot)",
    }
    for c in ["Bengaluru", "Mumbai", "Hyderabad", "Gurugram"]:
        r_ss = ss_map.loc[c]
        r_cf = cf_map.loc[c]
        tbl_data.append([
            Paragraph(f"<b>{c}</b>", s_tdl),
            Paragraph(fmt_rs(r_cf["actual_cm_8w"]), s_td),
            Paragraph(f"{r_ss['ss_ord_sn_rs25_4st']:.2f}", s_tdb),
            Paragraph(f"{r_ss['be_ord_sn_rs25']:.2f}", s_td),
            Paragraph(f"<b>{fmt_rs_signed(r_ss['ss_cm_4w_4st_rs25'])}</b>", s_td),
            Paragraph(fmt_rs_signed(r_ss["ss_cm_4w_2st_rs25_ideal"]), s_td),
            Paragraph(actions[c], s_tdl),
        ])
    t_city = Table(tbl_data, colWidths=[68, 72, 68, 56, 74, 72, W - 410])
    t_city.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(LIGHT_BG)]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.8),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_city)
    story.append(Spacer(1, 7))

    left_box = [
        Paragraph("Recommended 30-Day Rollout", s_h),
        Paragraph(f"\u2022 <b>Week 1:</b> Switch free_delivery users to {RS}25 fee; sunset NIGHT15; track daily BLR/MUM orders vs 38 / 36 breakeven.", s_body),
        Paragraph("\u2022 <b>Weeks 2\u20134:</b> Pause night shifts in HYD/GUR (or run one capped 2-store consolidation pilot before considering closure).", s_body),
        Paragraph(f"\u2022 <b>Quality Fix:</b> Investigate night refund drivers (2.72% vs 1.81% day; refund-adjusted night CM is \u2212{RS}24.36/order).", s_body),
    ]
    right_box = [
        Paragraph("4-Week Outlook (W9\u2013W12)", s_h),
        Paragraph(f"\u2022 Status quo 50/50 (linear trend): <b>{fmt_rs(sq_lin_4w)}</b>", s_body),
        Paragraph(f"\u2022 Status quo 50/50 (W5\u2013W8 flat): <b>{fmt_rs(sq_w58_4w)}</b>", s_body),
        Paragraph(f"\u2022 All 4 cities @ {RS}25 (W1\u2013W8 rate): <b>{fmt_rs(all4_rs25_4w)}</b>", s_body),
        Paragraph(f"\u2022 <b>BLR+MUM @ {RS}25 only: {fmt_rs_signed(sel_w18_4w)} to {fmt_rs_signed(blg_mum_ss4w)}</b>", s_body),
    ]
    two_col = Table([[left_box, right_box]], colWidths=[W * 0.56, W * 0.44])
    two_col.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("LINEAFTER", (0, 0), (0, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(two_col)
    story.append(Spacer(1, 7))

    cav_tbl = Table(
        [[Paragraph(
            "<b>Data Quality &amp; Analytical Caveats:</b> (1) Converted <b>102,224 UTC rows</b> to IST (skipping misses 5,467 night orders, \u221218.6%) and removed <b>3,702 duplicates</b>. "
            "(2) Joined refunds at <b>order level</b> rather than refund_ts_ist (naive timestamps overstate night refunded GMV by +36.4%). "
            "(3) <b>No daytime halo/cannibalization detected:</b> randomized DiD = +0.0392 day orders/user (95% CI [\u22120.0109, 0.0893], p=0.1252); observational adopter DiD (\u22120.0530, p=0.0889) carries selection bias. "
            "(4) Minor imbalance in signup day offset (+2.95 days, p=0.0088, ~1.5% relative difference); SRM (p=0.3389) and city balance (p=0.4925) pass. "
            "(*) 2-store consolidation profit assumes full demand retention; real retention would likely be lower due to wider delivery radii and ETA impact.",
            s_foot,
        )]],
        colWidths=[W],
    )
    cav_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFFBEB")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#FDE68A")),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(cav_tbl)
    story.append(Spacer(1, 3))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#CBD5E1")))
    story.append(Spacer(1, 3))
    story.append(Paragraph(
        "Zippto Night Owl Analysis | Reproducible DuckDB + Python pipeline | Interactive Dashboard &amp; Full Report in repository: github.com/nijamgouri60/zippto-night-owl",
        s_foot,
    ))
    doc.build(story)

memo_pdf_path = OUT_DIR / "zippto_night_owl_cfo_memo.pdf"
build_cfo_memo_pdf(memo_pdf_path)
print(f"Wrote {memo_pdf_path.name} ({count_pdf_pages(memo_pdf_path)} page(s))")

# Full Report PDF (multi-page)
def df_to_rl_table(df, col_widths, font_size=6.8, align_left_cols=(0,)):
    s_th = ParagraphStyle("rth", fontName=FONT_BOLD, fontSize=font_size, leading=font_size + 1.1, textColor=colors.white, alignment=1)
    s_tdc = ParagraphStyle("rtdc", fontName=FONT_REG, fontSize=font_size, leading=font_size + 1.0, textColor=colors.HexColor("#1E293B"), alignment=1)
    s_tdl = ParagraphStyle("rtdl", fontName=FONT_REG, fontSize=font_size, leading=font_size + 1.0, textColor=colors.HexColor("#1E293B"), alignment=0)
    def esc(x):
        return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    rows = [[Paragraph(esc(c.replace("_", " ")), s_th) for c in df.columns]]
    for _, r in df.iterrows():
        row_cells = []
        for idx, c in enumerate(df.columns):
            val = r[c]
            txt = f"{val:,.2f}" if isinstance(val, float) and abs(val) >= 100 else (f"{val:.4f}" if isinstance(val, float) else str(val))
            row_cells.append(Paragraph(esc(txt), s_tdl if idx in align_left_cols else s_tdc))
        rows.append(row_cells)
    t = Table(rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(LIGHT_BG)]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.0),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t

def build_full_report_pdf(pdf_path):
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=34,
        rightMargin=34,
        topMargin=20,
        bottomMargin=20,
        title="Zippto Night Owl \u2014 Full Analytical Report",
    )
    W = A4[0] - 68

    s_title = ParagraphStyle("ftitle", fontName=FONT_BOLD, fontSize=18, leading=22, textColor=colors.white)
    s_sub = ParagraphStyle("fsub", fontName=FONT_REG, fontSize=9.0, leading=12.5, textColor=colors.HexColor("#CBD5E1"))
    s_h1 = ParagraphStyle("fh1", fontName=FONT_BOLD, fontSize=11.0, leading=13, textColor=colors.HexColor(NAVY), spaceBefore=4, spaceAfter=2)
    s_h2 = ParagraphStyle("fh2", fontName=FONT_BOLD, fontSize=8.8, leading=10.5, textColor=colors.HexColor(BLUE), spaceBefore=3, spaceAfter=1.5)
    s_p = ParagraphStyle("fp", fontName=FONT_REG, fontSize=7.6, leading=10.0, textColor=colors.HexColor("#1E293B"), spaceAfter=2)
    s_cap = ParagraphStyle("fcap", fontName=FONT_REG, fontSize=6.6, leading=8.2, textColor=colors.HexColor("#64748B"), spaceAfter=2)

    story = []
    cov = Table(
        [[Paragraph("Zippto Night Owl (00\u201304 IST)<br/>Analytical Report &amp; CFO Readout", s_title)],
         [Paragraph("16-Week Post-Launch Evaluation, Unit Economics, A/B Experiment Readout, DiD Halo Check &amp; 4-Week Forecast<br/>Prepared: 23 December 2026 | Data: 316,981 Delivered Orders | 16 Dark Stores (BLR, MUM, HYD, GUR)", s_sub)]],
        colWidths=[W],
    )
    cov.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(NAVY)),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ("TOPPADDING", (0, 0), (0, 0), 14),
        ("BOTTOMPADDING", (0, 0), (0, 0), 4),
        ("TOPPADDING", (0, 1), (0, 1), 2),
        ("BOTTOMPADDING", (0, 1), (0, 1), 14),
    ]))
    story.append(cov)
    story.append(Spacer(1, 10))

    story.append(Paragraph("1. Executive Summary", s_h1))
    story.append(Paragraph(
        f"Zippto's midnight-to-4 AM (IST) Night Owl pilot delivered <b>29,343 post-launch orders</b> (16.89% of all orders) "
        f"over 8 weeks with strong customer repeat (<b>85.72%</b>), yet lost <b>{fmt_rs(n_full_cm)}</b> in contribution margin "
        f"(<b>{fmt_rs(n_cm_ord, 2)}/order</b> vs <b>+{RS}97.17</b> daytime). The losses stem from three controllable factors: "
        f"(1) a blanket <b>free_delivery</b> subsidy whose lift collapsed from +36.57% in Week 1 to \u22120.03% in Week 8, "
        f"(2) under-utilized night stores in Hyderabad and Gurugram (~21\u201322 orders/store-night vs ~36\u201338 breakeven at {RS}25 fee), "
        f"and (3) the <b>NIGHT15</b> promo cutting variable CM without increasing AOV.",
        s_p,
    ))
    story.append(Paragraph(
        f"<b>Recommended strategy:</b> End blanket free_delivery, revert to a {RS}25 delivery fee, sunset NIGHT15, "
        f"keep Bengaluru and Mumbai open (4 stores each), and pause (or test a capped 2-store pilot in) Hyderabad and Gurugram. "
        f"That swings projected 4-week night CM from <b>{fmt_rs(sq_w58_4w)}</b> (W5\u2013W8 status quo) to "
        f"<b>{fmt_rs_signed(sel_w18_4w)}\u2013{fmt_rs_signed(blg_mum_ss4w)}</b>.",
        s_p,
    ))

    story.append(Paragraph("2. Complete Q1\u2013Q12 SQL Answers (Reconciled to DuckDB Pipeline)", s_h1))
    q_df = pd.DataFrame([
        ["Q1", "Delivered orders after cleaning (16 weeks)", "316,981"],
        ["Q2", "Net GMV by city since launch (ranked)", f"1. BLR {RS}3,21,23,772 | 2. MUM {RS}2,91,64,027 | 3. GUR {RS}1,70,17,373 | 4. HYD {RS}1,68,15,853"],
        ["Q3", "Share of orders since launch at night (00\u201304 IST)", "16.8904% (29,343 / 173,726)"],
        ["Q4", "Average order value (GMV), night vs day", f"Night {RS}475.08 (net {RS}462.16) | Day {RS}575.30 (net {RS}564.89)"],
        ["Q5", "On-time % (<= promised min), night vs day", "Night 80.31% (12.51m vs 15m SLA) | Day 66.58% (9.12m vs 10m SLA)"],
        ["Q6", "Contribution margin / order, night vs day", f"Night {RS}\u221221.52 (refund-adj {RS}\u221224.36) | Day +{RS}97.17 (refund-adj +{RS}94.88)"],
        ["Q7", "City with most negative CM / night order", f"Hyderabad ({RS}\u221252.14), followed by Gurugram ({RS}\u221250.65)"],
        ["Q8", "Night repeat rate (>=2 orders among night users)", "85.7159% (7,687 / 8,968 night customers)"],
        ["Q9", "Refund rate (% of GMV), night vs day", "Night 2.7188% (4.62% orders) | Day 1.8104% (2.99% orders)"],
        ["Q10", "Duplicate order rows removed", "3,702"],
        ["Q11", "Raw rows stamped in UTC", "102,224"],
        ["Q12", "free_delivery lift vs control (orders/user)", "+14.855% (0.746706 vs 0.650129; W8 decayed to \u22120.03%)"],
    ], columns=["Q", "Business Question", "Verified Answer"])
    story.append(df_to_rl_table(q_df, [32, 225, W - 257], font_size=7.0, align_left_cols=(1, 2)))
    story.append(PageBreak())

    # Page 2
    story.append(Paragraph("3. Data Cleaning Waterfall &amp; Timing Traps", s_h1))
    story.append(Paragraph(
        f"Starting from raw order records, the DuckDB pipeline standardized UTC timestamps to IST, cleaned city strings, "
        f"removed 3,702 duplicates, separated refunds into <b>refunds_clean</b>, and excluded cancelled orders to retain "
        f"<b>316,981 delivered orders</b>. Fixed store-night costs were joined across all <b>896 store-nights</b> "
        f"(16 stores \u00d7 56 nights, including {zero_store_nights} zero-order store-nights).",
        s_p,
    ))
    story.append(df_to_rl_table(wf, [32, 118, 225, 76, W - 451], font_size=6.8, align_left_cols=(1, 2)))
    story.append(Spacer(1, 5))
    story.append(Paragraph(
        f"<b>Trap 1 (UTC \u2192 IST):</b> 102,224 raw rows carried UTC timestamps (`Z`). Skipping conversion leaves only 23,876 "
        f"post-launch night orders instead of 29,343 \u2014 silently dropping <b>5,467 orders (\u221218.6%)</b>.<br/>"
        f"<b>Trap 2 (6-hour refund lag):</b> Assigning refunds by <i>refund_ts_ist</i> instead of the originating order timestamp "
        f"puts {RS}5,17,112.52 (1,485 rows) at night instead of the true <b>{RS}3,78,998.28 ({n_refund_ord:,} orders)</b> \u2014 "
        f"overstating night refunded GMV by <b>+36.4%</b> and leaking pre-launch refunds into post-launch.",
        s_p,
    ))

    story.append(Paragraph("4. Unit Economics Deep Dive (Post-Launch)", s_h1))
    story.append(Image(str(CHART_DIR / "01_unit_economics_waterfall.png"), width=315, height=176))
    story.append(Paragraph(
        f"Figure 1: Night orders generate +{RS}{n_var_cm_ord:.2f}/order before fixed store-night costs, but {RS}{n_store_ord:.2f}/order store-night allocation flips total CM to {fmt_rs(n_cm_ord, 2)}/order.",
        s_cap,
    ))

    story.append(Paragraph("4.1 Unit Economics by 4-Hour Band (IST)", s_h2))
    hb_disp = m2_hour[["hour_band", "orders", "avg_gmv", "avg_discount", "avg_deliv_fee", "avg_net_rev", "avg_rider_cost", "avg_store_cost", "cm_per_order"]].copy()
    story.append(df_to_rl_table(hb_disp, [54, 52, 56, 54, 56, 56, 56, 62, W - 446], font_size=6.7, align_left_cols=(0,)))

    story.append(Paragraph("4.2 Unit Economics by City &amp; Period", s_h2))
    mc_disp = m2_city[["city_clean", "period", "orders", "avg_gmv", "avg_net_rev", "avg_rider_cost", "avg_store_cost", "cm_per_order", "total_cm_inr"]].copy()
    story.append(df_to_rl_table(mc_disp, [66, 40, 48, 54, 54, 54, 56, 64, W - 436], font_size=6.7, align_left_cols=(0, 1)))
    story.append(Paragraph(
        f"Note: City totals sum to {RS}\u22126,31,514 vs rounded aggregate {RS}\u22126,31,513 ({RS}1 rounding). NIGHT15 promo was applied on 5,317 night orders "
        f"(avg discount {RS}59.82; AOV {RS}472.33 vs {RS}475.68 without promo), reducing variable CM by {RS}13.80/order ({RS}69,977 drag at the 22% cost-sheet take-rate share; {RS}3,18,078 face value).",
        s_cap,
    ))
    story.append(PageBreak())

    # Page 3
    story.append(Paragraph(f"5. A/B Experiment Readout: Free Delivery vs {RS}25 Fee", s_h1))
    story.append(Paragraph(
        "42,000 customers were assigned 50/50 (<b>21,098 free_delivery</b> vs <b>20,902 control</b>). "
        "SRM passes (\u03c7\u00b2 = 0.9147, p = 0.3389) and city distribution is balanced (\u03c7\u00b2 = 2.4062, p = 0.4925). "
        "Pre-launch orders/user, AOV, on-time rate, and discount all balance (p &gt; 0.08). "
        "One minor covariate imbalance appears in signup day offset (+2.95 days, p = 0.0088, ~1.5% relative difference) and should be monitored in future splits.",
        s_p,
    ))

    story.append(Paragraph("5.1 Pre-Launch Balance Check", s_h2))
    story.append(df_to_rl_table(bal, [175, 92, 92, 82, W - 441], font_size=6.8, align_left_cols=(0,)))

    story.append(Paragraph("5.2 Primary &amp; Secondary Experiment Results", s_h2))
    exp_disp = exp_sum[["metric", "free_delivery", "control", "diff", "pct_lift", "ci_95_diff", "p_value"]].copy()
    story.append(df_to_rl_table(exp_disp, [132, 54, 48, 44, 44, 96, W - 418], font_size=6.5, align_left_cols=(0, 5, 6)))
    story.append(Paragraph(
        "Welch 95% CI on primary diff: [0.0670, 0.1262] (t = 6.391, p = 1.66e-10; Mann-Whitney U p = 1.60e-02). Bootstrap 95% CI on lift: [10.20%, 19.78%] (2,000 resamples).",
        s_cap,
    ))

    story.append(Paragraph("5.3 Novelty Decay Over Launch Weeks 1\u20138", s_h2))
    story.append(Image(str(CHART_DIR / "02_novelty_decay.png"), width=470, height=154))
    story.append(Paragraph(
        "Figure 2: free_delivery orders declined at \u221261.4/wk (p=0.0017, R\u00b2=0.829), while control held steady (+9.8/wk, p=0.2281). "
        "Weekly lift collapsed from +36.57% in W1 to \u22120.03% in W8 (slope \u22124.26 pp/wk, p=0.0022, R\u00b2=0.814). W1\u2013W4 lift: +22.37%; W5\u2013W8 lift: +7.46%.",
        s_cap,
    ))

    story.append(Image(str(CHART_DIR / "05_city_lift_decay.png"), width=295, height=151))
    story.append(Paragraph(
        "Figure 3: Lift decay from Weeks 1\u20134 to Week 8 occurred across all four cities, confirming a platform-wide novelty effect rather than a single-market anomaly.",
        s_cap,
    ))

    story.append(Paragraph("5.4 Night Order-Level Guardrails", s_h2))
    story.append(df_to_rl_table(guard, [68, 50, 48, 48, 48, 52, 52, 54, 48, W - 468], font_size=6.3, align_left_cols=(0,)))
    story.append(PageBreak())

    # Page 4
    story.append(Paragraph("6. Bonus: Daytime Halo / Cannibalization DiD (56d Pre vs 56d Post)", s_h1))
    did_disp = did[["test", "pre_a", "post_a", "delta_a", "pre_b", "post_b", "delta_b", "did_effect", "ci_95", "p_value"]].copy()
    story.append(df_to_rl_table(did_disp, [144, 38, 38, 38, 38, 38, 38, 44, 72, W - 488], font_size=6.2, align_left_cols=(0, 8)))
    story.append(Paragraph(
        "The randomized DiD (free_delivery vs control) detects <b>no statistically significant daytime halo or cannibalization</b> "
        "(+0.0392 day orders/user, 95% CI [\u22120.0109, 0.0893], p = 0.1252). The observational comparison of night adopters vs non-adopters "
        "(\u22120.0530, p = 0.0889) is confounded by self-selection and should not be interpreted causally.",
        s_p,
    ))

    story.append(Paragraph("7. City-Level Counterfactuals &amp; Breakeven Analysis", s_h1))
    story.append(Image(str(CHART_DIR / "03_city_breakeven.png"), width=265, height=148))
    story.append(Paragraph(
        f"Figure 4: At {RS}25 fee, breakeven is ~36\u201338 orders/store-night. Under free delivery, breakeven climbs to ~60\u201363 orders/store-night \u2014 unattainable in any city.",
        s_cap,
    ))

    story.append(Paragraph("7.1 Full 8-Week Counterfactuals (W1\u2013W8 Average Rates)", s_h2))
    cf_disp = city_cf[["city", "lift_pct", "actual_orders_sn", "actual_cm_8w", "be_orders_sn_rs25", "revert_rs25_orders_sn", "revert_rs25_cm_8w", "free_100_cm_8w"]].copy()
    story.append(df_to_rl_table(cf_disp, [66, 52, 66, 72, 62, 68, 72, W - 458], font_size=6.5, align_left_cols=(0,)))

    story.append(Paragraph("7.2 Steady-State 4-Week Counterfactuals (W5\u2013W8 Rates)", s_h2))
    story.append(df_to_rl_table(ss_cf, [66, 62, 62, 56, 68, 62, 74, W - 450], font_size=6.4, align_left_cols=(0,)))
    story.append(Paragraph(
        f"Caveat: The 2-store consolidation column assumes 100% demand retention; real-world retention would likely be lower due to wider delivery radii and higher ETAs. "
        f"Notice Mumbai shifts from \u2212{RS}6,086 (W1\u2013W8 average) to +{RS}8,934/4w (W5\u2013W8 steady state), making it a close watch market.",
        s_cap,
    ))

    story.append(Paragraph("8. 4-Week Forecast (Launch Weeks 9\u201312)", s_h1))
    story.append(Image(str(CHART_DIR / "04_forecast_scenarios.png"), width=308, height=142))
    story.append(Paragraph(
        f"Figure 5: Comparing 4-week P&amp;L scenarios shows only selective city operation (Bengaluru + Mumbai at {RS}25) achieves positive contribution margin.",
        s_cap,
    ))
    story.append(Spacer(1, 3))

    story.append(Paragraph("9. Limitations, Risks &amp; Reproducibility", s_h1))
    story.append(Paragraph(
        f"\u2022 <b>Assumptions:</b> Store-night cost stays {RS}2,300/night/store; rider cost remains {RS}58/night order; W5\u2013W8 control rates represent post-novelty baseline demand.<br/>"
        f"\u2022 <b>What could change the verdict:</b> Lower night rider cost (via batching/routing), higher basket sizes (minimum order value test), or a successful 2-store consolidation pilot retaining &gt;85% of Hyderabad/Gurugram demand.<br/>"
        f"\u2022 <b>Reproducibility:</b> All numbers derive from <i>sql/01_cleaning.sql</i>, <i>sql/12_questions.sql</i>, and <i>src/01\u201305_*.py</i> against DuckDB and exported Parquet/CSV tables in <i>data/app_data/</i> (225.8 KB). Parity assertions verify 316,981 delivered orders, 29,343 night orders, and {RS}20,60,800 store-night cost.",
        s_p,
    ))

    doc.build(story)

full_pdf_path = OUT_DIR / "zippto_night_owl_full_report.pdf"
build_full_report_pdf(full_pdf_path)
print(f"Wrote {full_pdf_path.name} ({count_pdf_pages(full_pdf_path)} page(s))")
print(f"Font used: {FONT_REG} / {FONT_BOLD} | INR glyph supported: {RS != 'Rs '}")