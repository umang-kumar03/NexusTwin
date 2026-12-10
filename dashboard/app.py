"""OmniTwin Streamlit entry point.  Run:  streamlit run dashboard/app.py"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

from components.core import CSS, get_platform  # noqa: E402

st.set_page_config(page_title="OmniTwin", page_icon="🧭", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

P = Path(__file__).resolve().parent / "views"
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
        st.Page(P / "13_ask.py", url_path="ask", title="Ask OmniTwin", icon="💬"),
    ],
    "Operate": [
        st.Page(P / "14_mlops.py", url_path="mlops", title="Models & MLOps", icon="🛠️"),
        st.Page(P / "15_audit.py", url_path="audit", title="Decision History & Audit", icon="📜"),
        st.Page(P / "16_docs.py", url_path="docs", title="Research & Documentation", icon="📚"),
    ],
}

with st.sidebar:
    st.markdown("<div class='ot-brand'>Omni<span>Twin</span></div>", unsafe_allow_html=True)
    st.caption("Enterprise digital twin · predictive intelligence · decision optimization")
    st.session_state.setdefault("role", "manager")
    st.selectbox(
        "Demo role",
        ["viewer", "analyst", "manager", "admin"],
        key="role",
        help="Demo RBAC. Approvals need manager/admin. Not a real authentication system.",
    )
    st.text_input("User name", value="demo.user", key="user")

nav = st.navigation(pages, expanded=True)
platform = get_platform()
with st.sidebar:
    st.divider()
    st.caption(f"Data: **{platform.data.provenance.value}**")
    if not platform.data.is_real:
        st.caption("Synthetic Olist-schema sample. Put the Kaggle Olist CSVs in `data/raw/olist/` to use real data.")
nav.run()
