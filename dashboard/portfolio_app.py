"""Public, synthetic-only Streamlit portfolio entrypoint."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st
from components.core import CSS
from components.navigation import navigation_pages

st.set_page_config(page_title="NexusTwin Portfolio", page_icon="🧭", layout="wide")
st.session_state["_nexustwin_portfolio"] = True
st.markdown(CSS, unsafe_allow_html=True)

with st.sidebar:
    st.markdown("**NexusTwin Portfolio**")
    st.info("Synthetic enterprise data only. Scenario results are simulated.")
    st.caption("Uploads and saved comparisons stay in this browser session.")

st.navigation(navigation_pages(portfolio=True), expanded=True).run()
