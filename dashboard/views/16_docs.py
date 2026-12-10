from pathlib import Path

import pandas as pd
import streamlit as st

from components.core import ROOT, get_platform, page_header

p = get_platform()
page_header("Research & Documentation", "Architecture, methodology, research, datasets, evaluation and limitations.")
DOCS = {
    "Project overview (README)": ROOT / "README.md",
    "Architecture": ROOT / "ARCHITECTURE.md",
    "User guide": ROOT / "docs" / "user_guide.md",
    "Literature review": ROOT / "research" / "literature_review.md",
    "GitHub analysis": ROOT / "research" / "github_analysis.md",
    "Competitor analysis": ROOT / "research" / "competitor_analysis.md",
    "Dataset documentation": ROOT / "docs" / "datasets.md",
    "ML methodology": ROOT / "docs" / "ml_methodology.md",
    "Digital twin methodology": ROOT / "docs" / "digital_twin_methodology.md",
    "Simulation assumptions": ROOT / "docs" / "simulation_assumptions.md",
    "Benchmark report": ROOT / "reports" / "benchmark_report.md",
    "Test results": ROOT / "TEST_RESULTS.md",
    "Security & governance": ROOT / "docs" / "security_governance.md",
    "Known limitations": ROOT / "KNOWN_ISSUES.md",
    "Research limitations": ROOT / "research" / "research_limitations.md",
}
choice = st.selectbox("Document", list(DOCS))
path = DOCS[choice]
if path.exists():
    st.markdown(path.read_text(encoding="utf-8"))
else:
    st.warning(f"{path.relative_to(ROOT)} not found.")
mx = ROOT / "research" / "research_matrix.csv"
if choice == "Literature review" and mx.exists():
    st.markdown("#### Research matrix")
    st.dataframe(pd.read_csv(mx), width="stretch")
