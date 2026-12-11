"""Page registration shared by the enterprise and public portfolio entrypoints."""

from pathlib import Path

import streamlit as st

P = Path(__file__).resolve().parents[1] / "views"


def navigation_pages(*, portfolio: bool = False):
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

    if portfolio:
        pages["Decide"] = pages["Decide"][:3]
        pages["Operate"] = [pages["Operate"][0], pages["Operate"][2]]
    return pages
