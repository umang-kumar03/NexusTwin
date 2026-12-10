import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.core import SERIES, get_platform, page_header, show, style
from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.marketing.analytics import (allocate_budget, breakeven_discount, discount_economics,
                                          estimate_elasticity)

p = get_platform()
page_header("Marketing Intelligence", "Price response, discount economics, budget allocation and campaign simulation.",
            ["elasticities: observational (not causal)", "campaign results: simulated"])
st.warning("Elasticities come from observational price variation and can be confounded. They are used as priors, "
           "not proven causal effects. Validate with a controlled experiment before acting.")


@st.cache_data
def elasticities():
    return pd.DataFrame({c: estimate_elasticity(p.data.fact, c) for c in p.data.top_categories}).T


el = elasticities()
st.dataframe(el.round(3), width="stretch")
st.caption("used_prior = 1 means the estimate was outside the plausible range (-4, -0.2) and the documented prior "
           "-1.6 was used instead.")

ents = {c.category: c for c in p.data.enterprise.categories}
c1, c2 = st.columns([1, 3])
cat = c1.selectbox("Category", p.data.top_categories)
e_ = c1.slider("Elasticity used", -4.0, -0.2, float(el.loc[cat, "elasticity"]), 0.1)
cp = ents[cat]
de = discount_economics(cp.unit_price, cp.unit_cost_ratio, cp.base_daily_demand * 30, np.linspace(0, 0.7, 29), e_)
be = breakeven_discount(cp.unit_cost_ratio, e_)
with c2:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=de.discount, y=de.revenue, name="revenue", line=dict(color=SERIES[0], width=2)))
    fig.add_trace(go.Scatter(x=de.discount, y=de.gross_margin, name="gross margin", line=dict(color=SERIES[2], width=2)))
    fig.add_vline(x=be, line_dash="dot", line_color="#9c9c9c", annotation_text=f"break-even {be:.0%}")
    fig.update_xaxes(tickformat=".0%", title="discount")
    show(style(fig, f"30-day discount economics for {cat} (ignores stock limits)", 330))

st.markdown("#### Marketing budget allocation (greedy on diminishing returns)")
budget = st.slider("Daily marketing budget (R$)", 50.0, 3000.0, float(p.data.enterprise.marketing_budget_per_day), 50.0)
cats = pd.DataFrame({"category": [c.category for c in p.data.enterprise.categories],
                     "daily_revenue": [c.base_daily_demand * c.unit_price for c in p.data.enterprise.categories],
                     "margin_rate": [1 - c.unit_cost_ratio for c in p.data.enterprise.categories]})
al = allocate_budget(cats, budget)
fig = go.Figure(go.Bar(x=al.category, y=al.allocated_budget, marker_color=SERIES[0]))
show(style(fig, "Allocated daily budget by category", 280, legend=False))
st.dataframe(al.round(3), width="stretch")

st.markdown("#### Campaign profitability simulation (digital twin)")
c = st.columns(3)
disc = c[0].slider("Campaign discount", 0.0, 0.5, 0.1, 0.05)
mkt = c[1].slider("Marketing multiplier", 0.0, 3.0, 1.5, 0.1)
dur = c[2].slider("Horizon (days)", 14, 90, 30, 7)
if st.button("Simulate campaign"):
    r = p.compare_to_baseline(ScenarioConfig(name="campaign", horizon_days=dur, discount=disc, marketing_multiplier=mkt), 20)
    st.dataframe(r["comparison"].loc[["revenue", "profit", "fill_rate", "stockout_rate", "avg_satisfaction"]].round(3),
                 width="stretch")
    st.caption("Paired Monte Carlo (20 runs, common random numbers). Simulated, not a verified financial outcome.")
