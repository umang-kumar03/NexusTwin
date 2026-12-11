import plotly.graph_objects as go
import streamlit as st
from components.core import SERIES, STATUS, get_platform, is_portfolio, page_header, show, style

from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.governance.rbac import AccessDenied
from omnitwin.optimization.optimizer import Constraints

p = get_platform()
portfolio = is_portfolio()
page_header(
    "AI Decision Optimization",
    "Simulation-based multi-objective optimisation with user constraints.",
    ["evaluation: digital twin, common random numbers", "results: simulated"],
)
with st.form("opt"):
    c = st.columns(3)
    objective = c[0].selectbox(
        "Business objective",
        ["Maximise risk-adjusted profit", "Maximise expected profit", "Protect service (risk-averse)"],
    )
    budget = c[1].slider("Max marketing budget (x base)", 0.5, 3.0, 2.0, 0.25)
    max_disc = c[2].slider("Max discount", 0.0, 0.5, 0.3, 0.05)
    c = st.columns(4)
    min_fill = c[0].slider("Min fill rate", 0.7, 0.99, 0.90, 0.01)
    max_so = c[1].slider("Max stockout rate", 0.01, 0.4, 0.15, 0.01)
    min_ot = c[2].slider("Min on-time rate", 0.6, 0.99, 0.85, 0.01)
    target = c[3].number_input("Profit target (0 = none)", 0, 10_000_000, 0, 1000)
    c = st.columns(3)
    ctx = c[0].selectbox(
        "Planning context", ["Business as usual", "Peak season (+80% demand)", "Supplier under stress"]
    )
    depth = c[1].selectbox("Search depth", ["Quick (≈20 s)"] if portfolio else ["Quick (≈20 s)", "Standard (≈60 s)"])
    cap = c[2].slider("Max extra delivery capacity", 0.0, 0.5, 0.25, 0.25)
    go_ = st.form_submit_button("🎯 Optimise", type="primary")

ra = {"Maximise risk-adjusted profit": 0.5, "Maximise expected profit": 0.0, "Protect service (risk-averse)": 1.5}[
    objective
]
base = {
    "Business as usual": ScenarioConfig(name="BAU", horizon_days=60),
    "Peak season (+80% demand)": ScenarioConfig(name="peak", horizon_days=60, demand_growth=0.8),
    "Supplier under stress": ScenarioConfig(name="stress", horizon_days=60, supplier_failure_multiplier=4.0),
}[ctx]
if go_:
    cons = Constraints(
        min_fill_rate=min_fill,
        max_stockout_rate=max_so,
        min_on_time_rate=min_ot,
        max_marketing_multiplier=budget,
        max_discount=max_disc,
        min_profit=target or None,
        max_extra_delivery_capacity=cap,
    )
    kw = (
        dict(screen_runs=6, final_runs=16, max_candidates=30)
        if depth.startswith("Quick")
        else dict(screen_runs=10, final_runs=30, max_candidates=80)
    )
    with st.spinner("Screening candidates, then refining the best with more replications..."):
        st.session_state["opt_result"] = p.optimize(cons, ra, base=base, **kw)
        st.session_state["opt_ctx"] = base

res = st.session_state.get("opt_result")
if res is None:
    st.info("Define objective and constraints, then press **Optimise**.")
    st.stop()
final = res.candidates[res.candidates.stage == "final"].copy()
st.markdown("### Recommendation")
for line in res.explanation:
    st.markdown(f"- {line}")
fig = go.Figure()
for feas, color, lab in [(True, SERIES[0], "feasible"), (False, STATUS["critical"], "violates constraints")]:
    d = final[final.feasible == feas]
    fig.add_trace(
        go.Scatter(
            x=d.fill_rate,
            y=d.exp_profit,
            mode="markers",
            name=lab,
            marker=dict(size=12, color=color, line=dict(width=2, color="#111418")),
            hovertext=[
                f"disc {r.discount:.0%}, mkt x{r.marketing_multiplier}, ss x{r.safety_stock_factor}, "
                f"cap x{r.delivery_capacity_multiplier}<br>P05 profit {r.p05_profit:,.0f}"
                for r in d.itertuples()
            ],
            hoverinfo="text+x+y",
        )
    )
if res.best is not None:
    fig.add_trace(
        go.Scatter(
            x=[res.best.fill_rate],
            y=[res.best.exp_profit],
            mode="markers",
            name="recommended",
            marker=dict(size=20, symbol="star", color=STATUS["good"], line=dict(width=2, color="#111418")),
        )
    )
sq = res.baseline
fig.add_trace(
    go.Scatter(
        x=[sq.fill_rate],
        y=[sq.exp_profit],
        mode="markers",
        name="status quo",
        marker=dict(size=14, symbol="diamond", color="#9c9c9c"),
    )
)
fig.update_xaxes(tickformat=".0%", title="fill rate")
fig.update_yaxes(title="expected profit")
fig.update_layout(hovermode="closest")
show(style(fig, "Trade-off: expected profit vs service level (finalists)", 380))
st.markdown("#### Strategy comparison")
cols = [
    "discount",
    "marketing_multiplier",
    "safety_stock_factor",
    "delivery_capacity_multiplier",
    "exp_profit",
    "p05_profit",
    "cvar_shortfall",
    "fill_rate",
    "stockout_rate",
    "on_time_rate",
    "feasible",
    "violations",
    "is_status_quo",
]
st.dataframe(final[cols].round(3), width="stretch")
st.caption(
    f"Pareto-efficient feasible strategies: {len(res.pareto)}. Screened candidates: "
    f"{int((res.candidates.stage == 'screen').sum())}."
)
if not portfolio and res.best is not None and st.button("📨 Submit recommended strategy for approval"):
    try:
        did = p.gov.propose(
            "Optimised strategy",
            st.session_state.get("user", "demo"),
            st.session_state.get("role", "analyst"),
            {
                k: float(res.best[k])
                for k in ["discount", "marketing_multiplier", "safety_stock_factor", "delivery_capacity_multiplier"]
            },
            {"explanation": res.explanation},
            {"exp_profit": float(res.best.exp_profit), "fill_rate": float(res.best.fill_rate)},
        )
        st.success(
            f"Decision {did} proposed. Approve it on the Decision History & Audit page (manager role, different user)."
        )
    except AccessDenied as exc:
        st.error(str(exc))
