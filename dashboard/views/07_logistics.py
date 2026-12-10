import numpy as np
import plotly.graph_objects as go
import streamlit as st

from components.core import SERIES, STATUS, get_platform, kpi_card, page_header, pct, show, style
from omnitwin.data_engineering.olist_schema import BRAZIL_STATE_CENTROIDS
from omnitwin.logistics.analytics import capacity_utilization, performance_by, risk_class

p = get_platform()
page_header("Logistics Intelligence", "Delivery performance, delay prediction, capacity and geography.",
            [p.data.provenance.value, "delay model: estimated", "capacity: synthetic"])
m = p.delay_model.metrics
c = st.columns(4)
kpi_card(c[0], "Late rate (test window)", pct(m["late_rate_test"]))
kpi_card(c[1], "Delay model AUC", f"{m['auc']:.3f}", "chronological hold-out")
kpi_card(c[2], "Brier (model / base rate)", f"{m['brier']:.3f} / {m['brier_baseline']:.3f}")
kpi_card(c[3], "Delivery-days MAE", f"{m['days_mae']:.2f} d", f"median baseline {m['days_mae_baseline_median']:.2f} d")

st.markdown("#### Geographic delivery performance")
st_perf = performance_by(p.data.fact, "customer_state")
st_perf["lat"] = [BRAZIL_STATE_CENTROIDS[s][0] for s in st_perf.index]
st_perf["lon"] = [BRAZIL_STATE_CENTROIDS[s][1] for s in st_perf.index]
fig = go.Figure(go.Scatter(x=st_perf.lon, y=st_perf.lat, mode="markers+text", text=st_perf.index,
                           textposition="top center",
                           marker=dict(size=np.sqrt(st_perf.orders) / 2 + 6, color=st_perf.late_rate,
                                       colorscale=[[0, "#cce3fd"], [1, "#0e3d7e"]], colorbar=dict(title="late rate",
                                                                                                tickformat=".0%"),
                                       line=dict(width=2, color="#111418")),
                           hovertext=[f"{s}: {r.orders} orders, late {r.late_rate:.1%}, {r.avg_delivery_days:.1f} d"
                                      for s, r in st_perf.iterrows()], hoverinfo="text"))
fig.update_xaxes(title="longitude", showgrid=False); fig.update_yaxes(title="latitude", scaleanchor="x")
show(style(fig, "Customer states at their centroid: size = orders, colour = late-delivery rate", 460, legend=False))

a, b = st.columns(2)
with a:
    te = p.delay_model.test_frame
    rc ={k: int(v) for k, v in zip(*np.unique(risk_class(te.p_late.values), return_counts=True))}
    lates = te.groupby(risk_class(te.p_late.values)).is_late.mean()
    fig = go.Figure(go.Bar(x=list(lates.index), y=lates.values, marker_color=[STATUS["critical"] if i == "HIGH" else
                    STATUS["warning"] if i == "MEDIUM" else STATUS["good"] for i in lates.index],
                    text=[f"n={rc[i]}" for i in lates.index], textposition="outside"))
    fig.update_yaxes(tickformat=".0%")
    show(style(fig, "Actual late rate by predicted risk class (test set)", 320, legend=False))
with b:
    imp = p.delay_model.classifier.booster_.feature_importance("gain")
    names = p.delay_model.classifier.booster_.feature_name()
    order = np.argsort(imp)
    fig = go.Figure(go.Bar(x=np.array(imp)[order], y=np.array(names)[order], orientation="h", marker_color=SERIES[0]))
    show(style(fig, "Delay model feature importance (gain)", 320, legend=False))

st.markdown("#### Warehouse capacity utilisation (historical orders vs synthetic capacity)")
cu = capacity_utilization(p.data.fact, p.data.enterprise.warehouse_capacity_per_day).tail(180)
fig = go.Figure(go.Scatter(x=cu.index, y=cu.utilization, line=dict(color=SERIES[0], width=1.5), name="utilisation"))
fig.add_hline(y=1.0, line_dash="dash", line_color=STATUS["critical"], annotation_text="capacity")
fig.update_yaxes(tickformat=".0%")
show(style(fig, "Daily orders / warehouse capacity", 280, legend=False))
st.caption(f"{int(cu.over_capacity.sum())} of the last 180 days exceeded capacity (bottleneck days).")
st.markdown("#### Seller-state performance")
st.dataframe(performance_by(p.data.fact, "seller_state").round(3), width="stretch")
