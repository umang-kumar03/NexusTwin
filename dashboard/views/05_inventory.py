import plotly.graph_objects as go
import streamlit as st
from components.core import SERIES, SEVERITY_COLOR, get_platform, money, page_header, show, style

from omnitwin.inventory.analytics import supplier_dependency
from omnitwin.optimization.optimizer import optimize_inventory_lp

p = get_platform()
page_header(
    "Inventory Intelligence",
    "Stock health, safety stock, reorder recommendations and allocation.",
    ["stock & suppliers: synthetic", "demand: forecast (estimated)"],
)
service = st.slider("Target cycle service level", 0.80, 0.995, 0.95, 0.005)
pol = p.inventory_policy(service)
a, b = st.columns(2)
with a:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=pol.category, y=pol.stock, name="stock", marker_color=SERIES[0]))
    fig.add_trace(
        go.Scatter(
            x=pol.category,
            y=pol.reorder_point,
            name="reorder point",
            mode="markers",
            marker=dict(symbol="line-ew-open", size=26, color=SERIES[1], line=dict(width=3)),
        )
    )
    show(style(fig, "Stock vs reorder point (units)", 320))
with b:
    col = [
        SEVERITY_COLOR["CRITICAL"] if v > 0.3 else SEVERITY_COLOR["MEDIUM"] if v > 0.1 else SEVERITY_COLOR["LOW"]
        for v in pol.stockout_prob_lead_time
    ]
    fig = go.Figure(go.Bar(x=pol.category, y=pol.stockout_prob_lead_time, marker_color=col))
    fig.update_yaxes(tickformat=".0%")
    show(style(fig, "Stockout probability within one lead time", 320, legend=False))
st.markdown("#### Reorder recommendations")
st.dataframe(pol.round(2), width="stretch")
st.caption(
    "Safety stock = z·√(L·σd² + μd²·σL²); reorder point = μd·L + SS; EOQ = √(2DS/H). Overstock flag: >60 days of cover."
)

st.markdown("#### Supplier dependency")
st.dataframe(supplier_dependency(p.data.enterprise).round(4), width="stretch")

st.markdown("#### Inventory allocation optimisation (OR-Tools linear program)")
e = p.data.enterprise
monthly_cost = sum(c.base_daily_demand * c.unit_price * c.unit_cost_ratio for c in e.categories) * 30
c1, c2, c3 = st.columns(3)
budget = c1.slider(
    "Purchasing budget (R$)",
    0.2 * monthly_cost,
    1.2 * monthly_cost,
    0.7 * monthly_cost,
    monthly_cost / 50,
    format="%.0f",
)
storage = c2.slider("Storage limit (units)", 200, 5000, 1500, 50)
cov = c3.slider("Minimum coverage per category", 0.0, 0.9, 0.5, 0.05)
lp = optimize_inventory_lp(e, budget, storage, 30, cov, demand=dict(zip(pol.category, pol.forecast_daily)))
st.markdown(
    f"Solver status: **{lp.attrs['status']}** · objective (expected gross margin) "
    f"**{money(lp.attrs['objective']) if lp.attrs['status'] != 'INFEASIBLE' else 'n/a'}**"
)
if lp.attrs["status"] == "INFEASIBLE":
    st.error("No allocation meets the minimum coverage within budget and storage. Lower the coverage or raise limits.")
else:
    fig = go.Figure(go.Bar(x=lp.category, y=lp.coverage, marker_color=SERIES[2]))
    fig.update_yaxes(tickformat=".0%", range=[0, 1.05])
    show(style(fig, "Optimal 30-day demand coverage by category", 280, legend=False))
    st.dataframe(lp.round(2), width="stretch")
