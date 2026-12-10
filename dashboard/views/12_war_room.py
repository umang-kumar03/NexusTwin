import pandas as pd
import streamlit as st
from components.core import get_platform, page_header

from omnitwin.agents.orchestrator import AGENTS, EnterpriseAgentGraph
from omnitwin.digital_twin.scenario import ScenarioConfig

p = get_platform()
page_header(
    "Multi-Agent AI War Room",
    "Specialised agents analyse, disagree, simulate and recommend — humans approve.",
    ["agents use deterministic tools only", "no hidden reasoning shown: messages + tool traces"],
)
with st.expander("Active agents and responsibilities", expanded=False):
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "agent": k,
                    "responsibility": v["role"],
                    "allowed tools": ", ".join(sorted(v["tools"])) or "(none — validation only)",
                }
                for k, v in AGENTS.items()
            ]
        ),
        width="stretch",
    )
c = st.columns(3)
ctx = c[0].selectbox("Session context", ["Business as usual", "Peak season (+80% demand)", "Supplier under stress"])
steps = c[1].slider("Max tool calls (execution budget)", 5, 40, 25)
submit = c[2].checkbox("Submit recommendation for human approval", value=True)
context = {
    "Business as usual": ScenarioConfig(name="business as usual", horizon_days=60),
    "Peak season (+80% demand)": ScenarioConfig(name="peak season", horizon_days=60, demand_growth=0.8),
    "Supplier under stress": ScenarioConfig(name="supplier stress", horizon_days=60, supplier_failure_multiplier=4.0),
}[ctx]
if st.button("▶ Convene war room", type="primary"):
    with st.spinner("Agents are working (≈25 s): observing, simulating proposals, optimising..."):
        st.session_state["war"] = EnterpriseAgentGraph(p, context=context, max_steps=steps).run(submit)

r = st.session_state.get("war")
if r is None:
    st.info("Convene the war room to watch the agents collaborate.")
    st.stop()
st.caption(f"Orchestration: {r.backend}")
ok = r.status == "completed"
(st.success if ok else st.error)(
    f"Status: {r.status}" + (f" · decision **{r.decision_id}** awaiting human approval" if r.decision_id else "")
)
left, right = st.columns([3, 2])
with left:
    st.markdown("#### Structured agent messages")
    for m in r.messages:
        ev = "".join(f"<span class='ot-badge'>{e.source}: {e.metric}={e.value}</span>" for e in m.evidence)
        lev = f"<br><span class='ot-badge'>levers {m.levers}</span>" if m.levers else ""
        st.markdown(
            f"<div class='ot-msg {m.type}'><b>step {m.step} · {m.sender}</b> → {m.recipient} "
            f"<i>({m.type}, conf {m.confidence:.2f})</i><br>{m.content}<br>{ev}{lev}</div>",
            unsafe_allow_html=True,
        )
with right:
    st.markdown("#### Conflicting recommendations")
    if r.conflicts:
        for cf in r.conflicts:
            st.warning(cf)
    else:
        st.caption("No statistically significant conflicts detected.")
    st.markdown("#### Supervisor decision")
    if r.recommendation:
        st.json(r.recommendation["levers"])
        exp = r.recommendation["expected"]
        st.markdown(
            f"Expected profit **{exp['exp_profit']:,.0f}** (status quo {exp['status_quo_profit']:,.0f}), "
            f"fill rate **{exp['fill_rate']:.1%}**, on-time **{exp['on_time_rate']:.1%}** — simulated."
        )
    else:
        st.caption("No recommendation produced.")
    st.markdown("#### Tool execution trace")
    tr = pd.DataFrame([t.model_dump() for t in r.trace])
    st.dataframe(tr[["agent", "tool", "status", "seconds"]], width="stretch", height=360)
    st.caption("A 'denied' row is the Governance agent proving agents cannot approve decisions (expected).")
