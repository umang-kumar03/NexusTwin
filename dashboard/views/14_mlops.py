import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from components.core import SERIES, STATUS, get_platform, is_portfolio, page_header, show, style

from omnitwin.governance.rbac import Permission, has_permission
from omnitwin.monitoring.drift import drift_report, pipeline_health, window_split

p = get_platform()
portfolio = is_portfolio()
page_header(
    "Model Performance & MLOps",
    "Synthetic model evaluation and data quality."
    if portfolio
    else "Registry, evaluation, drift, data quality and controlled retraining.",
    [] if portfolio else ["registry: local JSON (MLflow optional)", "promotion: only validated + better models"],
)
if not portfolio:
    reg = pd.DataFrame(p.registry.summary())
    st.markdown("#### Model versions")
    st.dataframe(reg, width="stretch")
st.markdown("#### Forecasting performance (chronological backtest)")
bt = p.backtest_table()
fig = go.Figure(
    go.Bar(
        x=bt.index,
        y=bt.WAPE,
        marker_color=[SERIES[0] if i == "lightgbm_global" else "#9c9c9c" for i in bt.index],
        text=bt.WAPE.round(3),
        textposition="outside",
    )
)
show(style(fig, "WAPE by model (lower is better)", 280, legend=False))
st.dataframe(bt[["coverage_raw_80", "coverage_80", "interval_width"]], width="stretch")

st.markdown("#### Data drift (last 60 days vs previous 180 days)")
f = p.data.fact.drop_duplicates("order_id")
ref, cur = window_split(f, "purchase_date", 60, 180)
dr = drift_report(
    ref, cur, ["price", "freight_value", "distance_km", "product_weight_g", "delivery_days", "review_score"]
)
fig = go.Figure(
    go.Bar(
        x=dr.feature,
        y=dr.psi,
        marker_color=[
            STATUS["critical"] if d == "significant" else STATUS["warning"] if d == "moderate" else STATUS["good"]
            for d in dr.drift
        ],
    )
)
fig.add_hline(y=0.1, line_dash="dot", line_color="#9c9c9c")
fig.add_hline(y=0.25, line_dash="dash", line_color="#9c9c9c")
show(style(fig, "Population Stability Index per feature (0.1 moderate, 0.25 significant)", 280, legend=False))
st.dataframe(dr.round(4), width="stretch")
st.markdown("#### Held-out delivery performance")
st.dataframe(p.delivery_monitoring(), hide_index=True, width="stretch")
st.caption("AUC is unavailable in a window with only one observed outcome class.")

with st.expander("Explain a forecast with TreeSHAP"):
    category = st.selectbox("Forecast category", p.data.top_categories)
    horizon = st.slider("Forecast day", 1, int(p.cfg["forecasting"]["horizon_days"]), 1)
    if st.button("Explain forecast"):
        contributions = p.forecast_explanation(category, horizon)
        st.bar_chart(contributions.drop("base_value"), horizontal=True)
        st.caption(
            f"Contributions add to the model’s log expected demand. Base value: {contributions['base_value']:.3f}."
        )

st.markdown("#### Data quality & pipeline health")
c = st.columns(3)
c[0].metric("Data-quality score", f"{p.data.quality.score:.2%}", "passed" if p.data.quality.passed else "FAILED")
ph = pipeline_health(p.data.fact.groupby("purchase_date").order_id.nunique())
c[1].metric(
    "Pipeline health", "healthy" if ph["healthy"] else "ATTENTION", f"recent/prior volume {ph['recent_vs_prior']:.2f}"
)
c[2].metric("Missing days", f"{ph['missing_days']:.0f}")
st.dataframe(p.data.quality.to_frame(), width="stretch", height=240)
st.dataframe(pd.DataFrame([entry.__dict__ for entry in p.data.lineage]), width="stretch")

if portfolio:
    st.stop()

st.markdown("#### Retraining & rollback")
role = st.session_state.get("role", "viewer")
can = has_permission(role, Permission.MANAGE_MODELS)
if not can:
    st.caption(f"Role '{role}' cannot manage models (admin only).")
c = st.columns(2)
if c[0].button("Retrain all models (≈40 s)", disabled=not can):
    with st.spinner("Training, validating and applying promotion rules..."):
        out = p.train_models(early_warning_histories=80)
    for k, v in out.items():
        st.write(f"**{k}** v{v['record']['version']}: {v['promotion'][1]}")
model = c[1].selectbox("Model to roll back", list(p.registry.index) or ["-"])
if c[1].button("Roll back champion", disabled=not can or model == "-"):
    ok, msg = p.registry.rollback(model)
    (st.success if ok else st.warning)(msg)
    p.gov.log(st.session_state.get("user", "demo"), role, "model.rollback", model, {"ok": ok, "msg": msg})
st.markdown("#### Registry events")
st.dataframe(pd.DataFrame(p.registry.events()), width="stretch")
