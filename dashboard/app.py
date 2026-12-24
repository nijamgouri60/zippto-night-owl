from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl — Analysis",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_DIR = Path(__file__).resolve().parent.parent / "data" / "app_data"

@st.cache_data
def load_data():
    daily = pd.read_parquet(APP_DIR / "daily_slice.parquet")
    daily["order_date_ist"] = pd.to_datetime(daily["order_date_ist"])
    store_nights = pd.read_parquet(APP_DIR / "store_nights.parquet")
    store_nights["night_date"] = pd.to_datetime(store_nights["night_date"])
    repeat_dist = pd.read_parquet(APP_DIR / "night_repeat_dist.parquet")
    assigned = pd.read_parquet(APP_DIR / "assigned_city_exp.parquet")

    tables = {
        "waterfall": pd.read_csv(APP_DIR / "m1_waterfall.csv"),
        "m2_hour": pd.read_csv(APP_DIR / "m2_by_hour.csv"),
        "m2_city": pd.read_csv(APP_DIR / "m2_by_city.csv"),
        "m2_exp": pd.read_csv(APP_DIR / "m2_by_exp_night.csv"),
        "m2_week": pd.read_csv(APP_DIR / "m2_by_week_night.csv"),
        "bal": pd.read_csv(APP_DIR / "m4_balance_check.csv"),
        "exp_sum": pd.read_csv(APP_DIR / "m4_exp_summary.csv"),
        "guard": pd.read_csv(APP_DIR / "m4_night_guardrails.csv"),
        "wk_exp": pd.read_csv(APP_DIR / "m4_weekly_exp.csv"),
        "city_cf": pd.read_csv(APP_DIR / "m4_city_counterfactual.csv"),
        "did": pd.read_csv(APP_DIR / "m4_did_halo.csv"),
        "forecast": pd.read_csv(APP_DIR / "m4_forecast.csv"),
        "city_decay": pd.read_csv(APP_DIR / "m4_city_weekly_decay.csv"),
        "ss_cf": pd.read_csv(APP_DIR / "m4_steadystate_cf.csv"),
    }
    return daily, store_nights, repeat_dist, assigned, tables

def fmt_inr(val, decimals=0):
    sign = "-" if val < 0 else ""
    v = abs(val)
    if decimals > 0:
        return f"{sign}₹{v:,.{decimals}f}"
    return f"{sign}₹{v:,.0f}"

daily, store_nights, repeat_dist, assigned, T = load_data()

all_cities = sorted(daily["city_clean"].unique().tolist())
all_groups = ["free_delivery", "control"]

# Sidebar Filters
st.sidebar.title("🦉 Filters")
st.sidebar.caption("Applies to KPIs, Unit Economics, and filtered charts. Experiment/Forecast tables remain full-sample for statistical integrity.")
sel_cities = st.sidebar.multiselect("Cities", all_cities, default=all_cities)
sel_groups = st.sidebar.multiselect("Experiment Groups", all_groups, default=all_groups)
wk_lo, wk_hi = st.sidebar.slider("Post-Launch Weeks", 1, 8, (1, 8))

if not sel_cities or not sel_groups:
    st.warning("Select at least one city and one experiment group in the sidebar.")
    st.stop()

# Filter post-launch slice
post = daily[
    (daily["is_post_launch"])
    & (daily["city_clean"].isin(sel_cities))
    & (daily["experiment_group"].isin(sel_groups))
    & (daily["launch_week"].between(wk_lo, wk_hi))
].copy()

valid_dates = post["order_date_ist"].unique()

# Allocate store-night cost pro-rata across night orders on the same city-date (exact parity with M2/Q6)
city_day_totals = (
    daily[
        (daily["is_post_launch"])
        & (daily["is_night"])
        & (daily["city_clean"].isin(sel_cities))
        & (daily["launch_week"].between(wk_lo, wk_hi))
    ]
    .groupby(["city_clean", "order_date_ist"], as_index=False)["orders"]
    .sum()
    .rename(columns={"orders": "city_day_orders"})
)
sn_filt = store_nights[
    (store_nights["city"].isin(sel_cities))
    & (store_nights["night_date"].isin(valid_dates))
].copy()
sn_city_day = (
    sn_filt.groupby(["city", "night_date"], as_index=False)["store_night_cost"]
    .sum()
    .rename(columns={"city": "city_clean", "night_date": "order_date_ist"})
)
night = post[post["is_night"]].merge(
    city_day_totals, on=["city_clean", "order_date_ist"], how="left"
).merge(
    sn_city_day, on=["city_clean", "order_date_ist"], how="left"
)
night["store_night_cost"] = night["store_night_cost"].fillna(0.0)
night["alloc_store_cost"] = np.where(
    night["city_day_orders"] > 0,
    night["store_night_cost"] * (night["orders"] / night["city_day_orders"]),
    0.0,
)
day = post[~post["is_night"]].copy()
day["alloc_store_cost"] = 0.0

# Aggregate KPIs
tot_orders = int(post["orders"].sum())
n_orders = int(night["orders"].sum())
d_orders = int(day["orders"].sum())
n_share = 100.0 * n_orders / tot_orders if tot_orders else 0.0
n_aov = night["gross_gmv"].sum() / n_orders if n_orders else 0.0
d_aov = day["gross_gmv"].sum() / d_orders if d_orders else 0.0
n_ontime = 100.0 * night["on_time_orders"].sum() / n_orders if n_orders else 0.0
d_ontime = 100.0 * day["on_time_orders"].sum() / d_orders if d_orders else 0.0
n_deliv_min = night["delivered_min_sum"].sum() / n_orders if n_orders else 0.0
n_refund_pct = 100.0 * (-night["refund_gmv"].sum()) / night["gross_gmv"].sum() if night["gross_gmv"].sum() else 0.0

n_net_rev = night["net_revenue"].sum()
n_rider = night["rider_cost"].sum()
n_pkg = night["packaging_cost"].sum()
n_store = night["alloc_store_cost"].sum()
n_var_cm = n_net_rev - n_rider - n_pkg
n_full_cm = n_var_cm - n_store
n_cm_ord = n_full_cm / n_orders if n_orders else 0.0

rep_f = repeat_dist[
    (repeat_dist["city_clean"].isin(sel_cities))
    & (repeat_dist["experiment_group"].isin(sel_groups))
]
rep_cust = int(rep_f["customers"].sum())
rep_repeat = int(rep_f.loc[rep_f["night_orders"] >= 2, "customers"].sum())
rep_rate = 100.0 * rep_repeat / rep_cust if rep_cust else 0.0

st.title("🦉 Zippto Night Owl — Midnight-to-4 AM Delivery Analysis")
st.caption("16-week operational & experiment readout · 316,981 delivered orders · 29,343 post-launch night orders · 16 dark stores across Bengaluru, Mumbai, Hyderabad, and Gurugram")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Executive Summary",
    "Unit Economics",
    "Experiment & Novelty",
    "City Strategy & Forecast",
    "Data Quality & Traps",
])

# ================= TAB 1: EXECUTIVE SUMMARY =================
with tab1:
    st.info(
        "**CFO Recommendation:** End blanket `free_delivery` immediately. Keep **Bengaluru + Mumbai at ₹25 delivery fee** "
        "and **pause (or pilot 2-store consolidation in) Hyderabad + Gurugram**. "
        "That shifts 4-week contribution margin from **−₹3,34,827** (W5–W8 status quo) to **+₹34,672 to +₹41,628**."
    )

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Night Orders", f"{n_orders:,}", f"{n_share:.2f}% of orders", delta_color="off")
    k2.metric("Night CM / Order", fmt_inr(n_cm_ord, 2), f"Total {fmt_inr(n_full_cm)}", delta_color="off")
    k3.metric("Night AOV (GMV)", fmt_inr(n_aov, 2), f"vs {fmt_inr(d_aov, 2)} day", delta_color="off")
    k4.metric("Night On-Time %", f"{n_ontime:.2f}%", f"{n_deliv_min:.2f}m avg (15m)", delta_color="off")
    k5.metric("Night Refund % GMV", f"{n_refund_pct:.2f}%", "vs 1.81% day", delta_color="off")
    k6.metric("Night Repeat Rate*", f"{rep_rate:.2f}%", f"{rep_repeat:,} / {rep_cust:,} users", delta_color="off")
    st.caption("*Repeat rate is calculated across the full 8-week post-launch period for the selected cities/groups. Night on-time uses a 15-min SLA vs 10-min day SLA (avg actual: 12.51m night vs 9.12m day full sample).")

    c_left, c_right = st.columns(2)
    with c_left:
        wk_grp = night.groupby(["launch_week", "experiment_group"], as_index=False)["orders"].sum()
        fig_wk = px.line(
            wk_grp,
            x="launch_week",
            y="orders",
            color="experiment_group",
            markers=True,
            title="Weekly Night Orders by Experiment Group (Novelty Decay)",
            color_discrete_map={"free_delivery": "#E45756", "control": "#4C78A8"},
            labels={"launch_week": "Launch Week", "orders": "Night Orders", "experiment_group": "Group"},
        )
        fig_wk.update_xaxes(dtick=1)
        st.plotly_chart(fig_wk, width="stretch")

    with c_right:
        city_cm = (
            night.groupby("city_clean", as_index=False)
            .agg(
                orders=("orders", "sum"),
                net_rev=("net_revenue", "sum"),
                rider=("rider_cost", "sum"),
                pkg=("packaging_cost", "sum"),
                store=("alloc_store_cost", "sum"),
            )
        )
        city_cm["cm_per_order"] = (
            city_cm["net_rev"] - city_cm["rider"] - city_cm["pkg"] - city_cm["store"]
        ) / city_cm["orders"]
        city_cm = city_cm.sort_values("cm_per_order")
        fig_city = px.bar(
            city_cm,
            x="city_clean",
            y="cm_per_order",
            color="cm_per_order",
            color_continuous_scale="RdYlGn",
            color_continuous_midpoint=0,
            text=city_cm["cm_per_order"].map(lambda v: fmt_inr(v, 2)),
            title="Night Contribution Margin / Order by City (Filtered)",
            labels={"city_clean": "City", "cm_per_order": "CM / Night Order (₹)"},
        )
        fig_city.add_hline(y=0, line_dash="dash", line_color="#333333")
        fig_city.update_traces(textposition="outside")
        fig_city.update_layout(coloraxis_showscale=False)
        st.plotly_chart(fig_city, width="stretch")

    st.subheader("Three Decisions Backing the Verdict")
    b1, b2, b3 = st.columns(3)
    with b1:
        st.markdown("**1. Cut `free_delivery`**")
        st.write(
            "Overall lift was +14.85%, yet lift decayed **−4.26 pp/week** "
            "(+36.57% in W1 → **−0.03% in W8**). Conversion was flat (21.53% vs 21.18%, p=0.38), "
            "while variable CM/assigned user fell **30.96%** (₹40.30 → ₹27.82)."
        )
    with b2:
        st.markdown("**2. Split Cities at ₹25 Fee**")
        st.write(
            "Under W5–W8 steady-state rates at ₹25 fee (4 stores/city), **Bengaluru (+₹32,694 / 4w)** "
            "and **Mumbai (+₹8,934 / 4w)** clear breakeven (~36–38 orders/store-night). "
            "**Hyderabad (−₹1,01,925)** and **Gurugram (−₹1,12,380)** remain deeply negative."
        )
    with b3:
        st.markdown("**3. Sunset `NIGHT15` Promo**")
        st.write(
            "5,317 night orders used `NIGHT15` (₹59.82 avg discount) with no AOV gain "
            "(₹472.33 vs ₹475.68 without promo), cutting variable CM by ₹13.80/order "
            "(₹69,977 drag at the 22% take-rate share; ₹3,18,078 face value)."
        )

# ================= TAB 2: UNIT ECONOMICS =================
with tab2:
    st.subheader("Night Margin Build-Up per Order (Filtered)")
    if n_orders > 0:
        wf_vals = [
            n_net_rev / n_orders,
            -n_rider / n_orders,
            -n_pkg / n_orders,
            -n_store / n_orders,
            n_cm_ord,
        ]
        fig_wf = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=["relative", "relative", "relative", "relative", "total"],
                x=["Net Revenue", "Rider Cost", "Packaging Cost", "Night Store Cost", "Contribution Margin"],
                y=wf_vals,
                text=[fmt_inr(v, 2) for v in wf_vals],
                textposition="outside",
                increasing={"marker": {"color": "#2E9F6E"}},
                decreasing={"marker": {"color": "#E45756"}},
                totals={"marker": {"color": "#4C78A8" if n_cm_ord >= 0 else "#B22222"}},
            )
        )
        fig_wf.update_layout(
            title=f"Per-Order Unit Economics Bridge ({n_orders:,} night orders; Var CM before store cost = {fmt_inr(n_var_cm / n_orders, 2)})",
            yaxis_title="₹ per Order",
            showlegend=False,
        )
        st.plotly_chart(fig_wf, width="stretch")
        if len(sel_groups) == 1:
            st.caption("Note: When viewing a single experiment arm, fixed store-night cost (₹2,300/store-night) is allocated pro-rata by night order volume across groups on the same city-date.")

    u1, u2 = st.columns(2)
    with u1:
        hb_store = night[["order_date_ist", "city_clean", "experiment_group", "hour_band", "alloc_store_cost"]]
        hb = post.merge(
            hb_store,
            on=["order_date_ist", "city_clean", "experiment_group", "hour_band"],
            how="left",
        )
        hb["alloc_store_cost"] = hb["alloc_store_cost"].fillna(0.0)
        hb_agg = hb.groupby("hour_band", as_index=False).agg(
            orders=("orders", "sum"),
            net_rev=("net_revenue", "sum"),
            rider=("rider_cost", "sum"),
            pkg=("packaging_cost", "sum"),
            store=("alloc_store_cost", "sum"),
        )
        hb_agg["cm_per_order"] = (hb_agg["net_rev"] - hb_agg["rider"] - hb_agg["pkg"] - hb_agg["store"]) / hb_agg["orders"]
        hb_agg = hb_agg.sort_values("hour_band")
        fig_hb = px.bar(
            hb_agg,
            x="hour_band",
            y="cm_per_order",
            color="cm_per_order",
            color_continuous_scale="RdYlGn",
            color_continuous_midpoint=0,
            text=hb_agg["cm_per_order"].map(lambda v: fmt_inr(v, 2)),
            title="Contribution Margin / Order by 4-Hour Band (IST)",
            labels={"hour_band": "Hour Band (IST)", "cm_per_order": "CM / Order (₹)"},
        )
        fig_hb.add_hline(y=0, line_dash="dash", line_color="#333333")
        fig_hb.update_traces(textposition="outside")
        fig_hb.update_layout(coloraxis_showscale=False)
        st.plotly_chart(fig_hb, width="stretch")

    with u2:
        st.markdown("**Post-Launch Night Unit Economics by Week (Full Sample)**")
        st.dataframe(T["m2_week"], width="stretch", hide_index=True)

    st.subheader("City × Period Breakdown (Full Sample M2)")
    st.dataframe(T["m2_city"], width="stretch", hide_index=True)

    st.subheader("Night Economics by Experiment Arm (Full Sample M2)")
    st.dataframe(T["m2_exp"], width="stretch", hide_index=True)

# ================= TAB 3: EXPERIMENT & NOVELTY =================
with tab3:
    st.warning(
        "**Headline Trap:** `free_delivery` looks like a **+14.85% winner** (95% boot CI: **[10.20%, 19.78%]**, Welch p = 1.66e-10) "
        "on the 8-week average — **but the lift collapsed from +36.57% in W1 to −0.03% in W8** "
        "(slope −4.26 pp/week, p = 0.0022, R² = 0.814). Control demand held steady (+9.8 orders/wk, p = 0.23) "
        "while `free_delivery` fell (−61.4 orders/wk, p = 0.0017)."
    )

    e1, e2 = st.columns(2)
    with e1:
        wk_e = T["wk_exp"].copy()
        coeffs = np.polyfit(wk_e["launch_week"], wk_e["lift_pct"], 1)
        wk_e["trend"] = coeffs[0] * wk_e["launch_week"] + coeffs[1]
        fig_lift = go.Figure()
        fig_lift.add_trace(go.Bar(
            x=wk_e["launch_week"], y=wk_e["lift_pct"],
            name="Weekly Lift %", marker_color=["#E45756" if v < 0 else "#4C78A8" for v in wk_e["lift_pct"]],
            text=wk_e["lift_pct"].map(lambda v: f"{v:+.1f}%"), textposition="outside",
        ))
        fig_lift.add_trace(go.Scatter(
            x=wk_e["launch_week"], y=wk_e["trend"],
            mode="lines", name=f"Linear Trend ({coeffs[0]:+.2f} pp/wk)",
            line={"color": "#111111", "dash": "dash", "width": 2},
        ))
        fig_lift.add_hline(y=0, line_color="#444444")
        fig_lift.update_layout(
            title="Weekly Free-Delivery Lift vs Control (Orders / Assigned User)",
            xaxis_title="Launch Week", yaxis_title="Lift (%)",
            xaxis={"dtick": 1},
        )
        st.plotly_chart(fig_lift, width="stretch")

    with e2:
        ss = T["ss_cf"].copy()
        ss_melt = ss.melt(
            id_vars="city",
            value_vars=["lift_w1_4_pct", "lift_w5_8_pct", "lift_w8_pct"],
            var_name="window",
            value_name="lift_pct",
        )
        label_map = {"lift_w1_4_pct": "Weeks 1–4", "lift_w5_8_pct": "Weeks 5–8", "lift_w8_pct": "Week 8"}
        ss_melt["window"] = ss_melt["window"].map(label_map)
        fig_cd = px.bar(
            ss_melt, x="city", y="lift_pct", color="window", barmode="group",
            title="Lift Decay by City (W1–4 → W5–8 → W8)",
            labels={"city": "City", "lift_pct": "Lift vs Control (%)", "window": "Window"},
        )
        fig_cd.add_hline(y=0, line_dash="dash", line_color="#333333")
        st.plotly_chart(fig_cd, width="stretch")

    st.subheader("Primary & Secondary Experiment Metrics (42,000 Assigned Users)")
    st.dataframe(T["exp_sum"], width="stretch", hide_index=True)

    c_bal, c_grd = st.columns(2)
    with c_bal:
        st.markdown("**SRM & Pre-Launch Balance Check**")
        st.caption("SRM (50/50): 21,098 vs 20,902 (χ² = 0.91, p = 0.3389). City balance χ² = 2.41, p = 0.4925. Minor covariate imbalance: signup day offset differs by +2.95 days (p = 0.0088, ~1.5% relative difference).")
        st.dataframe(T["bal"], width="stretch", hide_index=True)
    with c_grd:
        st.markdown("**Night Order-Level Guardrails**")
        st.dataframe(T["guard"], width="stretch", hide_index=True)

    st.subheader("Bonus: Daytime Halo / Cannibalization DiD (56d Pre vs 56d Post)")
    st.dataframe(T["did"], width="stretch", hide_index=True)
    st.caption("Randomized DiD shows no statistically significant daytime halo or cannibalization (+0.0392 orders/user, 95% CI [-0.0109, 0.0893], p = 0.1252). Observational night-adopter DiD (−0.0530, p = 0.0889) suffers from self-selection and should not be treated as causal.")

# ================= TAB 4: CITY STRATEGY & FORECAST =================
with tab4:
    st.subheader("Breakeven Volume vs Actual & Steady-State Counterfactual (Orders / Store-Night)")
    cf = T["city_cf"].copy()
    ss = T["ss_cf"].copy()
    merged_cf = cf.merge(ss[["city", "ss_ord_sn_rs25_4st", "ss_cm_4w_4st_rs25", "ss_cm_4w_2st_rs25_ideal"]], on="city")

    fig_be = go.Figure()
    fig_be.add_trace(go.Bar(name="Actual 50/50 (W1–W8)", x=merged_cf["city"], y=merged_cf["actual_orders_sn"], marker_color="#9AA0A6"))
    fig_be.add_trace(go.Bar(name="Steady-State @ ₹25 (W5–W8)", x=merged_cf["city"], y=merged_cf["ss_ord_sn_rs25_4st"], marker_color="#4C78A8"))
    fig_be.add_trace(go.Scatter(name="Breakeven @ ₹25 Fee", x=merged_cf["city"], y=merged_cf["be_orders_sn_rs25"], mode="markers+lines", marker={"size": 10, "color": "#2E9F6E"}, line={"dash": "dot"}))
    fig_be.add_trace(go.Scatter(name="Breakeven @ Free Delivery", x=merged_cf["city"], y=merged_cf["be_orders_sn_free"], mode="markers+lines", marker={"size": 10, "color": "#E45756"}, line={"dash": "dot"}))
    fig_be.update_layout(barmode="group", yaxis_title="Orders per Store-Night", title="Only Bengaluru & Mumbai Clear the ~36–38 Breakeven Bar at ₹25 Fee")
    st.plotly_chart(fig_be, width="stretch")

    st.subheader("Interactive 4-Week CFO What-If Simulator")
    s1, s2, s3 = st.columns(3)
    sim_store_cost = s1.slider("Store-night fixed cost (₹)", 1200, 3500, 2300, step=100)
    sim_retention = s2.slider("Demand retention @ ₹25 (% of W5–W8 ctrl rate)", 70, 120, 100, step=5)
    sim_cities = s3.multiselect("Cities Kept Open at Night (₹25 fee)", all_cities, default=["Bengaluru", "Mumbai"])

    cd = T["city_decay"]
    cd_c58 = cd[(cd["launch_week"].between(5, 8)) & (cd["experiment_group"] == "control")].copy()
    cd_tot_users = cd.groupby(["city", "experiment_group"])["assigned"].first().groupby("city").sum()
    sim_rows = []
    for city in sim_cities:
        sub = cd_c58[cd_c58["city"] == city]
        ctrl_ord = sub["night_orders"].sum()
        ctrl_vcm = sub["var_cm_sum"].sum()
        ctrl_assigned = sub["assigned"].iloc[0]
        vcm_per_ord = ctrl_vcm / ctrl_ord
        rate_c = ctrl_ord / ctrl_assigned
        proj_ord_4w = cd_tot_users[city] * rate_c * (sim_retention / 100.0)
        fixed_4w = 4 * 28 * sim_store_cost
        cm_4w = proj_ord_4w * vcm_per_ord - fixed_4w
        sim_rows.append({
            "City": city,
            "Proj. Orders (4w)": round(proj_ord_4w),
            "Orders / Store-Night": round(proj_ord_4w / (4 * 28), 2),
            "Var CM / Order (₹)": round(vcm_per_ord, 2),
            "Fixed Store Cost (4w)": fmt_inr(fixed_4w),
            "Projected CM (4w)": round(cm_4w),
        })
    if sim_rows:
        sim_df = pd.DataFrame(sim_rows)
        tot_sim_cm = sim_df["Projected CM (4w)"].sum()
        delta_vs_sq = tot_sim_cm - (-334827)
        sm1, sm2 = st.columns(2)
        sm1.metric("Simulated 4-Week CM", fmt_inr(tot_sim_cm), f"{fmt_inr(delta_vs_sq)} vs W5–W8 status quo (−₹3,34,827)")
        sm2.metric("Active Dark Stores (Night)", f"{len(sim_cities) * 4} / 16", "4 stores per city", delta_color="off")
        st.dataframe(sim_df, width="stretch", hide_index=True)
    else:
        st.info("Select at least one city above to simulate 4-week P&L (0 open = ₹0 night CM).")

    st.subheader("4-Week Forecast Comparison (Launch Weeks 9–12, W1–W8 Basis)")
    fc = T["forecast"].copy()
    fig_fc = px.bar(
        fc, x="projected_cm_4w", y="scenario", orientation="h",
        color="projected_cm_4w", color_continuous_scale="RdYlGn", color_continuous_midpoint=0,
        text=fc["projected_cm_4w"].map(lambda v: fmt_inr(v)),
        labels={"projected_cm_4w": "Projected 4-Week CM (₹)", "scenario": ""},
        title="Only Selective Rollout Turns Night Owl Profitable Over 4 Weeks",
    )
    fig_fc.add_vline(x=0, line_dash="dash", line_color="#333333")
    fig_fc.update_traces(textposition="outside")
    fig_fc.update_layout(coloraxis_showscale=False, yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig_fc, width="stretch")

    st.subheader("Full City Counterfactual Tables")
    st.markdown("**8-Week Post-Launch Counterfactuals (W1–W8 Average Rates)**")
    st.dataframe(cf, width="stretch", hide_index=True)
    st.markdown("**4-Week Steady-State Counterfactuals (W5–W8 Rates, Incl. Theoretical 2-Store Consolidation)**")
    st.dataframe(ss, width="stretch", hide_index=True)
    st.caption("Caveat: The 2-store consolidation column assumes 100% demand retention; real-world retention would likely be lower because wider delivery radii increase ETAs and drop-off. Treat consolidation as a small pilot before closing stores.")

# ================= TAB 5: DATA QUALITY & TRAPS =================
with tab5:
    st.subheader("M1 Cleaning Waterfall (340,249 Raw → 316,981 Delivered Orders)")
    st.dataframe(T["waterfall"], width="stretch", hide_index=True)

    t1, t2 = st.columns(2)
    with t1:
        st.error("**Trap 1: UTC → IST Timestamp Conversion**")
        st.write(
            "- **102,224 raw rows** were stamped in UTC (`Z` suffix).\n"
            "- Skipping UTC→IST conversion misclassifies **5,467 post-launch night orders** "
            "(23,876 instead of 29,343 — **−18.6%** night volume error)."
        )
    with t2:
        st.error("**Trap 2: 6-Hour Refund Timestamp Lag**")
        st.write(
            "- Joining refunds naively on `refund_ts_ist` assigns **₹5,17,112.52 (1,485 rows)** to night "
            "instead of the true order-level **₹3,78,998.28 (1,357 rows)**.\n"
            "- That overstates night refunded GMV by **+36.4%** and leaks pre-launch refunds into post-launch."
        )

    st.subheader("Store-Night Order Distribution (896 Store-Nights, Incl. Zero-Order Nights)")
    zero_sn = int((store_nights["night_orders"] == 0).sum())
    fig_sn = px.histogram(
        store_nights, x="night_orders", color="city", nbins=35, barmode="overlay", opacity=0.65,
        title=f"Distribution of Night Orders per Store-Night (Zero-order store-nights: {zero_sn})",
        labels={"night_orders": "Night Orders on Store-Night", "count": "Store-Nights"},
    )
    fig_sn.add_vline(x=37, line_dash="dash", line_color="#111111", annotation_text="Approx BE @ ₹25 (~37)")
    st.plotly_chart(fig_sn, width="stretch")

    st.subheader("Parity Verification (Unfiltered `data/app_data/` vs DuckDB SQL Q1–Q12)")
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("16w Delivered Orders (Q1)", f"{int(daily['orders'].sum()):,}", "Expected: 316,981", delta_color="off")
    post_all = daily[daily["is_post_launch"]]
    p2.metric("Post-Launch Night (Q3)", f"{int(post_all.loc[post_all['is_night'], 'orders'].sum()):,}", "Expected: 29,343", delta_color="off")
    p3.metric("Store-Night Cost Total", fmt_inr(store_nights["store_night_cost"].sum()), "Expected: ₹20,60,800", delta_color="off")
    p4.metric("Duplicates Removed (Q10)", "3,702", "Verified in M1 pipeline", delta_color="off")