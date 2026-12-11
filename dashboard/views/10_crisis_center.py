import plotly.graph_objects as go
import streamlit as st
from components.core import (
    SERIES,
    SEVERITY_COLOR,
    SEVERITY_ICON,
    STATUS,
    get_platform,
    is_portfolio,
    page_header,
    show,
    style,
)

from omnitwin.digital_twin.scenario import ScenarioConfig

p = get_platform()
page_header(
    "Crisis Prediction Center",
    "Forward crisis probabilities from the twin plus a learned early-warning model.",
    ["probabilities: simulation frequencies", "early-warning model: trained on simulated histories"],
)
MITIGATION = {
    "inventory_shortage": "Raise safety-stock factor for exposed categories; pre-buy from secondary supplier.",
    "delivery_disruption": "Book surge carrier capacity; extend promised dates on at-risk regions.",
    "customer_dissatisfaction": "Proactive delay notifications and vouchers for late orders.",
    "operational_bottleneck": "Add warehouse shift / temporary capacity; throttle promotions.",
    "supplier_failure": "Dual-source the dominant supplier's categories; hold strategic buffer.",
    "financial_loss": "Pause discounting; cut variable marketing until margin recovers.",
}
sups = [s.supplier for s in p.data.enterprise.suppliers]
c = st.columns(4)
ctx = c[0].selectbox(
    "Context", ["Business as usual", "Peak season (+80% demand)", "Supplier under stress", "Economic downturn (-25%)"]
)
runs = c[1].slider("Runs", 10, 40 if is_portfolio() else 150, 40, 10)
horizon = c[2].slider("Horizon (days)", 30, 90 if is_portfolio() else 120, 60, 10)
sc = {
    "Business as usual": ScenarioConfig(horizon_days=horizon),
    "Peak season (+80% demand)": ScenarioConfig(horizon_days=horizon, demand_growth=0.8),
    "Supplier under stress": ScenarioConfig(horizon_days=horizon, supplier_failure_multiplier=4.0),
    "Economic downturn (-25%)": ScenarioConfig(horizon_days=horizon, economic_downturn=0.25),
}[ctx]
if c[3].button("Predict crises", type="primary"):
    with st.spinner("Simulating forward risk..."):
        st.session_state["crisis"] = (ctx, p.crisis_outlook(sc, runs), p.early_warning_now(sc))

res = st.session_state.get("crisis")
if res is None:
    st.info("Choose a context and press **Predict crises**.")
    st.stop()
ctx_name, risk, ew = res
st.markdown(f"#### Upcoming business risks — {ctx_name}")
st.caption(
    f"P(two or more crises in the same run) = **{risk.attrs['prob_multiple_simultaneous']:.0%}** "
    f"over {risk.attrs['n_runs']} runs. A crisis = threshold breached ≥3 consecutive days."
)
fig = go.Figure(
    go.Bar(
        x=risk.probability,
        y=risk.crisis.str.replace("_", " "),
        orientation="h",
        marker_color=[SEVERITY_COLOR[s] for s in risk.severity],
        error_x=dict(
            type="data",
            symmetric=False,
            array=risk.ci95_high - risk.probability,
            arrayminus=risk.probability - risk.ci95_low,
            color="#9c9c9c",
        ),
        text=[f"{SEVERITY_ICON[s]} {s}" for s in risk.severity],
        textposition="outside",
    )
)
fig.update_xaxes(tickformat=".0%", range=[0, 1.15])
show(style(fig, "Probability of each crisis within the horizon (95% CI)", 340, legend=False))
tbl = risk.copy()
tbl["mitigation"] = tbl.crisis.map(MITIGATION)
st.dataframe(tbl.round(3), width="stretch")

st.markdown("#### Early-warning signal along a simulated trajectory")
m = p.early_warning.metrics
c = st.columns(4)
c[0].metric("Test AUC", f"{m['auc']:.3f}")
c[1].metric("Brier vs climatology", f"{m['brier']:.3f} / {m['brier_climatology']:.3f}")
c[2].metric("Crises detected before onset", f"{m['detected_before_onset']:.0f} / {m['crisis_histories_test']:.0f}")
c[3].metric("Median lead time", f"{m['median_lead_days']:.0f} days")
fig = go.Figure()
fig.add_trace(
    go.Scatter(
        x=ew.index,
        y=ew.p_crisis_next_14d,
        name="P(crisis in next 14 days)",
        line=dict(color=STATUS["critical"], width=2),
    )
)
fig.add_trace(
    go.Scatter(x=ew.index, y=ew.fill_rate.rolling(7).mean(), name="fill rate (7d)", line=dict(color=SERIES[0], width=2))
)
fig.add_hline(y=0.5, line_dash="dot", line_color="#9c9c9c", annotation_text="alert threshold")
fig.update_yaxes(tickformat=".0%", range=[0, 1.05])
show(style(fig, "Early-warning probability vs realised fill rate (one simulated path)", 320))
st.caption(
    "Leading indicators: fill-rate trend, stockouts, inventory cover, on-time rate, utilisation, satisfaction "
    "trend, supplier outages, backlog. The model is evaluated on held-out simulated histories; real-world "
    "accuracy is unverified."
)
