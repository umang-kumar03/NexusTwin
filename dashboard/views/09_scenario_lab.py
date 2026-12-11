import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from components.core import SERIES, STATUS, get_platform, is_portfolio, kpi_card, money, page_header, pct, show, style

from omnitwin.digital_twin.scenario import Outage, ScenarioConfig

p = get_platform()
portfolio = is_portfolio()
page_header(
    "Scenario Simulation Laboratory",
    "Configure levers and shocks, run the SimPy twin, compare to baseline.",
    ["all outputs: simulated (Monte Carlo, common random numbers)"],
)
sups = [s.supplier for s in p.data.enterprise.suppliers]

with st.form("scenario"):
    st.markdown("**Commercial levers**")
    c = st.columns(4)
    name = c[0].text_input("Scenario name", "my scenario", max_chars=80 if portfolio else None)
    disc = c[1].slider("Discount", 0.0, 0.7, 0.0, 0.05, format="%.2f")
    mkt = c[2].slider("Marketing budget (x base)", 0.0, 3.0, 1.0, 0.1)
    growth = c[3].slider("Demand growth", -0.5, 3.0, 0.0, 0.1, help="2.0 = +200%")
    st.markdown("**Operations**")
    c = st.columns(5)
    inv = c[0].slider("Available inventory (x)", 0.2, 3.0, 1.0, 0.1)
    supcap = c[1].slider("Supplier capacity (x)", 0.2, 3.0, 1.0, 0.1)
    wh = c[2].slider("Warehouse capacity (x)", 0.2, 3.0, 1.0, 0.1)
    dl = c[3].slider("Delivery capacity (x)", 0.2, 3.0, 1.0, 0.1)
    ss = c[4].slider("Safety-stock factor", 0.5, 2.5, 1.0, 0.1)
    st.markdown("**Shocks**")
    c = st.columns(5)
    cost = c[0].slider("Product cost increase", 0.0, 0.5, 0.0, 0.05)
    fail = c[1].slider("Supplier failure prob. (x)", 0.0, 10.0, 1.0, 0.5)
    econ = c[2].slider("Economic downturn", 0.0, 0.5, 0.0, 0.05, help="share of demand lost")
    churn = c[3].slider("Customer churn increase", 0.0, 0.5, 0.0, 0.05)
    elast = c[4].slider("Price elasticity", -4.0, -0.3, -1.6, 0.1)
    c = st.columns(4)
    out_sup = c[0].selectbox("Forced outage", ["none", "WAREHOUSE"] + sups)
    out_start = c[1].number_input("Outage start day", 0, 300, 10)
    out_len = c[2].number_input("Outage duration (days)", 1, 120, 14)
    st.markdown("**Simulation**")
    c = st.columns(3)
    horizon = c[0].slider("Duration (days)", 14, 90 if portfolio else 180, 60, 7)
    runs = c[1].slider("Monte Carlo runs", 5, 30 if portfolio else 150, 30, 5)
    seed = c[2].number_input("Random seed", 0, 10_000, 42)
    submitted = st.form_submit_button("▶ Run simulation", type="primary")

if submitted:
    try:
        outs = (
            [] if out_sup == "none" else [Outage(target=out_sup, start_day=int(out_start), duration_days=int(out_len))]
        )
        sc = ScenarioConfig(
            name=name,
            horizon_days=horizon,
            discount=disc,
            marketing_multiplier=mkt,
            demand_growth=growth,
            inventory_multiplier=inv,
            supplier_capacity_multiplier=supcap,
            warehouse_capacity_multiplier=wh,
            delivery_capacity_multiplier=dl,
            safety_stock_factor=ss,
            product_cost_increase=cost,
            supplier_failure_multiplier=fail,
            economic_downturn=econ,
            churn_increase=churn,
            elasticity=elast,
            outages=outs,
        )
    except Exception as exc:
        st.error(f"Invalid scenario: {exc}")
        st.stop()
    with st.spinner(f"Running {runs} replications x 2 scenarios..."):
        st.session_state["lab"] = p.compare_to_baseline(sc, runs, seed=int(seed))
    if not portfolio:
        p.gov.log(
            st.session_state.get("user", "demo"),
            st.session_state.get("role", "analyst"),
            "simulation.run",
            sc.name,
            sc.model_dump(),
        )

r = st.session_state.get("lab")
if r is None:
    st.info(
        "Set the levers and press **Run simulation**. Baseline and scenario share random seeds, so differences "
        "reflect the levers rather than noise."
    )
    st.stop()

sc_mc, b_mc, cmp_ = r["scenario"], r["baseline"], r["comparison"]
st.markdown(f"### Results: {sc_mc.scenario.label()}")
cases = sc_mc.scenario_cases("profit")
c = st.columns(4)
kpi_card(
    c[0],
    "Predicted revenue",
    money(cmp_.loc["revenue", "scenario_mean"]),
    f"{cmp_.loc['revenue', 'mean_diff']:+,.0f} vs baseline",
)
kpi_card(
    c[1],
    "Estimated profit",
    money(cases["expected"]),
    f"worst P05 {money(cases['worst_case_p05'])} · best P95 {money(cases['best_case_p95'])}",
)
kpi_card(
    c[2],
    "Fill rate / stockouts",
    pct(cmp_.loc["fill_rate", "scenario_mean"]),
    f"stockout rate {pct(cmp_.loc['stockout_rate', 'scenario_mean'])}",
)
kpi_card(
    c[3],
    "On-time delivery",
    pct(cmp_.loc["on_time_rate", "scenario_mean"]),
    f"avg {cmp_.loc['avg_delivery_days', 'scenario_mean']:.1f} days",
)
c = st.columns(4)
kpi_card(c[0], "Lost sales (value)", money(cmp_.loc["lost_sales_value", "scenario_mean"]))
kpi_card(c[1], "Customer satisfaction", f"{cmp_.loc['avg_satisfaction', 'scenario_mean']:.2f} / 5")
kpi_card(c[2], "Revenue at risk (P05)", money(r["revenue_at_risk"]["revenue_at_risk"]))
kpi_card(c[3], "Affected departments", str(len(r["affected_departments"])), ", ".join(r["affected_departments"][:4]))

a, b = st.columns(2)
with a:
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=b_mc.runs.profit, name="baseline", marker_color=SERIES[0], opacity=0.75))
    fig.add_trace(go.Histogram(x=sc_mc.runs.profit, name="scenario", marker_color=SERIES[1], opacity=0.75))
    fig.update_layout(barmode="overlay")
    show(style(fig, "Profit distribution across replications", 320))
with b:
    hb, hs = pd.Series(r["baseline_health"]), pd.Series(r["health"])
    fig = go.Figure()
    fig.add_trace(go.Bar(x=hb.index, y=hb.values, name="baseline", marker_color=SERIES[0]))
    fig.add_trace(go.Bar(x=hs.index, y=hs.values, name="scenario", marker_color=SERIES[1]))
    show(style(fig, "Department health (0-100)", 320))
a, b = st.columns(2)
with a:
    fig = go.Figure()
    for i, (lab, mc) in enumerate([("baseline", b_mc), ("scenario", sc_mc)]):
        fig.add_trace(
            go.Scatter(
                x=mc.daily_mean.index,
                y=mc.daily_mean.revenue.rolling(7).mean(),
                name=lab,
                line=dict(color=SERIES[i], width=2),
            )
        )
    show(style(fig, "Daily revenue, 7-day average (mean of runs)", 300))
with b:
    imp = r["impact"][r["impact"] > 0.01]
    fig = go.Figure(
        go.Bar(
            x=imp.values,
            y=imp.index,
            orientation="h",
            marker_color=[
                STATUS["critical"] if v > 0.5 else STATUS["serious"] if v > 0.25 else STATUS["warning"]
                for v in imp.values
            ],
        )
    )
    show(style(fig, "Risk propagation through the dependency graph", 300, legend=False))
st.markdown("#### Paired comparison (scenario − baseline)")
st.dataframe(cmp_.round(4), width="stretch")
st.download_button(
    "Download paired comparison CSV",
    cmp_.to_csv(index_label="metric"),
    file_name="nexustwin-simulated-comparison.csv",
    mime="text/csv",
)

if portfolio:
    if st.button("Save comparison for this session"):
        recent = st.session_state.get("portfolio_scenarios", [])
        summary = {key: round(float(cmp_.loc[key, "scenario_mean"]), 2) for key in ("revenue", "profit", "fill_rate")}
        st.session_state["portfolio_scenarios"] = [*recent, {"Scenario": sc_mc.scenario.name, **summary}][-10:]
        st.success("Comparison saved for this session.")
    if st.session_state.get("portfolio_scenarios"):
        st.markdown("#### Comparisons saved in this session")
        st.dataframe(pd.DataFrame(st.session_state["portfolio_scenarios"]), hide_index=True, width="stretch")
    st.stop()

if st.button("💾 Save scenario"):
    sid = p.gov.save_scenario(
        sc_mc.scenario.name,
        sc_mc.scenario.model_dump(),
        {k: float(v) for k, v in cmp_.scenario_mean.items()},
        st.session_state.get("user", "demo"),
    )
    st.success(f"Saved as {sid}")
saved = p.gov.scenarios_frame()
if len(saved):
    st.markdown("#### Saved scenarios")
    rows = []
    for s in saved.itertuples():
        summ = pd.Series(json.loads(s.summary))
        rows.append({"id": s.id, "name": s.name, "created": s.created, **summ.round(3).to_dict()})
    st.dataframe(
        pd.DataFrame(rows)[
            [
                "id",
                "name",
                "created",
                "revenue",
                "profit",
                "fill_rate",
                "on_time_rate",
                "stockout_rate",
                "avg_satisfaction",
            ]
        ],
        width="stretch",
    )
