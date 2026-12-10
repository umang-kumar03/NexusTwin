import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.core import SERIES, baseline_mc, get_platform, page_header, show, style, table_toggle
from omnitwin.dependency_graph.graph import criticality, propagate, to_plotly_positions
from omnitwin.process_mining.mining import (
    bottlenecks,
    build_event_log,
    conformance,
    cycle_times,
    directly_follows,
    variants,
)

p = get_platform()
page_header(
    "Enterprise Digital Twin",
    "Dependency graph, risk propagation, simulated state and process mining.",
    ["graph weights: assumption + data-estimated", "state: simulated"],
)

tab1, tab2, tab3 = st.tabs(["Dependency graph & propagation", "Simulated business state", "Process mining"])
g = p.graph
with tab1:
    c1, c2 = st.columns([1, 3])
    node = c1.selectbox("Shock origin", sorted(g.nodes), index=sorted(g.nodes).index("Suppliers"))
    sev = c1.slider("Shock severity", 0.0, 1.0, 0.8, 0.05)
    damp = c1.slider("Propagation damping", 0.3, 1.0, 0.9, 0.05)
    impact = propagate(g, {node: sev}, damping=damp)
    pos = to_plotly_positions(g)
    ex, ey = [], []
    for u, v in g.edges:
        ex += [pos[u][0], pos[v][0], None]
        ey += [pos[u][1], pos[v][1], None]
    fig = go.Figure(
        go.Scatter(x=ex, y=ey, mode="lines", line=dict(color="rgba(150,150,150,.45)", width=1.2), hoverinfo="skip")
    )
    nodes = list(g.nodes)
    fig.add_trace(
        go.Scatter(
            x=[pos[n][0] for n in nodes],
            y=[pos[n][1] for n in nodes],
            mode="markers+text",
            text=nodes,
            textposition="top center",
            hovertext=[
                f"{n}: impact {impact[n]:.2f}<br>downstream: {len(list(g.successors(n)))} direct" for n in nodes
            ],
            hoverinfo="text",
            marker=dict(
                size=[16 + 26 * impact[n] for n in nodes],
                color=[impact[n] for n in nodes],
                colorscale=[[0, "#2b3440"], [0.5, "#f18a59"], [1, "#dc3c3d"]],
                cmin=0,
                cmax=1,
                line=dict(width=2, color="#111418"),
                colorbar=dict(title="impact"),
            ),
        )
    )
    for u, v in g.edges:  # arrowheads show dependency direction
        fig.add_annotation(
            x=pos[v][0],
            y=pos[v][1],
            ax=pos[u][0],
            ay=pos[u][1],
            xref="x",
            yref="y",
            axref="x",
            ayref="y",
            showarrow=True,
            arrowhead=2,
            arrowsize=1,
            arrowwidth=1,
            standoff=12,
            arrowcolor="rgba(150,150,150,.55)",
            text="",
        )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    with c2:
        show(style(fig, f"Cascading impact of a {sev:.0%} shock to {node}", 520, legend=False))
    a, b = st.columns(2)
    a.markdown("**Downstream impact (severity 0-1)**")
    a.dataframe(impact[impact > 0.01].round(3).to_frame("impact"), width="stretch")
    b.markdown("**Critical dependencies** (full-shock cascade size)")
    b.dataframe(criticality(g).round(3).head(8), width="stretch")
    edges = pd.DataFrame([{"from": u, "to": v, **d} for u, v, d in g.edges(data=True)])
    table_toggle(edges, "Edge list with rationale and source")

with tab2:
    mc = baseline_mc(90, 40)
    st.caption(f"Baseline twin: {len(mc.seeds)} Monte Carlo replications, 90 days from {p.sim_start.date()}.")
    e = p.data.enterprise
    cols = st.columns(4)
    cols[0].metric("Warehouse capacity", f"{e.warehouse_capacity_per_day:.0f} orders/day")
    cols[1].metric("Carrier capacity", f"{e.delivery_capacity_per_day:.0f} orders/day")
    cols[2].metric("Promised delivery", f"{e.promised_delivery_days:.0f} days")
    cols[3].metric("Starting cash (synthetic)", f"R$ {e.initial_cash / 1e6:.2f}M")
    a, b = st.columns(2)
    with a:
        fig = go.Figure()
        for i, col in enumerate(["warehouse_util", "delivery_util"]):
            fig.add_trace(
                go.Scatter(
                    x=mc.daily_mean.index,
                    y=mc.daily_mean[col],
                    name=col.replace("_", " "),
                    line=dict(color=SERIES[i], width=2),
                )
            )
        show(style(fig, "Resource utilisation (mean of runs)", 300))
    with b:
        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=mc.daily_mean.index,
                y=mc.daily_mean.inventory_units,
                name="inventory units",
                line=dict(color=SERIES[2], width=2),
            )
        )
        show(style(fig, "Inventory on hand (units, mean of runs)", 300, legend=False))
    st.markdown("**Suppliers (synthetic parameters)**")
    st.dataframe(
        pd.DataFrame([{**s.__dict__, "categories": ", ".join(s.categories)} for s in e.suppliers]), width="stretch"
    )
    st.markdown("**Per-category simulated results**")
    st.dataframe(mc.category.round(2), width="stretch")

with tab3:
    n = st.slider("Cases to mine", 2000, 30000, 10000, 1000)
    log = build_event_log(p.data.orders, p.data.tables["reviews"], max_cases=n)
    dfg = directly_follows(log)
    conf = conformance(log)
    ct = cycle_times(log)
    m = st.columns(4)
    m[0].metric("Cases", f"{log.case_id.nunique():,}")
    m[1].metric("Events", f"{len(log):,}")
    m[2].metric("Conformance", f"{conf.conforming.mean():.1%}")
    m[3].metric("Median cycle time", f"{ct.median():.1f} days")
    acts = list(dict.fromkeys(list(dfg.activity) + list(dfg.next_activity)))
    fig = go.Figure(
        go.Sankey(
            node=dict(label=acts, pad=18, color=SERIES[0]),
            link=dict(
                source=[acts.index(a) for a in dfg.activity],
                target=[acts.index(b) for b in dfg.next_activity],
                value=dfg.frequency,
                customdata=dfg.mean_hours.round(1),
                hovertemplate="%{source.label} → %{target.label}<br>%{value} cases"
                "<br>mean %{customdata} h<extra></extra>",
            ),
        )
    )
    show(style(fig, "Discovered order-to-cash process (directly-follows graph)", 380, legend=False))
    a, b = st.columns(2)
    a.markdown("**Bottlenecks** (total waiting time share)")
    a.dataframe(
        bottlenecks(dfg)[["activity", "next_activity", "frequency", "mean_hours", "share_of_cycle_time"]].round(2),
        width="stretch",
    )
    b.markdown("**Top variants**")
    b.dataframe(variants(log, 6), width="stretch")
    st.caption(
        f"Deviations: {conf.out_of_order.mean():.1%} out-of-order, {conf.skipped_step.mean():.1%} skipped steps. "
        "PM4Py (AGPL-3.0) is optional: run `pm4py_discovery()` for Inductive Miner + token replay."
    )
