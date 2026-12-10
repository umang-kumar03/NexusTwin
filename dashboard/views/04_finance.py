import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.core import (
    SERIES,
    band_chart,
    baseline_mc,
    get_platform,
    kpi_card,
    money,
    page_header,
    pct,
    show,
    style,
)
from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.finance.analytics import cost_breakdown, pnl, revenue_at_risk, roi

p = get_platform()
page_header(
    "Financial Intelligence",
    "P&L, costs, cash flow simulation, revenue-at-risk and decision ROI.",
    ["revenue: observed", "costs: synthetic assumptions", "cash flow: simulated"],
)
pl = pnl(p.data.fact, p.data.enterprise)
c = st.columns(4)
kpi_card(c[0], "Revenue (all history)", money(pl.revenue.sum()))
kpi_card(c[1], "Gross profit", money(pl.gross_profit.sum()), pct(pl.gross_profit.sum() / pl.revenue.sum()) + " margin")
kpi_card(c[2], "Operating profit", money(pl.operating_profit.sum()))
kpi_card(c[3], "Operating margin (last 3 months)", pct(pl.operating_profit.tail(3).sum() / pl.revenue.tail(3).sum()))

a, b = st.columns([3, 2])
with a:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=pl.index, y=pl.revenue, name="revenue", marker_color=SERIES[0]))
    fig.add_trace(go.Bar(x=pl.index, y=pl.operating_profit, name="operating profit", marker_color=SERIES[2]))
    show(style(fig, "Monthly revenue and estimated operating profit", 320))
with b:
    cb = cost_breakdown(pl)
    fig = go.Figure(go.Bar(x=cb.values, y=cb.index, orientation="h", marker_color=SERIES[1]))
    show(style(fig, "Cost breakdown (synthetic cost model)", 320, legend=False))

st.markdown("#### Cash-flow simulation and revenue-at-risk (baseline twin, 90 days)")
mc = baseline_mc(90, 40)
show(
    band_chart(
        mc.daily_mean.index,
        mc.daily_mean.cash,
        mc.daily_p10.cash,
        mc.daily_p90.cash,
        "cash (mean)",
        SERIES[2],
        "Simulated cash balance",
    )
)
rar = revenue_at_risk(mc.runs.revenue.values, float(mc.runs.revenue.mean()))
c = st.columns(4)
kpi_card(c[0], "Expected 90d revenue", money(rar["plan"]))
kpi_card(c[1], "P05 revenue", money(rar["p05_revenue"]))
kpi_card(c[2], "Revenue at risk (95%)", money(rar["revenue_at_risk"]))
kpi_card(c[3], "Expected shortfall", money(rar["expected_shortfall"]), "mean of the worst 5%")
fig = go.Figure(go.Histogram(x=mc.runs.profit, nbinsx=20, marker_color=SERIES[0]))
show(style(fig, "Distribution of simulated 90-day profit", 260, legend=False))

st.markdown("#### ROI comparison of candidate decisions")
st.caption(
    "Each option is simulated against the same seeds as the baseline (paired comparison). "
    "Investment = extra spend the lever implies over 60 days."
)
if st.button("Run ROI comparison (≈15 s)"):
    e = p.data.enterprise
    opts = {
        "Marketing x1.5": dict(marketing_multiplier=1.5),
        "Safety stock x1.3": dict(safety_stock_factor=1.3),
        "Carrier capacity +25%": dict(delivery_capacity_multiplier=1.25),
        "Discount 10%": dict(discount=0.10),
    }
    rows = []
    for name, lev in opts.items():
        r = p.compare_to_baseline(ScenarioConfig(name=name, horizon_days=60, **lev), 20)
        cmp_ = r["comparison"]
        inv = {
            "Marketing x1.5": 0.5 * e.marketing_budget_per_day * 60,
            "Carrier capacity +25%": 0.25 * e.delivery_capacity_per_day * 6.0 * 60,
            "Safety stock x1.3": float(cmp_.loc["operating_cost", "mean_diff"]),
            "Discount 10%": float(r["scenario"].runs.revenue.mean() / 0.9 * 0.1),
        }[name]
        dprof = float(cmp_.loc["profit", "mean_diff"])
        rows.append(
            {
                "decision": name,
                "delta_profit": dprof,
                "ci95_low": cmp_.loc["profit", "ci95_low"],
                "ci95_high": cmp_.loc["profit", "ci95_high"],
                "investment": inv,
                "roi": roi(dprof + max(inv, 0), max(inv, 1e-9)) - 1 if inv > 0 else float("nan"),
                "delta_fill_rate": cmp_.loc["fill_rate", "mean_diff"],
            }
        )
    st.session_state["roi"] = pd.DataFrame(rows)
if "roi" in st.session_state:
    st.dataframe(st.session_state["roi"].round(3), width="stretch")
    st.caption("ROI = (Δprofit + investment)/investment − 1 is not meaningful for price cuts; read Δprofit directly.")
