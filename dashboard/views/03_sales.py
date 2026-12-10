import plotly.graph_objects as go
import streamlit as st
from components.core import SERIES, STATUS, band_chart, get_platform, page_header, show, style, table_toggle

from omnitwin.sales.analytics import by_dimension, detect_anomalies, growth_by_category, seasonality

p = get_platform()
page_header(
    "Sales Intelligence",
    "Historical sales, demand forecasts with uncertainty, regions and products.",
    [p.data.provenance.value, "forecasts: estimated (LightGBM)"],
)
f = p.data.fact
fc = p.future_forecast

c1, c2 = st.columns([1, 3])
cat = c1.selectbox("Category", ["All modelled categories"] + p.data.top_categories)
hist_days = c1.slider("History shown (days)", 30, 365, 120, 15)
dc = p.data.daily_cat
if cat == "All modelled categories":
    hist = dc.sum(axis=1)
    f2 = fc.groupby("date")[["yhat", "lo", "hi"]].sum()
else:
    hist = dc[cat]
    f2 = fc[fc.category == cat].set_index("date")[["yhat", "lo", "hi"]]
with c2:
    show(
        band_chart(
            f2.index,
            f2.yhat,
            f2.lo,
            f2.hi,
            "forecast",
            SERIES[0],
            f"Daily units: history and 28-day forecast — {cat}",
            hist=hist.tail(hist_days),
        )
    )
st.caption(
    "Category bands use LightGBM quantiles with historical calibration when enough history is available. The sum of category bands is illustrative."
)

st.markdown("#### Forecast model performance (chronological backtest, last 56 days held out)")
bt = p.backtest_table()
st.dataframe(bt.round(3), width="stretch")
st.caption("WAPE = sum|error| / sum(actual). coverage_80 = share of actuals inside the 80% interval (target 0.80).")

a, b = st.columns(2)
with a:
    reg = by_dimension(f, "customer_region")
    fig = go.Figure(go.Bar(x=reg.index, y=reg.revenue, marker_color=SERIES[0]))
    show(style(fig, "Revenue by customer region", 300, legend=False))
with b:
    s = seasonality(p.data.daily_revenue)
    fig = go.Figure(
        go.Bar(x=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], y=s["weekday"].values, marker_color=SERIES[0])
    )
    fig.add_hline(y=1, line_dash="dot", line_color="#9c9c9c")
    show(style(fig, "Weekday seasonality index (1 = average day)", 300, legend=False))

st.markdown("#### Product category performance")
g = growth_by_category(f, 90).join(by_dimension(f, "category")[["items", "avg_price", "review", "late_rate"]])
st.dataframe(g.round(3), width="stretch")

st.markdown("#### Sales anomaly detection (Isolation Forest)")
an = detect_anomalies(p.data.daily_revenue)
fig = go.Figure(go.Scatter(x=an.index, y=an.revenue, name="daily revenue", line=dict(color=SERIES[0], width=1.2)))
pts = an[an.is_anomaly]
fig.add_trace(
    go.Scatter(
        x=pts.index,
        y=pts.revenue,
        mode="markers",
        name="anomaly",
        marker=dict(size=9, color=STATUS["critical"], line=dict(width=2, color="#111418")),
    )
)
show(style(fig, "Daily revenue with flagged anomalies", 320))
table_toggle(pts[["revenue", "ratio", "direction", "anomaly_score"]].round(3), "Anomalous days")
