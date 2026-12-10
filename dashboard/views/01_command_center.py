import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from components.core import (
    SERIES,
    SEVERITY_ICON,
    STATUS,
    baseline_mc,
    get_platform,
    kpi_card,
    money,
    page_header,
    pct,
    show,
    style,
    table_toggle,
)

from omnitwin.finance.analytics import revenue_at_risk
from omnitwin.scenario_engine.monte_carlo import department_health

p = get_platform()
page_header(
    "Executive Command Center",
    "Historical performance, forward-looking risk and recommended actions.",
    [p.data.provenance.value, "costs: synthetic", "forward metrics: simulated"],
)

d = p.data.fact
lo, hi = d.purchase_date.min().date(), d.purchase_date.max().date()
c1, c2 = st.columns([2, 3])
rng = c1.date_input(
    "Date range", value=(max(lo, (pd.Timestamp(hi) - pd.Timedelta(days=180)).date()), hi), min_value=lo, max_value=hi
)
depts = ["Sales", "Finance", "Inventory", "Logistics", "Customers", "Suppliers", "Warehouse", "Marketing"]
sel = c2.multiselect("Departments", depts, default=depts)
start, end = rng if isinstance(rng, tuple) and len(rng) == 2 else (lo, hi)

k = p.kpis(start, end)
mc = baseline_mc(90, 40)
base = mc.runs.mean(numeric_only=True)
plan = float(p.data.daily_revenue.tail(90).sum())
rar = revenue_at_risk(mc.runs.revenue.values, float(base.revenue))
fc = p.future_forecast
pol = p.inventory_policy()
healthy_share = float((pol.status == "HEALTHY").mean())

r1 = st.columns(4)
kpi_card(
    r1[0],
    "Total revenue",
    money(k["revenue"]),
    f"{k['orders']:,.0f} orders · AOV {k['avg_order_value']:.0f}",
    "Observed item revenue in the selected window",
)
kpi_card(r1[1], "Estimated profit", money(k["estimated_profit"]), "costs are synthetic assumptions")
kpi_card(r1[2], "Operating cost", money(k["operating_cost"]), "COGS + freight + opex + marketing")
kpi_card(
    r1[3],
    "Revenue at risk (90d, P05)",
    money(rar["revenue_at_risk"]),
    f"P(revenue < expected) {pct(rar['prob_below_plan'], 0)} · simulated",
)
r2 = st.columns(4)
kpi_card(r2[0], "Predicted demand (28d)", f"{fc.yhat.sum():,.0f} units", "LightGBM forecast, modelled categories")
kpi_card(
    r2[1], "Inventory health", pct(healthy_share, 0), f"{(pol.status == 'REORDER NOW').sum()} categories need reorder"
)
kpi_card(r2[2], "Customer satisfaction", f"{k['avg_review']:.2f} / 5", "average review score")
kpi_card(r2[3], "Logistics on-time", pct(1 - k["late_rate"]), f"avg {k['avg_delivery_days']:.1f} days to deliver")

st.write("")
left, right = st.columns([3, 2])
with left:
    dr = p.data.daily_revenue.loc[str(start) : str(end)]
    wk = dr.resample("W").agg(["sum", "count"])
    s = wk.loc[wk["count"] == 7, "sum"]  # complete weeks only (partial weeks would fake a drop)
    fig = go.Figure(go.Scatter(x=s.index, y=s.values, name="weekly revenue", line=dict(color=SERIES[0], width=2)))
    show(style(fig, "Weekly revenue (observed)", 300, legend=False))
with right:
    h = department_health(base, base)
    h = {k_: v for k_, v in h.items() if k_ in sel}
    hs = pd.Series(h).sort_values()
    colors = [STATUS["good"] if v >= 80 else STATUS["warning"] if v >= 60 else STATUS["critical"] for v in hs]
    fig = go.Figure(
        go.Bar(
            x=hs.values,
            y=hs.index,
            orientation="h",
            marker_color=colors,
            text=[f"{v:.0f}" for v in hs.values],
            textposition="outside",
        )
    )
    fig.update_xaxes(range=[0, 110])
    show(style(fig, "Department health (baseline twin, 0-100)", 300, legend=False))
    st.caption("Scores: transparent formulas over simulated KPIs (see docs/digital_twin_methodology.md).")

a, b = st.columns(2)
with a:
    st.markdown("#### Business alerts")
    alerts = [x for x in p.alerts() if x["department"] in sel + ["Suppliers"]]
    if not alerts:
        st.success("No active alerts for the selected departments.")
    for al in alerts:
        st.markdown(
            f"{SEVERITY_ICON.get(al['severity'], '')} **{al['severity']} · {al['department']}** — {al['message']}  \n"
            f"<span class='ot-badge'>evidence: {al['evidence']}</span>",
            unsafe_allow_html=True,
        )
with b:
    st.markdown("#### Active risks (60-day twin outlook)")
    risks = st.session_state.get("cc_risks")
    if st.button("Compute risk outlook", help="30 Monte Carlo runs of the baseline scenario"):
        with st.spinner("Simulating..."):
            risks = p.crisis_outlook(n_runs=30)
            st.session_state["cc_risks"] = risks
    if risks is not None:
        for r in risks.head(4).itertuples():
            st.markdown(
                f"{SEVERITY_ICON[r.severity]} **{r.crisis.replace('_', ' ')}** — p={r.probability:.0%} "
                f"(95% CI {r.ci95_low:.0%}-{r.ci95_high:.0%}) · affects {r.affected_departments}"
            )
    else:
        st.info("Press the button to estimate crisis probabilities.")

st.markdown("#### Recommended actions")
recs = []
for r in pol[pol.status == "REORDER NOW"].itertuples():
    recs.append(f"Reorder **{r.category}**: about {r.recommended_order_qty:,.0f} units (stock below reorder point).")
for al in p.alerts():
    if al["department"] == "Suppliers":
        recs.append(
            "Reduce supplier concentration: qualify a second source or raise safety stock for the dominant "
            "supplier's categories (test in the Scenario Lab)."
        )
if "opt_result" in st.session_state and st.session_state["opt_result"].best is not None:
    recs.append("Latest optimisation: " + st.session_state["opt_result"].explanation[0])
if not recs:
    recs.append("No urgent actions. Run the Optimization page for profit-improvement levers.")
for r in recs:
    st.markdown(f"- {r}")
table_toggle(pd.DataFrame([k]).T.rename(columns={0: "value"}), "KPI table")
