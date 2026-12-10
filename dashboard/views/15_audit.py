import pandas as pd
import streamlit as st
from components.core import get_platform, page_header

from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.governance.rbac import AccessDenied, Permission, require
from omnitwin.scenario_engine.monte_carlo import KEY_KPIS

p = get_platform()
page_header(
    "Decision History & Audit",
    "Proposals, approvals, sandbox execution, outcomes and a tamper-evident log.",
    ["execution: sandbox (digital twin) only", "audit: sha256 hash chain"],
)
user, role = st.session_state.get("user", "demo"), st.session_state.get("role", "viewer")
ok, n = p.gov.verify_chain()
(st.success if ok else st.error)(f"Audit chain {'VALID' if ok else 'BROKEN at entry ' + str(n)} · {n} entries")

dec = p.gov.decisions_frame()
st.markdown("#### Decisions")
if len(dec) == 0:
    st.info("No decisions yet. Create one from the Optimization page or the War Room.")
else:
    st.dataframe(
        dec[["id", "created", "title", "proposed_by", "status", "approver", "levers", "expected"]], width="stretch"
    )
    st.markdown(f"**Act on a decision** as `{user}` ({role})")
    c = st.columns([2, 2, 3])
    did = c[0].selectbox("Decision", dec.id)
    action = c[1].selectbox("Action", ["approve", "reject", "execute in sandbox", "monitor", "close", "rollback"])
    notes = c[2].text_input("Notes", "")
    if st.button("Apply"):
        status = {
            "approve": "approved",
            "reject": "rejected",
            "execute in sandbox": "executed_sandbox",
            "monitor": "monitored",
            "close": "closed",
            "rollback": "rolled_back",
        }[action]
        try:
            outcome = None
            if status == "executed_sandbox":
                require(role, Permission.EXECUTE_SANDBOX)
                d = p.gov.get(did)
                if d["status"] != "approved":
                    raise ValueError(f"illegal transition {d['status']} -> {status}")
                with st.spinner("Executing in the digital-twin sandbox (30 runs)..."):
                    mc = p.simulate(ScenarioConfig(name=f"sandbox {did}", horizon_days=60, **d["levers"]), 30)
                outcome = {k: float(mc.runs[k].mean()) for k in KEY_KPIS}
            p.gov.transition(did, status, user, role, notes, outcome)
            st.success(f"{did} → {status}")
            st.rerun()
        except (AccessDenied, ValueError) as exc:
            st.error(str(exc))
    d = p.gov.get(did)
    if d.get("outcome") and d.get("expected"):
        st.markdown("**Expected (at proposal) vs sandbox outcome**")
        rows = [
            {"metric": k, "expected": v, "sandbox_outcome": d["outcome"].get(k.replace("exp_", ""), None)}
            for k, v in d["expected"].items()
            if isinstance(v, (int, float))
        ]
        st.dataframe(pd.DataFrame(rows), width="stretch")

st.markdown("#### Previous simulations (saved scenarios)")
st.dataframe(p.gov.scenarios_frame(), width="stretch")
st.markdown("#### Audit log")
if role in {"manager", "admin"}:
    log = p.gov.audit_frame(500)
    acts = st.multiselect("Filter actions", sorted(log.action.unique()))
    if acts:
        log = log[log.action.isin(acts)]
    st.dataframe(log, width="stretch", height=360)
    st.markdown("#### Incident history")
    inc = log[log.action.str.contains("denied|blocked|error|rollback", regex=True)]
    st.dataframe(inc, width="stretch")
else:
    st.caption("Audit log requires the manager or admin role.")
