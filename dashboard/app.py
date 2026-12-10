"""NexusTwin Streamlit entry point.  Run:  streamlit run dashboard/app.py"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st
from components.core import CSS, get_platform

from omnitwin.common.config import resolve_path, get_config
from omnitwin.data_engineering.loader import real_olist_available
from omnitwin.governance.identity import oidc_identity, protected_mode

st.set_page_config(page_title="NexusTwin", page_icon="🧭", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

P = Path(__file__).resolve().parent / "views"
dataset_labels = {"synthetic": "Synthetic enterprise demonstration", "olist": "Brazilian Olist e-commerce"}
pages = {
    "Overview": [
        st.Page(P / "01_command_center.py", title="Executive Command Center", icon="🏛️", default=True),
        st.Page(P / "02_digital_twin.py", url_path="digital_twin", title="Enterprise Digital Twin", icon="🕸️"),
    ],
    "Departments": [
        st.Page(P / "03_sales.py", url_path="sales", title="Sales Intelligence", icon="📈"),
        st.Page(P / "04_finance.py", url_path="finance", title="Financial Intelligence", icon="💰"),
        st.Page(P / "05_inventory.py", url_path="inventory", title="Inventory Intelligence", icon="📦"),
        st.Page(P / "06_customers.py", url_path="customers", title="Customer Intelligence", icon="🧑‍🤝‍🧑"),
        st.Page(P / "07_logistics.py", url_path="logistics", title="Logistics Intelligence", icon="🚚"),
        st.Page(P / "08_marketing.py", url_path="marketing", title="Marketing Intelligence", icon="📣"),
    ],
    "Decide": [
        st.Page(P / "09_scenario_lab.py", url_path="scenario_lab", title="Scenario Simulation Lab", icon="🧪"),
        st.Page(P / "10_crisis_center.py", url_path="crisis_center", title="Crisis Prediction Center", icon="🚨"),
        st.Page(P / "11_optimization.py", url_path="optimization", title="AI Decision Optimization", icon="🎯"),
        st.Page(P / "12_war_room.py", url_path="war_room", title="Multi-Agent War Room", icon="🤖"),
        st.Page(P / "13_ask.py", url_path="ask", title="Ask NexusTwin", icon="💬"),
    ],
    "Operate": [
        st.Page(P / "14_mlops.py", url_path="mlops", title="Models & MLOps", icon="🛠️"),
        st.Page(P / "15_audit.py", url_path="audit", title="Decision History & Audit", icon="📜"),
        st.Page(P / "16_docs.py", url_path="docs", title="Research & Documentation", icon="📚"),
    ],
}

with st.sidebar:
    st.markdown("<div class='ot-brand'>Nexus<span>Twin</span></div>", unsafe_allow_html=True)
    st.caption("Enterprise digital twin · predictive intelligence · decision optimization")
    if protected_mode():
        if not st.user.is_logged_in:
            st.session_state.clear()
            st.info("Sign in to access NexusTwin.")
            if st.button("Sign in"):
                st.login()
            st.stop()
        identity = oidc_identity(st.user)
        if identity is None:
            st.error("This identity has no NexusTwin role.")
            if st.button("Sign out"):
                st.session_state.clear()
                st.logout()
            st.stop()
        if st.session_state.get("identity_workspace") != identity.workspace:
            st.session_state.clear()
            st.session_state["identity_workspace"] = identity.workspace
        st.session_state["role"] = identity.role
        st.session_state["user"] = identity.name
        st.caption(f"Signed in · {identity.role}")
        if st.button("Sign out"):
            st.session_state.clear()
            st.logout()
        if identity.role == "viewer":
            pages = {"Overview": pages["Overview"][:1], "Research": pages["Operate"][-1:]}
    else:
        st.session_state.setdefault("role", "manager")
        st.selectbox(
            "Demo role",
            ["viewer", "analyst", "manager", "admin"],
            key="role",
            help="Demo RBAC. Approvals need manager/admin. Not a real authentication system.",
        )
        st.text_input("User name", value="demo.user", key="user")
    available = ["synthetic"]
    if real_olist_available(resolve_path(get_config()["paths"]["raw_olist_dir"])):
        available.append("olist")
    source = st.selectbox("Enterprise dataset", available, format_func=dataset_labels.__getitem__)
    if st.session_state.get("enterprise_source") != source:
        for key in ("cc_risks", "opt_result", "opt_ctx", "war", "crisis", "lab", "chat", "roi"):
            st.session_state.pop(key, None)
        st.session_state["enterprise_source"] = source


nav = st.navigation(pages, expanded=True)
platform = get_platform()
with st.sidebar:
    st.divider()
    st.caption(f"Data: **{platform.data.provenance.value}**")
    st.caption("Enterprise parameters are estimated or synthetic. Scenario results are simulated.")
nav.run()
