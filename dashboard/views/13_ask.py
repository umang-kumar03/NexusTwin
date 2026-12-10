import streamlit as st

from components.core import get_platform, page_header
from omnitwin.agents.assistant import OmniTwinAssistant
from omnitwin.agents.llm import rephrase

p = get_platform()
page_header("Ask OmniTwin", "Questions answered from data, models and simulations — never from guesswork.",
            ["grounded: every number comes from a tool", "LLM optional (off by default)"])
assistant = OmniTwinAssistant(p)
EXAMPLES = ["Why is revenue declining?", "Which supplier creates the highest operational risk?",
            "What happens if demand doubles?", "How can the company improve profit?",
            "Which department needs immediate attention?", "Compare the three best business strategies.",
            "What happens if we increase discount by 30%?"]
st.session_state.setdefault("chat", [])
cols = st.columns(4)
clicked = None
for i, q in enumerate(EXAMPLES):
    if cols[i % 4].button(q, key=f"ex{i}"):
        clicked = q
use_llm = st.toggle("Rephrase with LLM (requires OMNITWIN_LLM__PROVIDER + OMNITWIN_LLM_API_KEY)", value=False)
q = st.chat_input("Ask about revenue, suppliers, demand, discounts, profit, departments, deliveries...") or clicked
if q:
    with st.spinner("Running analytical tools..."):
        a = assistant.ask(q, actor=st.session_state.get("user", "demo"))
        text, mode = (rephrase(a.text) if use_llm and not a.blocked else (a.text, "offline"))
    st.session_state["chat"].append((q, a, text, mode))
for q_, a, text, mode in st.session_state["chat"]:
    with st.chat_message("user"):
        st.write(q_)
    with st.chat_message("assistant"):
        (st.error if a.blocked else st.write)(text)
        st.caption(f"intent: {a.intent} · evidence: {', '.join(a.evidence) or '—'} · narration: {mode}")
        for name, df in a.tables.items():
            with st.expander(f"Evidence table: {name}"):
                st.dataframe(df, width="stretch")
