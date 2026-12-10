import plotly.graph_objects as go
import streamlit as st

from components.core import SERIES, get_platform, kpi_card, page_header, pct, show, style, table_toggle
from omnitwin.customers.analytics import (churn_risk_proxy, clv_proxy, rfm, satisfaction_summary, segment,
                                          segment_profile, sentiment_table)

p = get_platform()
page_header("Customer Intelligence", "Segmentation, satisfaction, sentiment and retention.",
            [p.data.provenance.value, "churn: documented proxy (no churn label)"])


@st.cache_data(show_spinner="Segmenting customers...")
def segs(k):
    s = segment(rfm(p.data.fact), k)
    s["churn_risk"] = churn_risk_proxy(s)
    s["clv_proxy"] = clv_proxy(s)
    return s


k = st.slider("Number of segments (k-means on RFM)", 3, 6, 4)
s = segs(k)
sat = satisfaction_summary(p.data.orders)
c = st.columns(4)
kpi_card(c[0], "Average review", f"{sat['avg_review']:.2f} / 5")
kpi_card(c[1], "5-star share", pct(sat["share_5_star"]))
kpi_card(c[2], "Late-delivery penalty", f"-{sat['late_penalty']:.2f} pts", "review drop when late")
kpi_card(c[3], "Repeat-customer rate", pct(sat["repeat_customer_rate"]), "why churn is a proxy here")

prof = segment_profile(s)
a, b = st.columns(2)
with a:
    fig = go.Figure(go.Bar(x=prof.index, y=prof.customers, marker_color=SERIES[0]))
    show(style(fig, "Customers per segment", 300, legend=False))
with b:
    fig = go.Figure(go.Bar(x=prof.index, y=prof.churn_risk, marker_color=SERIES[1]))
    show(style(fig, "Mean churn-risk proxy per segment (0-1)", 300, legend=False))
st.dataframe(prof.round(3), width="stretch")

st.markdown("#### Satisfaction vs delivery outcome")
o = p.data.orders.dropna(subset=["review_score", "is_late"])
fig = go.Figure()
for i, (lab, grp) in enumerate([("on time", o[o.is_late == 0]), ("late", o[o.is_late == 1])]):
    dist = grp.review_score.value_counts(normalize=True).sort_index()
    fig.add_trace(go.Bar(x=dist.index, y=dist.values, name=lab, marker_color=SERIES[i]))
fig.update_yaxes(tickformat=".0%")
show(style(fig, "Review-score distribution: on-time vs late orders", 300))

st.markdown("#### Review sentiment (transparent pt/en lexicon baseline)")
st_ = sentiment_table(p.data.orders)
if len(st_):
    by = st_.groupby("review_score").sentiment.mean()
    fig = go.Figure(go.Bar(x=by.index, y=by.values, marker_color=SERIES[2]))
    show(style(fig, "Mean lexicon sentiment by review score", 260, legend=False))
    table_toggle(st_.head(200), "Sample comments")

st.markdown("#### Retention recommendations")
hi = prof.churn_risk.idxmax()
st.markdown(f"- **{hi}** has the highest churn-risk proxy ({prof.churn_risk.max():.2f}): prioritise delivery "
            f"reliability for them — late orders cost {sat['late_penalty']:.2f} review points on average.")
st.markdown(f"- Only {pct(sat['repeat_customer_rate'])} of customers reorder: test a post-delivery voucher in the "
            "Scenario Lab (churn lever) before rollout.")
st.caption("Proxies are heuristic, not trained churn models: a churn label does not exist in this data.")
